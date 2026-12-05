"""Catálogo JSON offline, con IDs globales por tipo de entidad."""
from dataclasses import dataclass
import json
import math
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString


@dataclass
class Catalogo:
    tramos: gpd.GeoDataFrame
    rutas: pd.DataFrame


def _texto(valor):
    return isinstance(valor, str) and bool(valor.strip())


def cargar_catalogo(directorio="config/rutas") -> Catalogo:
    """Carga todos los *.json ordenados; referencias pueden cruzar archivos.

    Un directorio vacío es un catálogo vacío. No acepta directorios inexistentes.
    Las geometrías son objetos GeoJSON LineString WGS84 [longitud, latitud].
    """
    directorio = Path(directorio)
    if not directorio.is_dir():
        raise ValueError(f"No existe el directorio de catálogo: {directorio}")
    tramos, rutas = {}, {}
    for archivo in sorted(directorio.glob("*.json")):
        try:
            datos = json.loads(archivo.read_text(encoding="utf-8"))
            if not isinstance(datos, dict):
                raise ValueError("se espera un objeto JSON")
            for clave, destino in (("tramos", tramos), ("rutas", rutas)):
                if not isinstance(datos.get(clave), list):
                    raise ValueError(f"{clave} debe ser una lista")
                for registro in datos[clave]:
                    if not isinstance(registro, dict):
                        raise ValueError(f"{clave}: se espera un objeto")
                    ident = registro.get("id")
                    if not _texto(ident) or not _texto(registro.get("nombre")):
                        raise ValueError(f"{clave}: id y nombre deben ser textos no vacíos")
                    if ident in destino:
                        raise ValueError(f"{clave}: id duplicado {ident}")
                    destino[ident] = registro.copy()
        except (ValueError, OSError) as exc:
            raise ValueError(f"{archivo}: {exc}") from exc
    for ident, tramo in tramos.items():
        geo = tramo.get("geometria")
        if not isinstance(geo, dict) or geo.get("type") != "LineString":
            raise ValueError(f"Tramo {ident}: geometría debe ser LineString")
        coords = geo.get("coordinates")
        if not isinstance(coords, list) or len(coords) < 2:
            raise ValueError(f"Tramo {ident}: LineString requiere al menos dos coordenadas")
        for par in coords:
            if (not isinstance(par, list) or len(par) != 2 or
                    any(type(v) not in (int, float) or not math.isfinite(v) for v in par)):
                raise ValueError(f"Tramo {ident}: coordenadas [lon, lat] inválidas")
            if not (-70 <= par[0] <= -57 and -23 <= par[1] <= -9):
                raise ValueError(f"Tramo {ident}: coordenadas fuera de Bolivia")
        linea = LineString(coords)
        if not linea.is_valid or linea.is_empty or linea.length == 0:
            raise ValueError(f"Tramo {ident}: geometría inválida o de longitud cero")
        buffer = tramo.get("buffer_m")
        if "buffer_m" in tramo and (type(buffer) not in (int, float) or
                                   not math.isfinite(buffer) or buffer <= 0):
            raise ValueError(f"Tramo {ident}: buffer_m debe ser > 0 y finito")
        tramo["geometry"] = linea
    for ident, ruta in rutas.items():
        refs = ruta.get("tramos")
        if not isinstance(refs, list) or not refs or any(not _texto(t) for t in refs):
            raise ValueError(f"Ruta {ident}: tramos debe ser una lista no vacía de ids")
        if len(set(refs)) != len(refs):
            raise ValueError(f"Ruta {ident}: tramos duplicados")
        faltan = set(refs) - tramos.keys()
        if faltan:
            raise ValueError(f"Ruta {ident}: tramos inexistentes: {sorted(faltan)}")
        if type(ruta.get("verificada")) is not bool or not _texto(ruta.get("fuente_geometria")):
            raise ValueError(f"Ruta {ident}: verificada debe ser bool y fuente_geometria texto no vacío")
    return Catalogo(
        gpd.GeoDataFrame([dict(id=t, nombre=v["nombre"], buffer_m=v.get("buffer_m"),
                               geometry=v["geometry"]) for t, v in sorted(tramos.items())],
                         columns=["id", "nombre", "buffer_m", "geometry"], crs="EPSG:4326"),
        pd.DataFrame([rutas[r] for r in sorted(rutas)],
                     columns=["id", "nombre", "tramos", "verificada", "fuente_geometria"]),
    )
