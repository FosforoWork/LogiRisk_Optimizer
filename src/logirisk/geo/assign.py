"""Proximidad a secciones, sin interpretar la coordenada como sitio del bloqueo."""
import math

import geopandas as gpd
import pandas as pd
import numpy as np
import shapely
from shapely import STRtree

from logirisk.geo.routes import Catalogo


COLUMNAS = ["id_episodio", "id_tramo", "distancia_m", "n_candidatos", "ambiguo"]


def asignar_episodios(episodios: pd.DataFrame, catalogo: Catalogo,
                      *, buffer_m: float = 1000.0) -> pd.DataFrame:
    """Conserva todos los candidatos dentro del buffer (borde incluido).

    CRS métrico obtenido con estimate_utm_crs() del conjunto de tramos.
    buffer_m del tramo prevalece sobre el valor general. Orden por episodio,
    distancia e ID: la primera fila de cada episodio es su asignación principal;
    empates se resuelven por ID. Sin candidato, el episodio no tiene filas.
    `ambiguo` señala más de un candidato, no una probabilidad de ubicación.
    """
    if isinstance(buffer_m, bool) or not math.isfinite(buffer_m) or buffer_m <= 0:
        raise ValueError("buffer_m debe ser > 0 y finito")
    if episodios.id_episodio.duplicated().any():
        raise ValueError("id_episodio debe ser único")
    if (not episodios[['longitud', 'latitud']].apply(lambda s: s.map(
            lambda x: isinstance(x, (int, float)) and math.isfinite(x))).all().all()
            or not episodios.longitud.between(-70, -57).all()
            or not episodios.latitud.between(-23, -9).all()):
        raise ValueError("Coordenadas de episodios inválidas o fuera de Bolivia")
    if episodios.empty or catalogo.tramos.empty:
        return pd.DataFrame(columns=COLUMNAS)
    tramos = catalogo.tramos
    crs = tramos.estimate_utm_crs()
    lineas = tramos.to_crs(crs)
    puntos = gpd.GeoSeries(gpd.points_from_xy(episodios.longitud, episodios.latitud),
                           crs="EPSG:4326").to_crs(crs)
    limites = lineas.buffer_m.fillna(buffer_m).to_numpy(dtype=float) + 1e-6
    # Consulta vectorizada de cajas ampliadas, luego distancia exacta al segmento.
    # No se aproxima el círculo con polígonos: conserva el borde a 1 micrómetro.
    geometria = lineas.geometry.to_numpy()
    cajas = shapely.box(*lineas.bounds.to_numpy().T + np.array([-limites, -limites, limites, limites]))
    indice_punto, indice_tramo = STRtree(cajas).query(puntos.to_numpy(), predicate='intersects')
    distancias = shapely.distance(puntos.to_numpy()[indice_punto], geometria[indice_tramo])
    dentro = distancias <= limites[indice_tramo]
    ip, it, distancias = indice_punto[dentro], indice_tramo[dentro], distancias[dentro]
    if not len(ip):
        return pd.DataFrame(columns=COLUMNAS).sort_values(['id_episodio', 'distancia_m', 'id_tramo'], ignore_index=True)
    counts = np.bincount(ip, minlength=len(puntos))[ip]
    return pd.DataFrame(dict(id_episodio=episodios.id_episodio.to_numpy()[ip],
        id_tramo=lineas.id.to_numpy()[it], distancia_m=distancias,
        n_candidatos=counts, ambiguo=counts > 1), columns=COLUMNAS).sort_values(
        ["id_episodio", "distancia_m", "id_tramo"], ignore_index=True)
