"""Convierte una respuesta de Valhalla /route (alternates) en un catálogo de rutas.

Uso:
  python scripts/generar_catalogo_valhalla.py respuesta.json salida.json \
      --id scz-cbba --nombre "Santa Cruz – Cochabamba" \
      --proveniencia "Valhalla 3.5.1, extracto Geofabrik bolivia-latest (md5 ...)"

La geometría proviene de OpenStreetMap vía ruteo: NO es una geometría verificada.
Todo sale con verificada=false hasta que alguien la revise sobre un mapa.
"""
import argparse
import json
import math
from pathlib import Path

import geopandas as gpd
from shapely.geometry import LineString

PRECISION = 1e-6  # Valhalla codifica el shape con precisión 6
TRAMO_KM = 50.0
TOLERANCIA_M = 1.0


def decodificar(shape):
    """Polyline de Google con precisión 6 -> [[lon, lat], ...]."""
    coords, indice, lat, lon = [], 0, 0, 0
    while indice < len(shape):
        for eje in (0, 1):
            resultado, desplazamiento = 0, 0
            while True:
                b = ord(shape[indice]) - 63
                indice += 1
                resultado |= (b & 0x1F) << desplazamiento
                desplazamiento += 5
                if b < 0x20:
                    break
            delta = ~(resultado >> 1) if resultado & 1 else resultado >> 1
            if eje == 0:
                lat += delta
            else:
                lon += delta
        coords.append([round(lon * PRECISION, 5), round(lat * PRECISION, 5)])
    return coords


def metrica(coords):
    serie = gpd.GeoSeries([LineString(coords)], crs=4326)
    return serie, serie.estimate_utm_crs()


def trocear(coords, km=TRAMO_KM):
    """Parte la polilínea en tramos de ~km, devolviendo listas de coordenadas."""
    serie, crs = metrica(coords)
    linea = serie.to_crs(crs).iloc[0]
    n = max(1, math.ceil(linea.length / (km * 1000)))
    corte = [linea.length * i / n for i in range(n + 1)]
    puntos = [(d, c) for d, c in zip(_acumuladas(coords, crs), coords)]
    tramos = []
    for i in range(n):
        seg = [c for d, c in puntos if corte[i] <= d <= corte[i + 1]]
        if tramos and seg and seg[0] != tramos[-1][-1]:
            seg.insert(0, tramos[-1][-1])  # continuidad entre tramos
        tramos.append(seg)
    return [t for t in tramos if len(t) >= 2]


def _acumuladas(coords, crs):
    proj = gpd.GeoSeries(gpd.points_from_xy([c[0] for c in coords], [c[1] for c in coords]),
                         crs=4326).to_crs(crs)
    acumulada, total = [0.0], 0.0
    for a, b in zip(proj.iloc[:-1], proj.iloc[1:]):
        total += a.distance(b)
        acumulada.append(total)
    return acumulada


def divergencia_m(principal, alterna):
    """Longitud (m) de la alterna que queda fuera de la tolerancia de la principal."""
    _, crs = metrica(principal)
    p = gpd.GeoSeries([LineString(principal)], crs=4326).to_crs(crs).iloc[0]
    a = gpd.GeoSeries([LineString(alterna)], crs=4326).to_crs(crs).iloc[0]
    return a.difference(p.buffer(TOLERANCIA_M)).length, a.length


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('respuesta')
    ap.add_argument('salida')
    ap.add_argument('--id', required=True)
    ap.add_argument('--nombre', required=True)
    ap.add_argument('--proveniencia', required=True)
    ap.add_argument('--costing', default='truck', help='Costing usado en la petición original (por defecto truck)')
    ap.add_argument('--alterna', type=int, default=None, help='índice de alterna (1..); por defecto la más divergente')
    args = ap.parse_args()

    datos = json.loads(Path(args.respuesta).read_text(encoding='utf-8'))
    viajes = [datos['trip']] + [a['trip'] for a in datos.get('alternates', [])]
    formas = [decodificar(v['legs'][0]['shape']) for v in viajes]
    principal = formas[0]
    candidatas = []
    for i, forma in enumerate(formas[1:], start=1):
        fuera, total = divergencia_m(principal, forma)
        candidatas.append((i, fuera, total))
    print('alternativas (idx, m fuera de la ruta, m totales):', candidatas)
    elegido = args.alterna or max(candidatas, key=lambda c: c[1])[0]
    alterna = formas[elegido]

    fuente = ('OpenStreetMap vía ruteo Valhalla (' + args.proveniencia + '); '
              'geometría derivada de un ruteo, NO verificada en mapa')
    tramos = trocear(principal)
    salida = dict(
        tramos=[dict(id=f'{args.id}-t{i + 1:02d}', nombre=f'{args.nombre} · tramo {i + 1}',
                     geometria=dict(type='LineString', coordinates=t))
                for i, t in enumerate(tramos)],
        rutas=[dict(
            id=args.id, nombre=args.nombre,
            tramos=[f'{args.id}-t{i + 1:02d}' for i in range(len(tramos))],
            tiempo_base_h=viajes[0]['summary']['time']/3600,
            longitud_km=viajes[0]['summary']['length'], costing=args.costing,
            verificada=False, fuente_geometria=fuente,
            alternativa=dict(
                nombre=f'{args.nombre} · alternativa {elegido} (ruteo)',
                verificada=False, fuente_geometria=fuente,
                geometria=dict(type='LineString', coordinates=alterna)))])
    Path(args.salida).write_text(json.dumps(salida, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'{len(tramos)} tramos; principal {len(principal)} pts; alterna {elegido} {len(alterna)} pts -> {args.salida}')


if __name__ == '__main__':
    main()
