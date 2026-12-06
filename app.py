"""Interfaz offline: exposición medida y empresa sintética, explícitamente separadas."""
from dataclasses import fields
import hashlib
import pandas as pd
import streamlit as st

from logirisk.etl import source
from logirisk.geo.routes import Catalogo
from logirisk.geo.assign import asignar_episodios
from logirisk.risk.metrics import calcular_metricas
from logirisk.simulation import Params, serie_diaria, simular, comparar, replay
from logirisk.ui.datos import (directorios, estado_snapshot, comparar_hash, cargar_snapshot,
                               episodios_ventana, filas_origen, snapshot_referencia)
from logirisk.ui.corredor import cargar_corredor, perfil_longitudinal, estacionalidad, tiempo_viaje
from logirisk.ui.desvio import fraccion_desvio
from logirisk.ui.tracking import (BANNER, trayectoria_catalogo, corte_tracking, mapa_tracking, recomendacion_tracking)
from logirisk.tracking.desvio import cargar_alternativas, REGLA
from logirisk.tracking.residual import SESGO
from logirisk.ui.mapa import construir_mapa
from logirisk.ui.resultados import (metricas_tabla, escenarios_tabla, replay_tabla, alertas, cadena_causal, LIMITES)


RUTA_ID = 'scz-cbba'


@st.cache_data(show_spinner=False, max_entries=8)
def corredor_cache(directorio, huellas):
    return cargar_corredor(directorio)


@st.cache_data(show_spinner=False, max_entries=8)
def snapshot_cache(path, sha):
    return cargar_snapshot(path)


@st.cache_data(show_spinner=False, max_entries=8)
def historia_cache(path, sha, incluir_d=False):
    return episodios_ventana(snapshot_cache(path, sha), incluir_d=incluir_d)


@st.cache_data(show_spinner=False, max_entries=8)
def preparar_tracking(path, sha, incluir_d):
    fuente = snapshot_cache(path, sha)
    episodios, vinculos = historia_cache(path, sha, incluir_d)
    return episodios, filas_origen(fuente, vinculos)


@st.cache_data(show_spinner=False, max_entries=8)
def alternativas_tracking(directorio, huellas):
    return cargar_alternativas(directorio)


@st.cache_data(show_spinner=False, max_entries=8)
def cargar(path, sha):
    df = snapshot_cache(path, sha)
    if df.empty:
        return 0.0, pd.NaT, pd.NaT
    e, v = historia_cache(path, sha, False)
    return fraccion_desvio(df, e, v), df.fecha_consulta.min(), df.fecha_consulta.max()


@st.cache_data(show_spinner=False, max_entries=8, hash_funcs={Catalogo: lambda c: (c.tramos.to_json(), c.rutas.to_json())})
def preparar(path, sha, desde, hasta, incluir_d, catalogo, ruta_id, buffer):
    df = snapshot_cache(path, sha)
    e, v = historia_cache(path, sha, incluir_d)
    e = e[(e.fin > pd.Timestamp(desde)) & (e.inicio < pd.Timestamp(hasta))].reset_index(drop=True)
    v = v[v.id_episodio.isin(e.id_episodio)]
    a = asignar_episodios(e, catalogo, buffer_m=buffer)
    t, r, pool = calcular_metricas(e, a, catalogo, desde=desde, hasta=hasta)
    serie = serie_diaria(e, a, catalogo, ruta_id, desde, hasta)
    return e, filas_origen(df, v), a, t, r, pool, serie


@st.cache_data(show_spinner=False, max_entries=8)
def estimar(clave, _params, _serie, _episodios, _origenes):
    replicas, bloque, seed, dias_replay = clave[-4:]
    escenarios = {i: simular(_params, _serie, i, replicas, bloque, seed,
                             max_replicas_traza=0)[0] for i in (1, 2, 3)}
    rep, trazas = replay(_params, _serie, _episodios, _origenes, dias_replay)
    return escenarios, comparar(*(escenarios[i] for i in (1, 2, 3))), rep, trazas


@st.cache_data(show_spinner=False, max_entries=8)
def estado_cache(path, mtime_ns, tamano):
    return estado_snapshot(path)


def estado_local(path):
    stat = path.stat()
    return estado_cache(str(path), stat.st_mtime_ns, stat.st_size)


st.set_page_config(page_title='LogiRisk Optimizer', layout='wide')
st.title('LogiRisk Optimizer')
data_dir, routes_dir = directorios()
path = data_dir / 'data.csv'
st.warning('SUPUESTO: todos los parámetros de empresa son sintéticos. Las pérdidas simuladas no son pérdidas observadas.')
with st.sidebar:
    st.header('Estado de datos')
    st.caption('Fuente: ABC vía transitabilidad-bolivia. Actualización de la fuente cada 2 h; fecha_fin es cota superior, no fin exacto.')
    solo_lectura = snapshot_referencia(path)
    if solo_lectura:
        st.text('snapshot de referencia (solo lectura)')
    if st.button('Actualizar datos históricos', disabled=solo_lectura) and not solo_lectura:
        try:
            remoto = source.hash_remoto()
            local = estado_local(path)['sha256'] if path.exists() else ''
            estado = comparar_hash(local, remoto)
            if estado == 'al día':
                st.success('al día: hash idéntico; no se descargó el CSV')
            else:
                source.actualizar(path)
                st.success('Snapshot actualizado y verificado')
        except Exception:
            st.warning('Sin red o actualización fallida; snapshot anterior conservado.')
if not path.exists():
    st.info('Sin snapshot. Usa Actualizar datos históricos o configura LOGIRISK_DATA_DIR con un data.csv local.')
    st.stop()
try:
    estado = estado_local(path)
    referencia, inicio_cobertura, fin_cobertura = cargar(str(path), estado['sha256'])
    estado.update(desde=inicio_cobertura, hasta=fin_cobertura)
except (ValueError, OSError, KeyError):
    st.error('No se pudo leer el snapshot local. Puedes repararlo con Actualizar datos históricos.')
    st.stop()
if pd.isna(estado['desde']) or pd.isna(estado['hasta']):
    st.warning('Snapshot sin filas: no hay cobertura disponible. Puedes actualizar los datos.')
    st.stop()
try:
    catalogo = corredor_cache(str(routes_dir), tuple((f.name, hashlib.sha256(f.read_bytes()).hexdigest()) for f in sorted(routes_dir.glob('*.json'))))
except (ValueError, OSError, KeyError) as exc:
    st.error('Catálogo no disponible o inválido: falta config/rutas/scz_cbba.json o algún otro JSON de config/rutas/ está roto. Revisar los archivos o regenerar con scripts/generar_catalogo_valhalla.py.')
    st.stop()
ruta_id = RUTA_ID
ruta = catalogo.rutas.set_index('id').loc[RUTA_ID]
st.text(f'Ruta: {ruta["nombre"]} · Fuente de geometría: {ruta.fuente_geometria}')
if not ruta.verificada:
    st.warning('Ruta NO verificada en mapa; extremos aproximados.')
st.info(f'Datos de la ABC hasta {estado["hasta"]}; supuestos de empresa sintéticos.')
with st.sidebar:
    st.text({k: str(v) for k, v in estado.items() if k != 'ruta'})
    with st.form('parametros'):
        radio = st.number_input('Buffer general (m)', min_value=10.0, value=1000.0)
        st.caption('En catálogo, buffer_m declarado por tramo prevalece sobre el buffer general.')
        desde = st.date_input('Ventana desde (por defecto 2021-01-01)', pd.Timestamp('2021-01-01').date(), min_value=pd.Timestamp('1900-01-01').date(), max_value=pd.Timestamp('2100-01-01').date())
        hasta = st.date_input('Ventana hasta (exclusivo; limitada a cobertura)', estado['hasta'].date()+pd.Timedelta(days=1))
        incluir_d = st.checkbox('Incluir d: cierres físicos (segunda clase de amenaza)', False)
        umbral = st.slider('Umbral de alerta del índice', 0.0, 1.0, 0.3)
        mapa_base = st.checkbox('mostrar mapa base (requiere internet)', False)
        st.header('PARÁMETROS DE EMPRESA — SUPUESTO')
        st.caption(f'Referencia declarada de desvío, historia completa e: {referencia:.2%}. No modifica el prior de 0,12 automáticamente; no verificada en terreno.')
        valores = {}
        for campo in fields(Params):
            valor = getattr(Params(), campo.name)
            label = f'SUPUESTO · {campo.name}'
            if isinstance(valor, bool):
                valores[campo.name] = st.checkbox(label, valor)
            else:
                minimo = 1 if campo.name in ('lead_time_dias', 'horizonte_dias') else (0 if isinstance(valor, int) else 0.0)
                opciones = {'max_value': 1.0} if campo.name.startswith('p_') else {}
                valores[campo.name] = st.number_input(label, min_value=minimo, value=valor, **opciones)
        stock_tracking = st.number_input('Tracking · stock disponible (t) · SUPUESTO', min_value=0.0, value=float(valores['stock_inicial_t'] + valores['stock_seguridad_t']))
        r_tracking = st.number_input('Tracking · R de respaldo (días) · SUPUESTO', min_value=0.0, value=1.0)
        seed = st.number_input('Semilla', min_value=0, value=0)
        replicas = st.number_input('Réplicas', min_value=1, max_value=20000, value=1000)
        bloque = st.number_input('Longitud de bloque (días)', min_value=1, value=14)
        dias_replay = st.number_input('Longitud del replay (días)', min_value=1, value=90)
        aplicado = st.form_submit_button('Aplicar parámetros')
    controles = dict(radio=radio, desde=desde, hasta=hasta, incluir_d=incluir_d, umbral=umbral, mapa_base=mapa_base, valores=valores, seed=seed, replicas=replicas, bloque=bloque, dias_replay=dias_replay, stock_tracking=stock_tracking, r_tracking=r_tracking)
    if aplicado or 'parametros_aplicados' not in st.session_state:
        st.session_state.parametros_aplicados = controles
    controles = st.session_state.parametros_aplicados
    stock_tracking, r_tracking = controles['stock_tracking'], controles['r_tracking']
    radio, desde, hasta = (controles[k] for k in ('radio', 'desde', 'hasta'))
    incluir_d, umbral, mapa_base = (controles[k] for k in ('incluir_d', 'umbral', 'mapa_base'))
    valores, seed, replicas, bloque, dias_replay = (controles[k] for k in ('valores', 'seed', 'replicas', 'bloque', 'dias_replay'))
try:
    inicio_efectivo = max(pd.Timestamp(desde), estado['desde'].normalize())
    fin = min(pd.Timestamp(hasta), estado['hasta'])
    if inicio_efectivo >= fin:
        st.warning('Ventana inválida o sin cobertura: el inicio debe ser anterior al fin disponible.')
        st.stop()
    if (inicio_efectivo - pd.Timestamp(desde) >= pd.Timedelta(days=1) or
            (pd.Timestamp(hasta) != pd.Timestamp(estado['hasta'].date()+pd.Timedelta(days=1))
             and pd.Timestamp(hasta) - fin >= pd.Timedelta(days=1))):
        st.warning('Ventana recortada a la cobertura disponible.')
    cobertura = f'Cobertura efectiva usada: {inicio_efectivo} → {fin} (fin exclusivo)'
    st.caption(cobertura)
    params = Params(**valores)
    e, origenes, a, t, r, pool, serie = preparar(str(path), estado['sha256'],
        str(inicio_efectivo), str(fin), incluir_d, catalogo, ruta_id, radio)
except (ValueError, KeyError):
    st.error('No se pudo preparar la ventana con los datos y parámetros elegidos.')
    st.stop()
tabs = st.tabs(['Riesgo histórico (medición)', 'Escenarios (estimación condicional)', 'Replay', 'Trazas', 'Metodología y limitaciones', 'Tracking (simulado)'])
with tabs[0]:
    st.subheader('Medición histórica — exposición posible')
    perfil = perfil_longitudinal(catalogo, t)
    st.write('Perfil longitudinal · km acumulados sobre polilínea (aproximación UTM local, ~0,1 %)')
    st.dataframe(perfil.style.apply(lambda row: ['background-color: #ffe0a0' if row.critico else '' for _ in row], axis=1), hide_index=True)
    st.bar_chart(perfil.set_index('id_tramo')[['indice']])
    meses = estacionalidad(e, a, serie, inicio_efectivo, fin)
    st.write('Estacionalidad histórica · fracción de días del mes observados con exposición; sin pronóstico')
    st.dataframe(meses, hide_index=True)
    st.bar_chart(meses.set_index('mes')[['fraccion_dias_expuestos']])
    st.write('Episodios únicos activos por mes (n); no aditivos entre meses')
    st.bar_chart(meses.set_index('mes')[['n']])
    viaje = tiempo_viaje(routes_dir, r, t)
    st.write('Tiempo base de viaje y exposición histórica')
    if viaje['error']:
        st.warning(viaje['error'])
    horas = st.number_input('Tiempo base de viaje (h)', min_value=0.01, value=float(viaje['horas_base']))
    fuente_tiempo = 'configurado por el usuario' if horas != viaje['horas_base'] else viaje['fuente']
    st.text(f"Tiempo base: {horas:.2f} h · {fuente_tiempo}")
    st.text(f"Medición histórica: fracción de días calendario con exposición posible (≥1 episodio coincidente dentro del buffer): {viaje['probabilidad']:.2%}")
    if viaje['longitud_km'] is not None:
        st.text(f"Longitud del catálogo: {viaje['longitud_km']:.1f} km · Valhalla")
    st.caption('Un episodio de 2 h cuenta el día completo; no es la probabilidad de que un viaje se interrumpa. Fracción de días calendario con exposición posible; no predice persistencia durante el viaje ni suma horas de demora. Distribución por tramo no aditiva por simultaneidad.')
    st.dataframe(viaje['por_tramo'], hide_index=True)

    asignados = e[e.id_episodio.isin(a.id_episodio)]
    if asignados.empty:
        st.info('Sin episodios en la ventana elegida.')
    st.pydeck_chart(construir_mapa(asignados, catalogo, t, mapa_base=mapa_base, buffer_m=radio))
    st.caption('fecha_fin es cota superior; n_abiertos usa fin provisional. ' + cobertura)
    st.caption('Puntos: episodios reales en coordenadas de inicio de sección. Verde→rojo: índice. Color por índice de tramo; n_insuficiente visible. Línea discontinua si NO verificada en catálogo; buffer de asignación no dibujado.')
    for titulo, tabla in [('Tramos', t), ('Corredor', r), ('Pooling a ruta cuando n < 30', pool)]:
        st.write(titulo)
        st.dataframe(metricas_tabla(tabla), hide_index=True)
    for titulo, tabla in [('tramos', t), ('rutas', r)]:
        altos = alertas(tabla, umbral)
        if len(altos):
            st.warning(f'Alerta: {len(altos)} {titulo} superan índice {umbral:.2f}; n_insuficiente: {int(altos.n_insuficiente.sum())}')
            st.dataframe(metricas_tabla(altos), hide_index=True)
    st.caption('Índice = fracción de días bloqueados × min(1, P90 / 7 días). Cero actividad observada no garantiza seguridad.')
with tabs[4]:
    st.markdown('''Conflicto: estado LIKE `e -%`; puede incluir causas no sociales. `d -%` es una segunda clase de amenaza opcional, fusionada por separado.

Episodio: misma coordenada, intervalos separados por no más de 24 h; se fusiona toda la historia antes de seleccionar intersecciones con la ventana. Fechas locales Bolivia, sin conversión UTC. Episodios abiertos: fin provisional en la última consulta.

Resolución ~2 h. `fecha_fin` es cota superior del fin real. La coordenada corresponde al inicio de sección; no es la ubicación exacta del bloqueo. Subregistro desconocido: solo se mide lo publicado por ABC.

Medición histórica: episodios, métricas y días de exposición del replay. Estimación condicional: todos los costos, quiebres y stocks, incluso en replay. Todos los parámetros de empresa son SUPUESTO.

Bootstrap circular conjunto: preserva simultaneidad y persistencia dentro del bloque; puede truncar episodios y unir extremos del calendario. Los resultados dependen de ventana, bloque, horizonte y semilla.

Tracking y residual empírico se muestran aparte en Tracking (simulado), sin modificar el motor de inventario. No se modelan GPS real, tráfico, rutas alternativas reales, capacidad vial, subregistro, pedidos previos al día cero, backorders ni valor terminal de inventario. El desvío es una palanca probabilística hipotética; no una recomendación de carretera.''')
    st.write(LIMITES)
with tabs[5]:
    st.warning(BANNER.replace('NO verificada en mapa', 'verificada en catálogo') if ruta.verificada else BANNER)
    st.caption('Hora local Bolivia; ahora = fin de cobertura, no reloj en vivo. Corte independiente del Monte Carlo.')
    nt = st.number_input('Tracking · n camiones SIMULADO', min_value=1, max_value=50, value=3)
    vt = st.number_input('Tracking · velocidad (km/h)', min_value=1.0, max_value=150.0, value=60.0)
    rt = st.number_input('Tracking · ruido GPS gaussiano por eje (m)', min_value=0.0, max_value=1000.0, value=10.0)
    it = st.number_input('Tracking · intervalo GPS (s)', min_value=1, max_value=3600, value=30)
    semt = st.number_input('Tracking · semilla', min_value=0, value=0)
    dt = st.date_input('Tracking · fecha de referencia (ahora = fin de cobertura)', estado['hasta'].date())
    ht = st.time_input('Tracking · hora de referencia', estado['hasta'].time(), step=1)
    minimo = st.number_input('Tracking · mínimo n residual', min_value=1, value=10)
    st.caption('orden de magnitud ≈2–3 h típico (cron de 2 h + retraso reporte→consulta 1,1–1,25 h mediana); P99 hasta ~9,5 h. edad_dato_h no incluye cron de 2 h ni retraso reporte→consulta de 1,1–9,5 h.')
    p_persistencia = st.number_input('Tracking · p_persistencia · SUPUESTO', min_value=0.0, max_value=1.0, value=1.0)
    st.text('SUPUESTO: el bloqueo persiste con probabilidad 1 hasta la llegada; R medido en t, no en t+ETA')
    st.text(f'p_persistencia={p_persistencia}; multiplica el beneficio esperado')
    buffers = ', '.join(f'{x.id}: {radio if pd.isna(x.buffer_m) else x.buffer_m:g} m' for x in catalogo.tramos.itertuples())
    st.text(f'Tracking usa buffer general={radio} m en alertas, mapa y decisión; buffers efectivos del riesgo histórico: {buffers}. Simplificación: una polilínea única de tracking.')
    st.caption('Tiempo base de viaje y velocidad del tracking (60 km/h por defecto) son supuestos independientes; el tracking no deriva su velocidad del tiempo base.')
    st.caption('tramo_primer_cruce indica el primer cruce con el buffer; puede diferir del tramo asignado por asignar_episodios (buffer de hasta 1 km). km: aproximación UTM (~0,1 %).')
    st.caption(SESGO)
    st.caption(REGLA)
    try:
        hora = pd.Timestamp.combine(dt, ht)
        # Historia completa, independiente de la ventana Monte Carlo. Sin inferir
        # estado histórico conocido entonces: consulta puede ser posterior al corte.
        et, ot = preparar_tracking(str(path), estado['sha256'], incluir_d)
        linea_tracking = trayectoria_catalogo(catalogo, ruta_id)
        rotulo_tracking = f'SIMULADO; polilínea de catálogo; verificada={bool(ruta.verificada)}; fuente={ruta.fuente_geometria}'
        st.text(rotulo_tracking)
        indices_tracking = a.merge(t[['id_tramo', 'indice', 'n_insuficiente']], on='id_tramo')[['id_episodio', 'indice', 'n_insuficiente']]
        posiciones, activos_tracking, tabla_tracking = corte_tracking(linea_tracking, et, ot, hora,
            velocidad_kmh=vt, intervalo_s=it, ruido_m=rt, n_camiones=nt, seed=semt,
            minimo_n=minimo, buffer_m=radio, indices=indices_tracking, umbral=umbral,
            fecha_consulta_max=estado['hasta'], perfil=perfil)
        if hora > estado['hasta']:
            st.warning('Hora posterior a cobertura: abiertos persistidos por supuesto, sin confirmación actual.')
        if hora < estado['hasta']:
            st.info('Corte retrospectivo: la duración final ya es conocida en el snapshot; el residual mostrado es el que se habría estimado en t, sin mirar el futuro. Referencia: solo fin < t. Residual: ' + str(tabla_tracking.filter(regex='^residual_').to_dict('records')) + '. Edad del dato negativa = consulta posterior al corte; no reconstruye disponibilidad histórica de reportes.')
        st.caption('Una ventana de viaje hasta el corte; salidas escalonadas uniformemente. Última posición por camión; cadencia GPS y llegada exacta; edad GPS efectiva. ETA = velocidad constante supuesta.')
        st.pydeck_chart(mapa_tracking(linea_tracking, posiciones, activos_tracking, radio, rotulo_tracking))
        st.dataframe(posiciones, hide_index=True)
        if activos_tracking.empty:
            st.info('Sin episodios activos en la hora de referencia; no se inventan alertas.')
        elif tabla_tracking.empty:
            st.info('Sin exposición coincidente en la trayectoria restante; hay episodios activos en otras posiciones.')
        else:
            st.text('Alertas SIMULADO: exposición coincidente, no causalidad ni bloqueo confirmado')
            st.dataframe(tabla_tracking.drop(columns=['filas_origen']), hide_index=True)
            st.text('Trazabilidad: filas originales de los episodios expuestos')
            st.dataframe(ot[ot.id_episodio.isin(tabla_tracking.id_episodio)], hide_index=True)
        alternativa_tracking = alternativas_tracking(str(routes_dir), tuple((f.name, hashlib.sha256(f.read_bytes()).hexdigest()) for f in sorted(routes_dir.glob('*.json')))).get(ruta_id)
        if alternativa_tracking is None:
            st.text('sin alternativa en catálogo; no se sugiere desvío')
        else:
            if alternativa_tracking.get('error'):
                st.text(alternativa_tracking['error'])
        st.text('Apoyo a decisión · estimación condicional · SUPUESTO; no es una decisión automática')
        decisiones = []
        for _, alerta_tracking in tabla_tracking.iterrows():
            pt = posiciones.set_index('id_camion').loc[alerta_tracking.id_camion]
            ep = activos_tracking.set_index('id_episodio').loc[alerta_tracking.id_episodio]
            consejo = recomendacion_tracking(alerta_tracking, alternativa_tracking, params, pt,
                linea_tracking, ep, radio, stock_tracking, r_tracking, p_persistencia)
            st.text(f"Camión {alerta_tracking.id_camion}; episodio {alerta_tracking.id_episodio}")
            st.text(consejo['recomendacion'])
            st.text(consejo['motivo'])
            st.text(consejo['detalle_alternativa'])
            for error_exclusion in consejo['errores_exclusion']:
                st.text(error_exclusion)
            if consejo.get('punto_decision'):
                decisiones.append(dict(id_camion=alerta_tracking.id_camion, id_episodio=alerta_tracking.id_episodio,
                    origen=consejo['origen_alternativa'], **consejo['punto_decision']))
            st.text(consejo['advertencia'])
            for supuesto in consejo['supuestos']:
                st.text(supuesto)
            if consejo['terminos']:
                st.text('Términos SUPUESTO · unidades indicadas en cada nombre; probabilidades sin unidad')
                st.dataframe(pd.DataFrame([consejo['terminos'], consejo['terminos_p90']], index=['media / respaldo', 'P90 / respaldo']))
                st.text('Sensibilidad (R, p_ex) · SUPUESTO')
                st.dataframe(pd.DataFrame(consejo['sensibilidad']), hide_index=True)
        if decisiones:
            st.dataframe(pd.DataFrame(decisiones), hide_index=True, alt='Divergencia de la alternativa elegida para cada alerta y avance del camión')
    except Exception:
        st.text('Tracking no disponible: no se pudo preparar el corte con los datos elegidos.')
    with st.expander('Transporte · viajes con espera y desvío'):
        st.caption('Replay retrospectivo SC–CBBA. Costos SUPUESTOS; alternativas NO verificadas. El inventario se mantiene como análisis secundario.')
        with st.form('transporte_viajes'):
            ckm = st.number_input('Transporte · costo circulación USD/km', min_value=0.0, value=None)
            cespera = st.number_input('Transporte · costo espera USD/h', min_value=0.0, value=None)
            cpenal = st.number_input('Transporte · penalización retraso USD/h', min_value=0.0, value=0.0)
            plazo = st.number_input('Transporte · plazo desde salida (h, opcional)', min_value=0.0, value=None)
            ventana_h = st.number_input('Transporte · ventana histórica (h)', min_value=1, max_value=720, value=72)
            media_h = st.number_input('Transporte · residual medio respaldo (h)', min_value=0.0, value=24.0)
            adverso_h = st.number_input('Transporte · residual adverso respaldo (h)', min_value=0.0, value=48.0)
            politica = st.selectbox('Transporte · política', ['ahorro_estable', 'esperar'])
            ejecutar_transporte = st.form_submit_button('Simular transporte')
        if ejecutar_transporte:
            if ckm is None or cespera is None or adverso_h < media_h:
                st.error('Introduce ambos costos y un residual adverso mayor o igual al medio.')
            else:
                from logirisk.tracking.flota import simular_flota
                from logirisk.tracking.transporte import TransporteParams
                try:
                    episodios_t, _ = preparar_tracking(str(path), estado['sha256'], incluir_d)
                    alternativas_t = cargar_alternativas(routes_dir).get(ruta_id)
                    transporte = TransporteParams(ckm, cespera, cpenal, plazo, media_h, adverso_h)
                    tabla_t = simular_flota(trayectoria_catalogo(catalogo, ruta_id), vt,
                        intervalo_s=max(it, 120), ruido_m=rt, n_camiones=nt, seed=semt,
                        inicio=estado['hasta']-pd.Timedelta(hours=ventana_h),
                        duracion_s=ventana_h*3600, transporte=transporte,
                        episodios=episodios_t, alternativas=alternativas_t,
                        politica=politica, buffer_m=radio)
                    st.dataframe(pd.DataFrame(tabla_t.attrs['viajes']), hide_index=True)
                    st.dataframe(pd.DataFrame(tabla_t.attrs['decisiones']), hide_index=True)
                    st.dataframe(tabla_t, hide_index=True)
                except ValueError:
                    st.error('No se pudo simular: revisa parámetros, geometrías y presupuesto de muestras.')
if not serie.any(axis=1).any():
    for tab in tabs[1:4]:
        with tab:
            st.info('Serie sin días bloqueados en la ventana y selección geográfica; no se ejecuta simulación ni replay.')
    st.stop()
if bloque > len(serie) or dias_replay > len(serie):
    st.warning(f'La historia tiene {len(serie)} días: bloque y replay no pueden excederla. Ajusta los parámetros.')
    st.stop()
try:
    with st.spinner('Calculando estimaciones condicionales…'):
        escenarios, comparacion, rep, trazas = estimar((estado['sha256'], str(inicio_efectivo), str(fin), incluir_d, catalogo.tramos.to_json(), catalogo.rutas.to_json(), ruta_id, radio, params, replicas, bloque, seed, dias_replay), params, serie, e, origenes)
except Exception:
    st.error('No se pudo estimar con los datos y parámetros elegidos.')
    st.stop()
with tabs[1]:
    st.warning('Estimación condicional — SUPUESTO. Costos USD; demanda y stocks en toneladas. No son pérdidas observadas.')
    st.dataframe(escenarios_tabla(escenarios), hide_index=True)
    st.write(comparacion)
    st.caption('Interrupción=2−1; ahorro=2−3; riesgo residual=3−1 en USD, no probabilidad. Ahorro ≥ 0 no está garantizado. Stock recomendado: seguridad TOTAL adicional al stock inicial, cuantil muestral 95% del déficit pico para este horizonte, no incremento sobre la seguridad configurada ni garantía fuera de muestra.')
with tabs[2]:
    st.subheader('Medición histórica: ventana de exposición elegida')
    st.write(rep['ventana'])
    st.caption('Criterio: mayor número de días bloqueados de la selección; empate → ventana más reciente.')
    st.warning('Estimación condicional de empresa SUPUESTO sobre esa exposición histórica')
    st.caption('trayectoria única determinista, no una esperanza')
    st.dataframe(replay_tabla(rep['escenarios']), hide_index=True)
    st.write(rep['comparacion'])
    st.text(rep['nota'])
    st.caption('SUPUESTO: disponibilidad de la alternativa en escenario 3 mediante sorteos con semilla fija 0; no es disponibilidad observada. El ahorro del replay depende de ese sorteo.')
with tabs[3]:
    st.caption('Trazas del replay: evento real → tramo → déficit supuesto (t) → costo supuesto (USD).')
    q = trazas['quiebres']
    if q.empty:
        st.info('Sin quiebres de inventario en el replay bajo estos supuestos.')
    else:
        ident = st.selectbox('Quiebre del replay', q.id_quiebre.unique())
        cadena = cadena_causal(q, ident, e, origenes)
        st.warning(cadena['limites'])
        for titulo, clave in [('Déficit y costo SUPUESTO por tramo', 'quiebre'), ('Eventos reales: id_episodio y fechas', 'eventos'), ('Filas de origen de la fuente', 'filas')]:
            st.write(titulo)
            tabla = cadena[clave]
            if clave == 'quiebre':
                st.caption('Medición: id_evento, tramo, dia_historico')
                st.dataframe(tabla[[c for c in ('id_evento', 'tramo', 'dia_historico') if c in tabla]], hide_index=True)
                st.caption('Estimación condicional — SUPUESTO')
                tabla = tabla.drop(columns=['id_evento', 'tramo', 'dia_historico'], errors='ignore').rename(columns={'costo': 'costo (USD, SUPUESTO)', 'unidades_faltantes': 'unidades_faltantes (t, SUPUESTO)'})
            st.dataframe(tabla, hide_index=True)
        if cadena['eventos'].empty:
            st.info('Sin episodio activo atribuible ese día; no se inventa una causa previa.')
