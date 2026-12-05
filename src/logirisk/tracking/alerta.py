"""Exposición coincidente sobre ruta restante; nunca causalidad ni corte confirmado."""
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point
from shapely.ops import substring
from .flota import proyectar, numero, ROTULO


def _activos_en(episodios, t):
    t = pd.Timestamp(t)
    if pd.isna(t) or t.tzinfo is not None:
        raise ValueError('t debe ser fecha local Bolivia sin zona')
    return episodios[(pd.to_datetime(episodios.inicio) <= t) &
                     (episodios.abierto | (pd.to_datetime(episodios.fin) > t))].copy()


def episodios_activos(episodios, t):
    return _activos_en(episodios, t)


def evaluar_alerta(posicion, polilinea, episodios_activos, buffer_m,
                    indice_por_episodio_o_tramo=None, umbral=.3, *, velocidad_kmh=None,
                    origenes=None, fecha_consulta_max=None, distancia_max_ruta_m=100):
    """Una fila por cruce activo. Índices: mapping id_episodio→índice, o tabla
    con id_episodio e indice (puede venir de una unión con índices por tramo;
    se toma máximo si hay varios). Sin índice se conserva la exposición.
    Edad del dato usa máxima consulta de la fuente, no fecha del archivo.
    ETA es solo distancia/velocidad constante supuesta, en minutos.
    """
    linea, crs = proyectar(polilinea)
    radio = numero(buffer_m, 'buffer', estricto=True)
    limite = numero(umbral, 'umbral')
    if limite > 1:
        raise ValueError('umbral fuera de [0,1]')
    v = numero(velocidad_kmh if velocidad_kmh is not None else posicion['velocidad_kmh'], 'velocidad', estricto=True)
    lon, lat = float(posicion['lon']), float(posicion['lat'])
    if not (-70 <= lon <= -57 and -23 <= lat <= -9):
        raise ValueError('Posición fuera de Bolivia')
    punto = gpd.GeoSeries([Point(lon, lat)], crs=4326).to_crs(crs).iloc[0]
    distancia_max = numero(distancia_max_ruta_m, 'distancia máxima ruta')
    estado = 'fuera de ruta' if linea.distance(punto) > distancia_max else 'en ruta'
    avance = linea.project(punto)
    if linea.length-avance < .01:
        estado = 'camión en destino'
    if estado != 'en ruta':
        vacia = pd.DataFrame()
        vacia.attrs['estado'] = estado
        return vacia
    restante = substring(linea, avance, linea.length)
    activos = _activos_en(episodios_activos, posicion['t'])
    insuficientes = {}
    indices = indice_por_episodio_o_tramo
    if isinstance(indices, pd.DataFrame):
        clave = 'id_episodio' if 'id_episodio' in indices else 'id_tramo'
        if 'n_insuficiente' in indices:
            insuficientes = indices.groupby(clave).n_insuficiente.max().to_dict()
        indices = indices.groupby(clave).indice.max().to_dict()
    indices = {} if indices is None else indices
    consulta = pd.to_datetime(fecha_consulta_max)
    if fecha_consulta_max is None and origenes is not None and 'fecha_consulta' in origenes:
        consulta = pd.to_datetime(origenes.fecha_consulta).max()
    edad = None if pd.isna(consulta) else (pd.Timestamp(posicion['t'])-consulta).total_seconds()/3600
    filas = []
    puntos = gpd.GeoSeries(gpd.points_from_xy(activos.longitud, activos.latitud), crs=4326).to_crs(crs)
    for (_, ep), p in zip(activos.iterrows(), puntos):
        inter = restante.intersection(p.buffer(radio))
        if inter.is_empty:
            continue
        # El mínimo de las proyecciones de todos los componentes es el primer ingreso.
        def distancias(geo):
            if hasattr(geo, 'geoms'):
                return [d for g in geo.geoms for d in distancias(g)]
            return [restante.project(Point(c)) if restante.geom_type == 'LineString' else 0 for c in geo.coords]
        km = min(distancias(inter))/1000
        indice = indices.get(ep.id_episodio, indices.get(ep.get('id_tramo')))
        if indice is not None and not pd.isna(indice):
            indice = numero(indice, 'indice')
            if indice > 1:
                raise ValueError('indice fuera de [0,1]')
        severidad = 'sin índice' if indice is None or pd.isna(indice) else ('alta' if indice > limite else 'bajo umbral')
        insuficiente = bool(insuficientes.get(ep.id_episodio, insuficientes.get(ep.get('id_tramo'), False)))
        if insuficiente:
            severidad = 'alta (n insuficiente)' if indice is not None and not pd.isna(indice) and indice > limite else 'sin índice fiable'
        fuentes = [] if origenes is None else origenes[origenes.id_episodio == ep.id_episodio].to_dict('records')
        filas.append(dict(id_camion=posicion.get('id_camion'), id_episodio=ep.id_episodio,
                          severidad=severidad, n_insuficiente=insuficiente, indice=indice, km_al_cruce=km, km_ruta_cruce=avance/1000+km, eta_min=km/v*60,
                          edad_dato_h=edad, fecha_consulta_max=consulta, filas_origen=fuentes,
                          tipo='exposición coincidente', simulado=True, rotulo=ROTULO,
                          edad_dato_declarada='t − fecha_consulta máxima de la fuente (horas)'))
    filas.sort(key=lambda f: (f["km_al_cruce"], str(f["id_episodio"])))
    return pd.DataFrame(filas, columns=['id_camion', 'id_episodio', 'severidad', 'n_insuficiente', 'indice', 'km_al_cruce',
        'km_ruta_cruce', 'eta_min', 'edad_dato_h', 'fecha_consulta_max', 'filas_origen', 'tipo', 'simulado', 'rotulo', 'edad_dato_declarada'])
