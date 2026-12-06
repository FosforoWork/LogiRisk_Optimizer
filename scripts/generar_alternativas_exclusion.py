"""Añade al catálogo las alternativas por exclusión de zona (Valhalla exclude_polygons).

Entrada: JSON con una entrada por punto caliente
  {"<tramo>|<lat>|<lon>": {tramo, lat, lon, n, length, time, shape}, ...}
donde `shape` es el polyline (precisión 6) de la ruta devuelta por Valhalla al EXCLUIR un cuadrado
alrededor del punto, y length/time son del resumen (km, s).

Uso:
  python scripts/generar_alternativas_exclusion.py respuestas.json config/rutas/scz_cbba.json \
      --ruta scz-cbba --semilado-grados 0.01 --proveniencia "Valhalla 3.5.1 ... extracto ... md5 ..."

Escribe rutas[].alternativas_por_exclusion (campo opcional; el cargador de catálogo lo ignora).
Todo sale con verificada=false. Son rutas derivadas de ruteo sobre OSM: NO evidencia de transitabilidad.
"""
import argparse
import json
from pathlib import Path

from generar_catalogo_valhalla import decodificar, divergencia_m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('respuestas')
    ap.add_argument('catalogo')
    ap.add_argument('--ruta', required=True)
    ap.add_argument('--semilado-grados', type=float, default=0.01)
    ap.add_argument('--proveniencia', required=True)
    args = ap.parse_args()

    cat = json.loads(Path(args.catalogo).read_text(encoding='utf-8'))
    ruta = next(r for r in cat['rutas'] if r['id'] == args.ruta)
    principal = [c for t in cat['tramos'] if t['id'] in ruta['tramos'] for c in t['geometria']['coordinates']]
    resp = json.loads(Path(args.respuestas).read_text(encoding='utf-8'))
    d = args.semilado_grados
    fuente = ('OpenStreetMap vía ruteo Valhalla con exclude_polygons (' + args.proveniencia +
              '); geometría derivada de un ruteo, NO verificada en mapa')
    salida = []
    for clave in sorted(resp):
        r = resp[clave]
        forma = decodificar(r['shape'])
        fuera_m, _ = divergencia_m(principal, forma)
        extra_km = r['length'] - (ruta.get('longitud_km') or 0.0)
        salida.append(dict(
            tramo=r['tramo'],
            excluye=dict(lat=r['lat'], lon=r['lon'], semilado_grados=d, n_episodios=r['n'],
                         nota='punto caliente: coordenada de inicio de sección más frecuente del tramo (ABC)'),
            nombre=f"{ruta['nombre']} · desvío que evita ({r['lat']}, {r['lon']})",
            longitud_km=round(r['length'], 1), tiempo_h=round(r['time'] / 3600, 2),
            extra_km_vs_principal=round(extra_km, 1), fuera_de_ruta_km=round(fuera_m / 1000, 1),
            verificada=False, fuente_geometria=fuente,
            geometria=dict(type='LineString', coordinates=forma)))
    ruta['alternativas_por_exclusion'] = salida
    Path(args.catalogo).write_text(json.dumps(cat, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'{len(salida)} alternativas añadidas a {args.catalogo}')


if __name__ == '__main__':
    main()
