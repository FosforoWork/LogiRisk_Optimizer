"""Orquestación síncrona: replica preparar/estimar sin importar app ni Streamlit."""
from collections import OrderedDict
from concurrent.futures import Future
from dataclasses import dataclass
from datetime import datetime
import hashlib
from io import BytesIO
import json
from pathlib import Path
from threading import RLock, Lock, BoundedSemaphore
from urllib.request import urlopen
from zoneinfo import ZoneInfo

import geopandas as gpd
import pandas as pd
from shapely.geometry import mapping, LineString
from logirisk.etl import source
from logirisk.geo.assign import asignar_episodios
from logirisk.risk.metrics import calcular_metricas
from logirisk.simulation import Params, serie_diaria, simular, comparar, replay
from logirisk.ui.datos import directorios, snapshot_referencia, episodios_ventana, filas_origen, comparar_hash
from logirisk.ui.corredor import cargar_corredor, perfil_longitudinal, estacionalidad, tiempo_viaje
from logirisk.ui.desvio import fraccion_desvio
from logirisk.ui.resultados import alertas, cadena_causal, LIMITES
from logirisk.ui.tracking import trayectoria_catalogo, corte_tracking, recomendacion_tracking
from logirisk.tracking.alerta import episodios_activos
from logirisk.tracking.desvio import cargar_alternativas, elegir_alternativa
from logirisk.tracking.flota import proyectar, simular_flota
from logirisk.tracking.transporte import TransporteParams
from .serializacion import limpiar, esquema, ZONA
from . import texto


class ErrorAPI(Exception):
    def __init__(self, status, codigo, datos=None):
        self.status, self.codigo, self.datos = status, codigo, datos


class Cache:
    """LRU acotada; construcción fuera del mutex, deduplicada por clave y generación."""
    def __init__(self, max_entries=8):
        self.valores = OrderedDict()
        self.lock = RLock()
        self.max_entries = max_entries
        self.pendientes = {}
        self.generacion = 0

    def obtener(self, clave, construir):
        with self.lock:
            if clave in self.valores:
                self.valores.move_to_end(clave)
                return self.valores[clave]
            token = (self.generacion, clave)
            futuro = self.pendientes.get(token)
            propietario = futuro is None
            if propietario:
                futuro = self.pendientes[token] = Future()
        if not propietario:
            return futuro.result()
        try:
            valor = construir()
            with self.lock:
                if token[0] == self.generacion:
                    self.valores[clave] = valor
                    while len(self.valores) > self.max_entries:
                        self.valores.popitem(last=False)
            futuro.set_result(valor)
            return valor
        except BaseException as exc:
            futuro.set_exception(exc)
            raise
        finally:
            with self.lock:
                self.pendientes.pop(token, None)

    def vaciar(self):
        with self.lock:
            self.valores.clear()
            self.generacion += 1


def clave(v):
    return hashlib.sha256(json.dumps(limpiar(v), sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def local(t):
    return pd.Timestamp(t).tz_convert(ZONA).tz_localize(None)


def pagina(df, limit, offset, nombre='filas'):
    # Desempate canónico estable, conservando duplicados y columnas originales.
    if not df.empty:
        preferidas = [c for c in ('escenario', 'dia', 'id_quiebre', 'id_evento', 'tramo', 'id_episodio', 'fecha_reporte', 'latitud', 'longitud') if c in df]
        if preferidas:
            df = df.sort_values(preferidas, kind='stable', na_position='last')
        if 'fecha_reporte' in df:
            orden = df.apply(lambda r: json.dumps(limpiar(r.to_dict()), sort_keys=True), axis=1)
            df = df.assign(_orden=orden).sort_values(preferidas+['_orden'], kind='stable').drop(columns='_orden')
    return {nombre: df.iloc[offset:offset+limit], 'limit': limit, 'offset': offset, 'hay_mas': offset+limit < len(df), 'total': len(df)}


@dataclass(frozen=True)
class Snapshot:
    sha: str | None
    df: object
    cobertura: dict
    datos: dict
    advertencias: list


class Servicio:
    def __init__(self, data_dir=None, routes_dir=None, *, opener=urlopen):
        datos, rutas = directorios()
        self.path = Path(data_dir if data_dir is not None else datos)/'data.csv'
        self.routes_dir = Path(routes_dir if routes_dir is not None else rutas)
        self.opener = opener
        self.snapshots, self.historias, self.catalogos = Cache(), Cache(), Cache()
        self.estados = Cache()
        self.selecciones, self.resultados, self.frames = Cache(), Cache(), Cache()
        self.cortes = Cache()
        self.geometrias = Cache()
        self.actualizacion = Lock()
        self.admision = BoundedSemaphore(3)
        self.calculo = Lock()
        self.version_lock = RLock()
        self.version = None

    def snapshot(self):
        try:
            st = self.path.stat()
        except FileNotFoundError:
            return self._snapshot()
        return self.estados.obtener((st.st_ino, st.st_mtime_ns, st.st_ctime_ns, st.st_size), self._snapshot)

    def _snapshot(self):
        try:
            contenido = self.path.read_bytes()
            stat = self.path.stat()
        except FileNotFoundError:
            with self.version_lock:
                for cache in (self.historias, self.selecciones, self.resultados, self.frames, self.cortes):
                    cache.vaciar()
                self.version = None
            return Snapshot(None, None, dict(desde=None, hasta=None),
                dict(disponible=False, legible=False, solo_lectura=snapshot_referencia(self.path), bytes=None,
                     modificacion=None, referencia_desvio=None, fuente='ABC vía transitabilidad-bolivia', estado='ausente'), ['Sin snapshot local.'])
        sha = hashlib.sha256(contenido).hexdigest()
        with self.version_lock:
            if self.version != sha:
                for cache in (self.historias, self.selecciones, self.resultados, self.frames, self.cortes):
                    cache.vaciar()
                self.version = sha
        def leer():
            try:
                return source.leer(BytesIO(contenido))
            except Exception:
                return None
        df = self.snapshots.obtener(sha, leer)
        cobertura = dict(desde=None, hasta=None)
        avisos = []
        referencia = None
        if df is not None and not df.empty:
            cobertura = dict(desde=df.fecha_consulta.min(), hasta=df.fecha_consulta.max())
            e, v = self.historia(sha, df, False)
            referencia = fraccion_desvio(df, e, v)
        elif df is not None:
            avisos.append('Snapshot sin filas: no hay cobertura disponible.')
        else:
            avisos.append('No se pudo leer el snapshot local.')
        return Snapshot(sha, df, cobertura,
            dict(disponible=True, legible=df is not None, solo_lectura=snapshot_referencia(self.path),
                 bytes=len(contenido), modificacion=datetime.fromtimestamp(stat.st_mtime, ZoneInfo(ZONA)),
                 referencia_desvio=referencia, fuente='ABC vía transitabilidad-bolivia',
                 estado='disponible' if df is not None else 'invalido'), avisos)

    def exigir(self, s, esperado=None):
        if esperado is not None and esperado != s.sha:
            raise ErrorAPI(409, 'SNAPSHOT_CAMBIO')
        if s.sha is None:
            raise ErrorAPI(404, 'SNAPSHOT_AUSENTE')
        if s.df is None:
            raise ErrorAPI(503, 'SNAPSHOT_INVALIDO')

    def sobre(self, s, datos=None, advertencias=(), catalogo=None):
        r = dict(sha256=s.sha, cobertura=s.cobertura,
                 advertencias=list(dict.fromkeys([texto.SUPUESTO, texto.FUENTE, *s.advertencias, *advertencias])))
        if datos is not None:
            r.update(datos=datos, esquema=esquema(datos))
        if catalogo is not None:
            r['sha256_catalogo'] = catalogo
        return r

    def historia(self, sha, df, incluir_d):
        return self.historias.obtener(clave([sha, incluir_d]), lambda: episodios_ventana(df, incluir_d=incluir_d))

    def catalogo(self):
        try:
            huellas = [(f.name, hashlib.sha256(f.read_bytes()).hexdigest()) for f in sorted(self.routes_dir.glob('*.json'))]
            sha = clave(huellas)
            def cargar():
                cat = cargar_corredor(self.routes_dir)
                alternativas = cargar_alternativas(self.routes_dir)
                despues = [(f.name, hashlib.sha256(f.read_bytes()).hexdigest()) for f in sorted(self.routes_dir.glob('*.json'))]
                if huellas != despues:
                    raise ValueError('Catálogo cambió durante lectura')
                return cat, alternativas
            cat, alternativas = self.catalogos.obtener(sha, cargar)
            return sha, cat, alternativas
        except Exception as exc:
            raise ErrorAPI(503, 'CATALOGO_INVALIDO') from exc

    def preparar(self, s, seleccion):
        self.exigir(s, seleccion.sha256)
        if seleccion.ruta_id != 'scz-cbba':
            raise ErrorAPI(404, 'RUTA_NO_EXISTE')
        if s.df.empty or pd.isna(s.cobertura['desde']) or pd.isna(s.cobertura['hasta']):
            raise ErrorAPI(422, 'VENTANA_INVALIDA')
        sha_cat, cat, _ = self.catalogo()
        desde = local(seleccion.desde)
        predeterminado = s.cobertura['hasta'].normalize()+pd.Timedelta(days=1)
        hasta = local(seleccion.hasta) if seleccion.hasta else predeterminado
        inicio, fin = max(desde, s.cobertura['desde'].normalize()), min(hasta, s.cobertura['hasta'])
        if inicio >= fin:
            raise ErrorAPI(422, 'VENTANA_INVALIDA')
        avisos = [texto.EXPOSICION]
        if not cat.rutas.iloc[0].verificada:
            avisos.append(texto.RUTA)
        if inicio-desde >= pd.Timedelta(days=1) or (hasta != predeterminado and hasta-fin >= pd.Timedelta(days=1)):
            avisos.append('Ventana recortada a la cobertura disponible.')
        k = clave([s.sha, sha_cat, seleccion.ruta_id, inicio, fin, seleccion.incluir_d, seleccion.buffer_m])
        def calcular():
            e, v = self.historia(s.sha, s.df, seleccion.incluir_d)
            e = e[(e.fin > inicio) & (e.inicio < fin)].reset_index(drop=True)
            v = v[v.id_episodio.isin(e.id_episodio)]
            a = asignar_episodios(e, cat, buffer_m=seleccion.buffer_m)
            t, r, pool = calcular_metricas(e, a, cat, desde=inicio, hasta=fin)
            serie = serie_diaria(e, a, cat, seleccion.ruta_id, inicio, fin)
            return e, filas_origen(s.df, v), a, t, r, pool, serie
        preparado = self.selecciones.obtener(k, calcular)
        if preparado[3].n_insuficiente.any():
            avisos.append('n insuficiente: algunas métricas tienen menos de 30 episodios.')
        return k, sha_cat, cat, preparado, dict(desde=inicio, hasta=fin), avisos

    def corredor(self, s, seleccion):
        _, sha, cat, p, ventana, avisos = self.preparar(s, seleccion)
        e, o, a, t, r, pool, serie = p
        viaje = tiempo_viaje(self.routes_dir, r, t)
        if self.catalogo()[0] != sha:
            raise ErrorAPI(409, 'CATALOGO_CAMBIO')
        viaje['procedencia_longitud'] = 'Valhalla trip.summary.length; distinta de longitud UTM del perfil'
        if viaje['error']:
            viaje['error'] = 'Tiempo configurado inválido; se usa catálogo o defecto.'
        datos = dict(ruta=cat.rutas.iloc[0].to_dict(), perfil=perfil_longitudinal(cat, t),
            tramos=t, rutas=r, pooling=pool, estacionalidad=estacionalidad(e, a, serie, ventana['desde'], ventana['hasta']),
            viaje=viaje, alertas_tramos=alertas(t, seleccion.umbral), alertas_rutas=alertas(r, seleccion.umbral),
            asignaciones=a, solicitud=seleccion.model_dump(), ventana_efectiva=ventana)
        return self.sobre(s, datos, avisos, sha)

    def actualizar(self):
        s = self.snapshot()
        if snapshot_referencia(self.path):
            raise ErrorAPI(409, 'SOLO_LECTURA')
        if not self.actualizacion.acquire(blocking=False):
            raise ErrorAPI(409, 'ACTUALIZACION_EN_CURSO')
        remoto = None
        try:
            remoto = source.hash_remoto(opener=self.opener)
            estado = comparar_hash(s.sha or '', remoto)
            descargado = estado != 'al día'
            if descargado:
                source.actualizar(self.path, opener=self.opener)
            nuevo = self.snapshot()
            return self.sobre(nuevo, dict(estado='actualizado' if descargado else estado, hash_remoto=remoto,
                descargado=descargado, snapshot_conservado=not descargado and s.sha is not None, solo_lectura=False))
        except Exception as exc:
            raise ErrorAPI(502, 'ACTUALIZACION_FALLIDA', dict(estado='sin red', hash_remoto=remoto,
                descargado=False, snapshot_conservado=s.sha is not None, solo_lectura=False)) from exc
        finally:
            self.actualizacion.release()

    def geometria(self, s, uso, tolerancia, esperado=None, ruta_id='scz-cbba'):
        sha, cat, _ = self.catalogo()
        if esperado and esperado != sha:
            raise ErrorAPI(409, 'CATALOGO_CAMBIO')
        representacion = self.geometrias.obtener(clave([sha, uso, tolerancia, ruta_id]),
            lambda: self._geometria(s, uso, tolerancia, sha, ruta_id))
        # El sobre de snapshot no forma parte de la caché de representación.
        return self.sobre(s, representacion['datos'], [*([] if cat.rutas.iloc[0].verificada else [texto.RUTA]), 'La tolerancia métrica no garantiza error relativo de longitud. Sin elevación de terreno.'], sha)

    def _geometria(self, s, uso, tolerancia, esperado=None, ruta_id='scz-cbba'):
        if ruta_id != 'scz-cbba':
            raise ErrorAPI(404, 'RUTA_NO_EXISTE')
        sha, cat, _ = self.catalogo()
        if esperado and esperado != sha:
            raise ErrorAPI(409, 'CATALOGO_CAMBIO')
        coords = trayectoria_catalogo(cat, 'scz-cbba')
        _, crs = proyectar(coords)
        lineas = cat.tramos.to_crs(crs).set_index('id')
        features, metadatos = [], []
        n_original, n_simple = 1, 1
        for ident in cat.rutas.iloc[0].tramos:
            row = lineas.loc[ident]
            original = row.geometry
            simple = original.simplify(tolerancia, preserve_topology=False)
            geo = gpd.GeoSeries([simple], crs=crs).to_crs(4326).iloc[0]
            meta = dict(id_tramo=ident, puntos_originales=len(original.coords), puntos_simplificados=len(simple.coords),
                longitud_original_km=original.length/1000, longitud_simplificada_km=simple.length/1000,
                delta_longitud_km=(simple.length-original.length)/1000)
            metadatos.append(meta)
            n_original += len(original.coords)-1
            n_simple += len(simple.coords)-1
            features.append(dict(type='Feature', id=ident, properties=dict(id_tramo=ident, nombre=row.nombre,
                verificada=bool(cat.rutas.iloc[0].verificada)), geometry=mapping(geo)))
        datos = dict(geojson=dict(type='FeatureCollection', features=features), uso=uso, tolerancia_m=tolerancia,
            puntos_originales=n_original, puntos_simplificados=n_simple, por_tramo=metadatos)
        for c in ('longitud_original_km', 'longitud_simplificada_km', 'delta_longitud_km'):
            datos[c] = sum(m[c] for m in metadatos)
        return self.sobre(s, datos, [*([] if cat.rutas.iloc[0].verificada else [texto.RUTA]), 'La tolerancia métrica no garantiza error relativo de longitud. Sin elevación de terreno.'], sha)

    def simular(self, s, solicitud):
        if not self.admision.acquire(blocking=False):
            raise ErrorAPI(429, 'COMPUTO_OCUPADO')
        try:
            with self.calculo:
                k, sha, cat, p, ventana, avisos = self.preparar(s, solicitud)
                e, o, a, t, r, pool, serie = p
                if not serie.any(axis=1).any():
                    return self.sobre(s, dict(resultado_id=None, estado='sin_dias_bloqueados', escenarios={}, comparacion=None),
                                      [*avisos, 'Serie sin días bloqueados; no se ejecuta simulación ni replay.'], sha)
                if max(solicitud.longitud_bloque, solicitud.dias_replay) > len(serie):
                    raise ErrorAPI(422, 'HISTORIA_INSUFICIENTE')
                if solicitud.n_replicas*solicitud.params.horizonte_dias > 8000000:
                    raise ErrorAPI(413, 'ENTRADA_EXCESIVA')
                ident = clave(['api-v1.1', k, solicitud.params.model_dump(), solicitud.n_replicas,
                               solicitud.longitud_bloque, solicitud.dias_replay, solicitud.seed])
                def calcular():
                    params = Params(**solicitud.params.model_dump())
                    escenarios = {i: simular(params, serie, i, solicitud.n_replicas, solicitud.longitud_bloque,
                        solicitud.seed, max_replicas_traza=0)[0] for i in (1, 2, 3)}
                    rep, trazas = replay(params, serie, e, o, solicitud.dias_replay)
                    return dict(sha=s.sha, catalogo=sha, escenarios=escenarios, replay=rep, trazas=trazas,
                                episodios=e, origenes=o, avisos=avisos)
                resultado = self.resultados.obtener(ident, calcular)
                return self.sobre(s, dict(resultado_id=ident, estado='calculado',
                    escenarios={i: {k:v for k,v in x.items() if k != 'replicas'} for i,x in resultado['escenarios'].items()},
                    comparacion=comparar(*(resultado['escenarios'][i] for i in (1,2,3)))), avisos, sha)
        finally:
            self.admision.release()

    def resultado(self, s, ident):
        with self.resultados.lock:
            if ident not in self.resultados.valores:
                raise ErrorAPI(404, 'RESULTADO_NO_EXISTE')
            r = self.resultados.valores[ident]
        self.exigir(s, r['sha'])
        if self.catalogo()[0] != r['catalogo']:
            raise ErrorAPI(409, 'CATALOGO_CAMBIO')
        return r

    def tracking(self, s, solicitud):
        self.exigir(s, solicitud.sha256)
        sha = self.catalogo()[0]
        return self.cortes.obtener(clave([s.sha, sha, solicitud.model_dump()]), lambda: self._tracking(s, solicitud))

    def _tracking(self, s, solicitud):
        _, sha, cat, preparado, ventana, avisos = self.preparar(s, solicitud)
        e, vinculos = self.historia(s.sha, s.df, solicitud.incluir_d)
        origenes = filas_origen(s.df, vinculos)
        _, _, a, t, _, _, _ = preparado
        indices = a.merge(t[['id_tramo', 'indice', 'n_insuficiente']], on='id_tramo')
        polilinea = trayectoria_catalogo(cat, solicitud.ruta_id)
        hora = local(solicitud.t) if solicitud.t else s.cobertura['hasta']
        if solicitud.transporte is not None:
            tabla, inicio = self._trayectoria_transporte(s, solicitud)
            visibles = tabla[tabla.t <= hora].sort_values('t').groupby('id_camion', sort=False).tail(1).copy()
            visibles['edad_gps_s'] = (hora-visibles.t).dt.total_seconds()
            salidas = {v['id_camion']: v.get('salida') for v in tabla.attrs.get('viajes', [])}
            viajes_corte = [dict(id_camion=r.id_camion, salida=salidas.get(r.id_camion),
                llegada=r.t if r.estado == 'entregado' else None, estado=r.estado,
                ruta_utilizada=r.ruta_utilizada, distancia_recorrida_m=r.distancia_recorrida_m,
                espera_h=r.espera_h, costo_total_usd=r.costo_acumulado_usd)
                for r in visibles.itertuples()]
            return self.sobre(s, dict(posiciones=visibles, activos=episodios_activos(e, hora),
                alertas=[], recomendaciones=[], alternativas={}, t=hora, ventana_efectiva=ventana,
                viajes=viajes_corte, decisiones=[d for d in tabla.attrs.get('decisiones', [])
                    if pd.Timestamp(d.get('t', inicio)) <= hora], modo='transporte'),
                [*avisos, 'Replay retrospectivo; no reconstruye disponibilidad histórica de reportes.',
                 'Costos SUPUESTOS; alternativas NO verificadas.'], sha)
        posiciones, activos, alertas_t = corte_tracking(polilinea, e, origenes, hora,
            velocidad_kmh=solicitud.velocidad_kmh, intervalo_s=solicitud.intervalo_s, ruido_m=solicitud.ruido_m,
            n_camiones=solicitud.n_camiones, seed=solicitud.seed, minimo_n=solicitud.minimo_n,
            buffer_m=solicitud.buffer_m, indices=indices, umbral=solicitud.umbral,
            fecha_consulta_max=s.cobertura['hasta'], perfil=perfil_longitudinal(cat, t))
        sha_actual, _, alternativas = self.catalogo()
        if sha_actual != sha:
            raise ErrorAPI(409, 'CATALOGO_CAMBIO')
        alt = alternativas.get(solicitud.ruta_id)
        if alt is None:
            avisos.append('sin alternativa en catálogo; no se sugiere desvío')
        elif alt.get('error'):
            avisos.append(alt['error'])
        recomendaciones = []
        geometrias_alternativas = {}
        params = Params(**solicitud.params.model_dump())
        for _, alerta in alertas_t.iterrows():
            pos = posiciones.set_index('id_camion').loc[alerta.id_camion]
            ep = activos.set_index('id_episodio').loc[alerta.id_episodio]
            reco = recomendacion_tracking(alerta, alt, params, pos, polilinea, ep, solicitud.buffer_m,
                solicitud.stock_disponible_t if solicitud.stock_disponible_t is not None else params.stock_inicial_t+params.stock_seguridad_t,
                solicitud.r_respaldo_d, solicitud.p_persistencia)
            c = alt if alt and not alt.get('error') else {}
            elegida, _, _ = elegir_alternativa(ep, c.get('alternativas_por_exclusion', []),
                c.get('alternativa_general') if 'alternativas_por_exclusion' in c else (c or None))
            for campo in ('terminos_p90', 'datos_alternativa', 'punto_decision', 'residual', 'fuente_R', 'decision_sensible_a_R'):
                reco.setdefault(campo, None)
            for campo in ('supuestos', 'sensibilidad', 'errores_exclusion'):
                reco.setdefault(campo, [])
            # La selección se reutiliza; solo el render se simplifica a 10 m.
            if elegida:
                elegida = {k: elegida.get(k) for k in ('nombre','verificada','fuente_geometria','geometria','tramo','excluye','longitud_km','tiempo_h','extra_km_vs_principal','fuera_de_ruta_km','p_ex','indice_riesgo')}
                linea, crs = proyectar(elegida['geometria']['coordinates'])
                simple = linea.simplify(10, preserve_topology=False)
                elegida['geometria'] = mapping(gpd.GeoSeries([simple], crs=crs).to_crs(4326).iloc[0])
                elegida['simplificacion'] = dict(tolerancia_m=10, puntos_originales=len(linea.coords), puntos_simplificados=len(simple.coords),
                    longitud_original_km=linea.length/1000, longitud_simplificada_km=simple.length/1000,
                    delta_longitud_km=(simple.length-linea.length)/1000)
            if elegida:
                referencia = clave(elegida['geometria'])
                geometrias_alternativas[referencia] = dict(geometria=elegida['geometria'], simplificacion=elegida.pop('simplificacion'))
                elegida['geometria'] = None
                elegida['geometria_ref'] = referencia
            reco.update(id_camion=alerta.id_camion, id_episodio=alerta.id_episodio, alternativa_elegida=elegida)
            recomendaciones.append(reco)
        if not alertas_t.empty:
            alertas_t = alertas_t.sort_values(['id_camion', 'km_al_cruce', 'id_episodio']).copy()
            alertas_t['tipo'] = 'simulado'
        if hora > s.cobertura['hasta']:
            avisos.append('Corte posterior a cobertura: abiertos persistidos por SUPUESTO.')
        if hora < s.cobertura['hasta']:
            avisos.append('Corte retrospectivo: no reconstruye disponibilidad de reportes.')
        return self.sobre(s, dict(posiciones=posiciones, activos=activos, alertas=alertas_t,
            recomendaciones=recomendaciones, alternativas=geometrias_alternativas, t=hora, ventana_efectiva=ventana), [*avisos, *([] if cat.rutas.iloc[0].verificada else [texto.ROTULO]), texto.SESGO], sha)

    def _trayectoria_transporte(self, s, solicitud):
        sha, cat, alternativas = self.catalogo()
        polilinea = trayectoria_catalogo(cat, solicitud.ruta_id)
        inicio = local(solicitud.inicio) if solicitud.inicio else s.cobertura['hasta']
        if pd.isna(inicio):
            raise ErrorAPI(422, 'VENTANA_INVALIDA')
        episodios, _ = self.historia(s.sha, s.df, solicitud.incluir_d)
        valores = solicitud.model_dump(exclude={'limit', 'offset', 't', 'minimo_n',
            'stock_disponible_t', 'r_respaldo_d', 'p_persistencia'})
        def calcular():
            return simular_flota(polilinea, solicitud.velocidad_kmh, solicitud.intervalo_s,
                solicitud.ruido_m, solicitud.n_camiones, solicitud.seed, inicio,
                solicitud.escalon_s, solicitud.duracion_s,
                transporte=TransporteParams(**solicitud.transporte.model_dump()),
                episodios=episodios, alternativas=alternativas.get(solicitud.ruta_id),
                politica=solicitud.politica, buffer_m=solicitud.buffer_m)
        tabla = self.frames.obtener(clave([s.sha, sha, 'transporte', valores]), calcular)
        return tabla, inicio

    def posiciones(self, s, solicitud):
        self.exigir(s, solicitud.sha256)
        if solicitud.ruta_id != 'scz-cbba':
            raise ErrorAPI(404, 'RUTA_NO_EXISTE')
        if solicitud.transporte is not None:
            tabla, inicio = self._trayectoria_transporte(s, solicitud)
            comparacion = []
            for politica in ('esperar', 'ahorro_estable'):
                resultado, _ = self._trayectoria_transporte(s, solicitud.model_copy(update={'politica': politica}))
                viajes = resultado.attrs.get('viajes', [])
                entregados = sum(v.get('estado') == 'entregado' for v in viajes)
                comparacion.append(dict(politica=politica,
                    costo_total_usd=sum(v.get('costo_total_usd', 0) for v in viajes),
                    viajes_entregados=entregados, viajes_pendientes=len(viajes)-entregados,
                    espera_total_h=sum(v.get('espera_h', 0) for v in viajes)))
            return self.sobre(s, dict(**pagina(tabla, solicitud.limit, solicitud.offset), inicio=inicio,
                comparacion=comparacion,
                alternativas_descartadas=tabla.attrs.get('alternativas_descartadas', []),
                significado_inicio='salida programada; trayectoria con decisiones de transporte',
                viajes=tabla.attrs.get('viajes', []), decisiones=tabla.attrs.get('decisiones', []),
                modo='transporte'), ['SIMULADO; costos SUPUESTOS; alternativas NO verificadas.',
                'Replay retrospectivo; no reconstruye disponibilidad histórica de reportes.'], self.catalogo()[0])
        sha, cat, _ = self.catalogo()
        polilinea = trayectoria_catalogo(cat, solicitud.ruta_id)
        inicio = local(solicitud.inicio) if solicitud.inicio else s.cobertura['hasta']
        if pd.isna(inicio):
            raise ErrorAPI(422, 'VENTANA_INVALIDA')
        # Presupuesto comprobado antes de generar coordenadas.
        import math
        linea, _ = proyectar(polilinea)
        viaje = linea.length/(solicitud.velocidad_kmh/3.6)
        horizonte = solicitud.duracion_s if solicitud.duracion_s is not None else viaje+(solicitud.n_camiones-1)*solicitud.escalon_s
        muestras = sum(max(0, math.ceil(min(viaje, horizonte-i*solicitud.escalon_s)/solicitud.intervalo_s)+1)
            for i in range(solicitud.n_camiones) if horizonte >= i*solicitud.escalon_s)
        if muestras > 500000:
            raise ErrorAPI(413, 'ENTRADA_EXCESIVA')
        valores = solicitud.model_dump(exclude={'limit','offset'})
        def calcular():
            return simular_flota(polilinea, solicitud.velocidad_kmh, solicitud.intervalo_s, solicitud.ruido_m,
                solicitud.n_camiones, solicitud.seed, inicio, solicitud.escalon_s, solicitud.duracion_s).sort_values(['t','id_camion'])
        tabla = self.frames.obtener(clave([s.sha, sha, valores]), calcular)
        return self.sobre(s, dict(**pagina(tabla, solicitud.limit, solicitud.offset), inicio=inicio,
            significado_inicio='instante de salida de viaje fijo; distinto del corte'), ([] if cat.rutas.iloc[0].verificada else [texto.ROTULO, texto.RUTA]), sha)
