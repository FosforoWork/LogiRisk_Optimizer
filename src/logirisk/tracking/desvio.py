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


def cargar_alternativas(directorio):
    """Lee aparte el campo opcional rutas[].alternativa.

    Formato: {geometria: {type: LineString, coordinates: [...]}, verificada: bool}.
    Catálogos anteriores siguen devolviendo un mapping vacío.
    """
    alternativas = {}
    for archivo in sorted(Path(directorio).glob('*.json')):
        datos = json.loads(archivo.read_text(encoding='utf-8'))
        if not isinstance(datos, dict) or not isinstance(datos.get('rutas'), list) or not all(isinstance(r, dict) for r in datos['rutas']):
            raise ValueError('rutas debe ser una lista de objetos')
        for ruta in datos['rutas']:
            alt = ruta.get('alternativa')
            if alt is None:
                continue
            try:
                if not isinstance(alt, dict) or type(alt.get('verificada')) is not bool:
                    raise ValueError('alternativa requiere verificada bool')
                geo = alt.get('geometria', {})
                if not isinstance(geo, dict) or geo.get('type') != 'LineString':
                    raise ValueError('alternativa requiere LineString')
                proyectar(geo.get('coordinates'))
                if ruta['id'] in alternativas:
                    raise ValueError('Alternativa duplicada')
                alternativas[ruta['id']] = alt
            except (ValueError, TypeError, KeyError):
                alternativas[ruta.get('id', '')] = dict(error='alternativa inválida: requiere verificada bool y LineString válida')
    return alternativas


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
