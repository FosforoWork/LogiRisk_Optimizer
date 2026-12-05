"""Movimiento sintético en UTM local; ninguna posición representa un camión real."""
import math
from numbers import Integral, Real

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import LineString, Point

ROTULO = 'SIMULADO: flota simulada, no son camiones reales; posiciones sintéticas sobre polilínea; NO verificada en mapa'


def numero(valor, nombre, minimo=0, estricto=False):
    if (isinstance(valor, bool) or not isinstance(valor, Real) or not math.isfinite(valor)
            or (valor <= minimo if estricto else valor < minimo)):
        raise ValueError(f'{nombre} inválido')
    return float(valor)


def entero(valor, nombre, minimo=1):
    if isinstance(valor, bool) or not isinstance(valor, Integral) or valor < minimo:
        raise ValueError(f'{nombre} debe ser entero >= {minimo}')


def proyectar(polilinea):
    """Valida WGS84 en la caja de Bolivia y devuelve (línea métrica, CRS)."""
    try:
        coords = np.asarray(list(polilinea.coords) if isinstance(polilinea, LineString) else polilinea, dtype=float)
        if (coords.ndim != 2 or coords.shape[0] < 2 or coords.shape[1] != 2
                or not np.isfinite(coords).all() or not ((coords[:, 0] >= -70) & (coords[:, 0] <= -57)
                & (coords[:, 1] >= -23) & (coords[:, 1] <= -9)).all()):
            raise ValueError('Polilínea inválida o fuera de Bolivia')
        geo = gpd.GeoSeries([LineString(coords)], crs=4326)
        crs = geo.estimate_utm_crs()
        linea = geo.to_crs(crs).iloc[0]
        if linea.length <= 0 or not linea.is_valid:
            raise ValueError('Polilínea de longitud cero o inválida')
        return linea, crs
    except (TypeError, OverflowError) as exc:
        raise ValueError('Polilínea inválida') from exc


def simular_flota(polilinea, velocidad_kmh=60, intervalo_s=30, ruido_m=0,
                   n_camiones=3, seed=0, inicio='2026-01-01', escalon_s=60,
                   duracion_s=None):
    """Muestras desde salida hasta llegada, incluida la llegada exacta.

    Salidas cada escalon_s. duracion_s limita la ventana desde inicio; camiones
    aún no despachados no aparecen. Ruido gaussiano independiente por eje UTM.
    Distancia se integra en metros UTM, aproximación local a distancia geodésica.
    """
    linea, crs = proyectar(polilinea)
    v = numero(velocidad_kmh, 'velocidad', estricto=True) / 3.6
    paso = numero(intervalo_s, 'intervalo', estricto=True)
    ruido = numero(ruido_m, 'ruido')
    escalon = numero(escalon_s, 'escalon')
    entero(n_camiones, 'n_camiones'); entero(seed, 'seed', 0)
    inicio = pd.Timestamp(inicio)
    if pd.isna(inicio) or inicio.tzinfo is not None:
        raise ValueError('inicio debe ser fecha local Bolivia sin zona')
    viaje = linea.length / v
    horizonte = viaje + (n_camiones-1)*escalon if duracion_s is None else numero(duracion_s, 'duracion')
    muestras_estimadas = sum(max(0, math.ceil(min(viaje, horizonte-i*escalon)/paso)+1)
                             for i in range(n_camiones) if horizonte >= i*escalon)
    if muestras_estimadas > 500_000:
        raise ValueError('Demasiadas muestras (>500000); aumenta intervalo o reduce flota/ventana')
    rng = np.random.default_rng(seed)
    filas, puntos = [], []
    for i in range(n_camiones):
        disponible = min(viaje, horizonte-i*escalon)
        if disponible < 0:
            continue
        tiempos = np.unique(np.append(np.arange(0, disponible, paso), disponible))
        for s in tiempos:
            distancia = min(s*v, linea.length)
            p = linea.interpolate(distancia)
            dx, dy = rng.normal(0, ruido, 2)
            puntos.append(Point(p.x+dx, p.y+dy))
            filas.append(dict(id_camion=f'SIM-{i+1:03}', t=inicio+pd.Timedelta(seconds=i*escalon+s),
                              simulado=True, velocidad_kmh=velocidad_kmh, distancia_m=distancia,
                              rotulo=ROTULO))
    tabla = pd.DataFrame(filas, columns=['id_camion', 't', 'simulado', 'velocidad_kmh', 'distancia_m', 'rotulo'])
    gps = gpd.GeoSeries(puntos, crs=crs).to_crs(4326)
    tabla['lat'], tabla['lon'] = gps.y.to_numpy(), gps.x.to_numpy()
    return tabla


def ultimas_posiciones(polilinea, t, velocidad_kmh=60, intervalo_s=30,
                       ruido_m=0, n_camiones=3, seed=0):
    """Corte sintético O(n_camiones), cadencia GPS y llegada exacta."""
    linea, crs = proyectar(polilinea)
    v = numero(velocidad_kmh, 'velocidad', estricto=True)/3.6
    paso = numero(intervalo_s, 'intervalo', estricto=True)
    ruido = numero(ruido_m, 'ruido')
    entero(n_camiones, 'n_camiones'); entero(seed, 'seed', 0)
    viaje = linea.length/v
    rng = np.random.default_rng(seed)
    filas, puntos = [], []
    for i in range(n_camiones):
        disponible = viaje-i*viaje/n_camiones
        segundos = viaje if i == 0 else math.floor(disponible/paso)*paso
        distancia = min(segundos*v, linea.length)
        p = linea.interpolate(distancia)
        dx, dy = rng.normal(0, ruido, 2) if i else (0, 0)
        puntos.append(Point(p.x+dx, p.y+dy))
        filas.append(dict(id_camion=f'SIM-{i+1:03}', t=pd.Timestamp(t)-pd.Timedelta(seconds=disponible-segundos),
                          distancia_m=distancia, velocidad_kmh=velocidad_kmh,
                          simulado=True, rotulo=ROTULO))
    gps = gpd.GeoSeries(puntos, crs=crs).to_crs(4326)
    tabla = pd.DataFrame(filas)
    # Recorte exclusivamente del ruido en límites de la caja validada.
    tabla['lon'] = gps.x.to_numpy().clip(-70, -57)
    tabla['lat'] = gps.y.to_numpy().clip(-23, -9)
    return tabla
