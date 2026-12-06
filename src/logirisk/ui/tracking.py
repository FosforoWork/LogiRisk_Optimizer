"""Adaptadores puros del corte simulado, sin Monte Carlo ni Streamlit."""
import pandas as pd
import pydeck as pdk

from logirisk.tracking.flota import proyectar, numero, entero, ultimas_posiciones, ROTULO
from logirisk.tracking.alerta import episodios_activos, evaluar_alerta
from logirisk.tracking.residual import duracion_residual

BANNER = (ROTULO + '. Alerta = exposición coincidente, no causalidad ni bloqueo confirmado. '
          'GPS en segundos; orden de magnitud ≈2–3 h típico (cron de 2 h + retraso reporte→consulta 1,1–1,25 h mediana); P99 hasta ~9,5 h. '
          'fecha_fin es cota superior.')


def trayectoria_catalogo(catalogo, ruta_id):
    """Respeta orden y orientación declarados; rechaza saltos entre tramos."""
    refs = catalogo.rutas.set_index('id').loc[ruta_id, 'tramos']
    tramos = catalogo.tramos.set_index('id')
    coords = []
    for ident in refs:
        nuevos = list(tramos.loc[ident, 'geometry'].coords)
        if coords and coords[-1] != nuevos[0]:
            raise ValueError('Tramos no contiguos/orientados: no se inventan conexiones')
        coords.extend(nuevos if not coords else nuevos[1:])
    proyectar(coords)
    return coords


def corte_tracking(polilinea, episodios, origenes, t, *, velocidad_kmh=60, intervalo_s=30,
                   ruido_m=0, n_camiones=3, seed=0, minimo_n=10, buffer_m=1000,
                   indices=None, umbral=.3, fecha_consulta_max=None, perfil=None):
    """Ventana de un viaje + salidas escalonadas, terminada en t.

    Devuelve última muestra disponible de cada camión (puede ser anterior a t);
    se declara edad GPS. Alertas usan hora del corte t y posición reportada.
    """
    linea, _ = proyectar(polilinea)
    numero(velocidad_kmh, 'velocidad', estricto=True)
    entero(n_camiones, 'n_camiones')
    posiciones = ultimas_posiciones(polilinea, t, velocidad_kmh, intervalo_s,
                                    ruido_m, n_camiones, seed)
    posiciones['estado'] = 'en ruta'
    posiciones['edad_gps_s'] = (pd.Timestamp(t)-posiciones.t).dt.total_seconds()
    activos = episodios_activos(episodios, t)
    referencia = episodios[(~episodios.abierto) & (pd.to_datetime(episodios.fin) < pd.Timestamp(t))]
    tablas = []
    for _, posicion in posiciones.iterrows():
        posicion = posicion.copy(); posicion['t'] = pd.Timestamp(t)
        tabla = evaluar_alerta(posicion, polilinea, activos, buffer_m, indices, umbral,
                               origenes=origenes, fecha_consulta_max=fecha_consulta_max)
        posiciones.loc[posiciones.id_camion == posicion.id_camion, 'estado'] = tabla.attrs.get('estado', 'en ruta')
        for idx, alerta in tabla.iterrows():
            ep = activos.set_index('id_episodio').loc[alerta.id_episodio]
            if ep.abierto or pd.Timestamp(ep.inicio) <= pd.Timestamp(t) < pd.Timestamp(ep.fin):
                residual = duracion_residual(referencia, (pd.Timestamp(t)-ep.inicio).total_seconds()/86400, minimo_n)
                for campo in ('estado', 'esperado_d', 'mediana_d', 'p90_d', 'n', 'n_cerrados'):
                    tabla.loc[idx, 'residual_'+campo] = residual[campo]
            else:
                tabla.loc[idx, 'residual_estado'] = 'no aplica: episodio cerrado'
                for campo in ('esperado_d', 'mediana_d', 'p90_d', 'n', 'n_cerrados'):
                    tabla.loc[idx, 'residual_'+campo] = None
        if perfil is not None and not tabla.empty:
            tabla['tramo_primer_cruce'] = tabla.km_ruta_cruce.map(lambda km: ', '.join(perfil.loc[(perfil.km_inicio <= km) & (perfil.km_fin >= km), 'id_tramo']))
        tablas.append(tabla)
    alertas = pd.concat(tablas, ignore_index=True) if tablas else pd.DataFrame()
    for campo in ('estado', 'esperado_d', 'mediana_d', 'p90_d', 'n', 'n_cerrados'):
        if 'residual_'+campo not in alertas:
            alertas['residual_'+campo] = pd.Series(dtype=object)
    return posiciones, activos, alertas


def mapa_tracking(polilinea, posiciones, activos, buffer_m=1000, rotulo=ROTULO):
    capas = [pdk.Layer('PathLayer', [dict(path=list(map(list, polilinea)), texto=rotulo)],
                      get_path='path', get_color=[130,130,130], get_width=30, pickable=True)]
    capas.append(pdk.Layer('ScatterplotLayer', [dict(pos=[r.longitud,r.latitud],
        texto=f'Episodio {r.id_episodio}; exposición posible, inicio de sección') for r in activos.itertuples()],
        get_position='pos', get_radius=buffer_m, get_fill_color=[230,90,20,65], pickable=True))
    capas.append(pdk.Layer('ScatterplotLayer', [dict(pos=[r.lon,r.lat], texto=f'{r.id_camion}; SIMULADO') for r in posiciones.itertuples()],
        get_position='pos', get_radius=100, get_fill_color=[30,100,220], pickable=True))
    centro = polilinea[len(polilinea)//2]
    return pdk.Deck(layers=capas, map_style=None, tooltip={'text':'{texto}'},
        initial_view_state=pdk.ViewState(longitude=centro[0], latitude=centro[1], zoom=9))


def recomendacion_tracking(alerta, alternativa, params, posicion, polilinea, episodio,
                            buffer_m, stock_disponible_t, r_respaldo_d, p_persistencia=1.0):
    """Adapta el residual; la decisión selecciona por coordenada del episodio.

    Acepta la general antigua o el catálogo con alternativas por exclusión.
    Devuelve origen, metadatos y errores aislados para mostrarlos por alerta.
    """
    from logirisk.tracking.decision import recomendar_desvio
    residual = {k: alerta.get('residual_'+k) for k in
                ('estado', 'esperado_d', 'p90_d', 'n', 'n_cerrados')}
    return recomendar_desvio(alerta, alternativa, residual, params, posicion=posicion,
        polilinea=polilinea, episodio=episodio, buffer_m=buffer_m,
        stock_disponible_t=stock_disponible_t, r_respaldo_d=r_respaldo_d, p_persistencia=p_persistencia)
