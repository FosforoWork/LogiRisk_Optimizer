"""Alternativas declaradas en catálogo: no implican transitabilidad."""
import json
from pathlib import Path
import geopandas as gpd
from shapely.geometry import Point
from .flota import proyectar, numero

REGLA = ('Regla de decisión: plan.md §5; consultar Params: usar_alternativa, '
         'p_alternativa_disponible, p_bloqueo_alternativa, costo_extra_alternativa_usd_por_dia, '
         'costo_quiebre_usd_por_t y demanda_diaria_t. Considerar riesgo propio y residual esperado. '
         'Aquí se informa geometría y punto de decisión; tracking/decision.py estima conveniencia por alerta sin cambiar la política del motor.')


def _validar_alternativa(alt):
    if not isinstance(alt, dict) or type(alt.get('verificada')) is not bool:
        raise ValueError('requiere verificada bool')
    geo = alt.get('geometria')
    if not isinstance(geo, dict) or geo.get('type') != 'LineString':
        raise ValueError('requiere LineString')
    proyectar(geo.get('coordinates'))


def _punto_exclusion(alt):
    if not isinstance(alt.get('tramo'), str):
        raise ValueError('requiere tramo str')
    ex = alt.get('excluye')
    if not isinstance(ex, dict):
        raise ValueError('requiere excluye con lat/lon numéricos')
    lat = numero(ex.get('lat'), 'latitud', minimo=-90)
    lon = numero(ex.get('lon'), 'longitud', minimo=-180)
    if lat > 90 or lon > 180:
        raise ValueError('coordenadas de exclusión inválidas')
    return Point(lon, lat)


def cargar_alternativas(directorio):
    """Conserva la general y añade exclusiones válidas y errores por ruta.

    Sin el campo nuevo, conserva el contrato anterior. Los errores no incluyen
    contenido del catálogo ni rutas del sistema de archivos.
    """
    alternativas = {}
    for archivo in sorted(Path(directorio).glob('*.json')):
        datos = json.loads(archivo.read_text(encoding='utf-8'))
        if not isinstance(datos, dict) or not isinstance(datos.get('rutas'), list) or not all(isinstance(r, dict) for r in datos['rutas']):
            raise ValueError('rutas debe ser una lista de objetos')
        for ruta in datos['rutas']:
            alt = ruta.get('alternativa')
            if alt is None and 'alternativas_por_exclusion' not in ruta:
                continue
            try:
                if ruta['id'] in alternativas:
                    raise ValueError('Alternativa duplicada')
                if alt is not None:
                    _validar_alternativa(alt)
                general = None if alt is None else dict(alt)
            except (ValueError, TypeError, KeyError):
                general = dict(error='alternativa inválida: requiere verificada bool y LineString válida')
            resultado = dict(general or {})
            if 'alternativas_por_exclusion' in ruta:
                validas, errores = [], []
                entradas = ruta['alternativas_por_exclusion']
                if not isinstance(entradas, list):
                    errores.append('alternativas_por_exclusion inválidas: requiere lista')
                    entradas = []
                for i, entrada in enumerate(entradas):
                    try:
                        _validar_alternativa(entrada)
                        _punto_exclusion(entrada)
                        validas.append(dict(entrada))
                    except (ValueError, TypeError, KeyError):
                        errores.append(f'alternativa por exclusión {i+1} inválida: requiere verificada bool, LineString válida, tramo str y excluye con lat/lon numéricos')
                resultado.update(alternativa_general=general,
                    alternativas_por_exclusion=validas, errores_exclusion=errores,
                    tiempo_base_h=ruta.get('tiempo_base_h'))
            alternativas[ruta.get('id', '')] = resultado
    return alternativas


def elegir_alternativa(episodio, alternativas_por_exclusion, alternativa_general, *, tolerancia_m=2000):
    """Más cercana en UTM local del episodio (aproximación geodésica métrica).

    Empates exactos: mayor n_episodios; luego orden del catálogo. El fallback
    general y la ausencia no tienen distancia de exclusión (None).
    """
    tolerancia = numero(tolerancia_m, 'tolerancia')
    if not alternativas_por_exclusion:
        return alternativa_general, 'general' if alternativa_general is not None else None, None
    punto = gpd.GeoSeries([Point(episodio['longitud'], episodio['latitud'])], crs=4326)
    crs = punto.estimate_utm_crs()
    punto = punto.to_crs(crs).iloc[0]
    candidatos = []
    for i, alt in enumerate(alternativas_por_exclusion or []):
        try:
            if alt.get('error'):
                continue
            ex = _punto_exclusion(alt)
            distancia = punto.distance(gpd.GeoSeries([ex], crs=4326).to_crs(crs).iloc[0])
            n = numero(alt['excluye'].get('n_episodios', 0), 'n_episodios')
            if distancia <= tolerancia:
                candidatos.append((distancia, -n, i, alt))
        except (ValueError, TypeError, KeyError):
            continue
    if candidatos:
        distancia, _, _, alt = min(candidatos, key=lambda c: c[:3])
        return alt, 'exclusion', distancia
    return alternativa_general, 'general' if alternativa_general is not None else None, None


def _ultimo_punto_decision(posicion, polilinea, alternativa=None, *, tolerancia_m=1, km_al_cruce=None):
    if alternativa is None:
        return dict(estado='sin alternativa en catálogo; no se sugiere desvío', regla=REGLA)
    if type(alternativa.get('verificada')) is not bool:
        raise ValueError('alternativa requiere verificada bool')
    tolerancia = numero(tolerancia_m, "tolerancia", estricto=True)
    linea, crs = proyectar(polilinea)
    coords = alternativa['geometria']['coordinates']
    proyectar(coords)
    from shapely.geometry import LineString
    alt = gpd.GeoSeries([LineString(coords)], crs=4326).to_crs(crs).iloc[0]
    inicio = Point(alt.coords[0])
    if linea.distance(inicio) > tolerancia:
        raise ValueError('La alternativa debe iniciar sobre la ruta (tolerancia 1 m)')
    # Si comparte prefijo, buscar el primer segmento que se separa de la ruta.
    salida = alt.difference(linea.buffer(tolerancia))
    if salida.is_empty:
        raise ValueError('La alternativa no diverge de la ruta')
    partes = list(salida.geoms) if hasattr(salida, 'geoms') else [salida]
    primera = min((Point(g.coords[0]) for g in partes), key=alt.project)
    decision = linea.project(primera)
    p = gpd.GeoSeries([Point(posicion['lon'], posicion['lat'])], crs=4326).to_crs(crs).iloc[0]
    pasado = linea.project(p) > decision + .01
    punto = gpd.GeoSeries([linea.interpolate(decision)], crs=crs).to_crs(4326).iloc[0]
    if km_al_cruce is not None and decision/1000 > linea.project(p)/1000 + numero(km_al_cruce, 'km_al_cruce'):
        estado = 'la alternativa no evita la exposición detectada'
    else:
        estado = 'la alerta ya no permite desviar' if pasado else 'último punto de decisión en catálogo; disponibilidad no verificada'
    return dict(estado=estado, punto=[punto.x, punto.y], km_decision=decision/1000,
                verificada=alternativa['verificada'], regla=REGLA)


def ultimo_punto_decision(posicion, polilinea, alternativa=None, **kwargs):
    if isinstance(alternativa, dict) and alternativa.get('error'):
        return dict(estado=alternativa['error'], error=True, regla=REGLA)
    try:
        return _ultimo_punto_decision(posicion, polilinea, alternativa, **kwargs)
    except (ValueError, TypeError, KeyError, IndexError):
        return dict(estado='alternativa inválida: geometría o punto de divergencia no utilizable', error=True, regla=REGLA)
