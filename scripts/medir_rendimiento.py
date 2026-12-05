"""Medición offline por etapas; ejecutar desde la raíz, sin caché Streamlit."""
from time import perf_counter
import argparse
import os
import json
from pathlib import Path
from logirisk.ui.datos import cargar_snapshot, episodios_ventana
from logirisk.geo.routes import cargar_catalogo
from logirisk.geo.assign import asignar_episodios
from logirisk.risk.metrics import calcular_metricas
from logirisk.simulation import Params, serie_diaria, simular


def medir(csv='data/golden/data.csv', rutas='config/rutas'):
    tiempos = {}
    def etapa(nombre, fn):
        inicio = perf_counter()
        resultado = fn()
        tiempos[nombre] = perf_counter()-inicio
        return resultado
    df = etapa('leer CSV', lambda: cargar_snapshot(csv))
    e, _ = etapa('episodios DuckDB', lambda: episodios_ventana(df, '2021-01-01', df.fecha_consulta.max()))
    cat = cargar_catalogo(rutas)
    desde, hasta = '2021-01-01', df.fecha_consulta.max()
    a = etapa('asignación', lambda: asignar_episodios(e, cat))
    etapa('métricas', lambda: calcular_metricas(e, a, cat, desde=desde, hasta=hasta))
    serie = etapa('serie', lambda: serie_diaria(e, a, cat, 'scz-cbba', desde, hasta))
    resultados = etapa('simulación (3 × 1000)', lambda: [simular(Params(), serie, i, 1000, 14, 0, max_replicas_traza=0)[0] for i in (1, 2, 3)])
    tiempos['total etapas'] = sum(tiempos.values())
    return tiempos, resultados


def medir_app(csv='data/golden/data.csv', rutas='config/rutas'):
    """Primer render y rerun en AppTest (no verifica aspecto de navegador)."""
    from streamlit.testing.v1 import AppTest
    os.environ['LOGIRISK_DATA_DIR'] = str(Path(csv).resolve().parent)
    os.environ['LOGIRISK_ROUTES_DIR'] = str(Path(rutas).resolve())
    inicio = perf_counter()
    app = AppTest.from_file(Path('app.py').resolve(), default_timeout=60).run()
    frio = perf_counter()-inicio
    if app.exception or app.error:
        raise RuntimeError(f'AppTest falló: {app.exception}; {app.error}')
    inicio = perf_counter()
    app.run()
    if app.exception or app.error:
        raise RuntimeError('AppTest falló en rerun')
    return dict(primer_render_s=frio, rerun_s=perf_counter()-inicio)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--csv', default='data/golden/data.csv')
    parser.add_argument('--rutas', default='config/rutas')
    parser.add_argument('--app', action='store_true')
    args = parser.parse_args(argv)
    tiempos = medir_app(args.csv, args.rutas) if args.app else medir(args.csv, args.rutas)[0]
    print(json.dumps(tiempos, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
