"""Auditoría offline del snapshot fijado; no descarga ni modifica datos."""
import argparse
from dataclasses import dataclass
import hashlib
from pathlib import Path
import sys

import pandas as pd
from logirisk.etl.source import leer
from logirisk.etl.episodes import construir_episodios
from logirisk.ui.datos import filas_origen
from logirisk.ui.desvio import CAMPO, fraccion_desvio

SHA256 = '30a82498ee722932aaf2efdfeea410348fe8f6b2d0df9e3e35e9a1c78ec4c0d3'
ORO = Path(__file__).resolve().parents[1] / 'data/golden/data.csv'


@dataclass(frozen=True)
class Cifra:
    nombre: str
    esperado: int | float
    obtenido: int | float
    fuente: str
    decimales: int | None = None

    @property
    def ok(self):
        if self.decimales is None:
            return self.obtenido == self.esperado
        return round(self.obtenido, self.decimales) == round(self.esperado, self.decimales)


def verificar_oro(path):
    path = Path(path)
    if not path.is_file():
        raise ValueError(f'Oro ausente: {path}. Recupera una copia archivada fuera del repo y verifica con sha256sum; master es mutable, sin URL inmutable verificada. Se requiere data.csv con SHA-256 {SHA256}.')
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != SHA256:
        raise ValueError(f'SHA-256 no coincide: esperado {SHA256}; obtenido {digest}. No se validan otras versiones. Recupera la copia archivada del equipo y verifica con sha256sum; master es mutable, sin URL inmutable verificada.')
    return path


def recalcular(path=ORO):
    """Referencias de plan §2/§3; duraciones comparadas a un decimal publicado.

    Toda la historia, incluidos abiertos con fin provisional. Sección y
    alternativa: moda por episodio, empates léxicos, sin contar filas como eventos.
    Simultáneos: corte local de Bolivia a mediodía, extremos inclusivos como
    la prueba de oro existente (convención de la referencia).
    """
    df = leer(verificar_oro(path))
    e, v = construir_episodios(df, desde=None)
    d, _ = construir_episodios(df, estado='d -%', desde=None)
    origen = filas_origen(df, v)

    def moda(s):
        m = s.dropna().astype(str).str.strip().str.lower().mode()
        return m.iloc[0] if len(m) else ''

    secciones = origen.groupby('id_episodio')['sección'].agg(moda).value_counts()
    alternativas = origen.groupby('id_episodio')[CAMPO].agg(moda).value_counts()
    cifras = []

    def agregar(nombre, esperado, obtenido, fuente='plan.md §2', decimales=None):
        cifras.append(Cifra(nombre, esperado, float(obtenido) if decimales is not None else int(obtenido), fuente, decimales))

    agregar('episodios e', 2617, len(e))
    for anio, n in {2020:86, 2021:377, 2022:436, 2023:457, 2024:469, 2025:262, 2026:530}.items():
        agregar(f'e año {anio}', n, (e.inicio.dt.year == anio).sum())
    for nombre, esperado, obtenido in [('mediana e (d)', 1.0, e.duracion_d.median()), ('P90 e (d)', 6.6, e.duracion_d.quantile(.9)), ('máximo e (d)', 46.2, e.duracion_d.max())]:
        agregar(nombre, esperado, obtenido, decimales=1)
    t = pd.Timestamp('2024-08-01 12:00')
    agregar('e activos 2024-08-01 12:00', 97, ((e.inicio <= t) & (e.fin >= t)).sum())
    agregar('secciones (moda por episodio)', 483, len(secciones))
    agregar('secciones >=30', 9, (secciones >= 30).sum())
    agregar('secciones >=10', 77, (secciones >= 10).sum())
    for texto, n in {'no se tiene alternativa de circulación':1645, 'circulación normal':614, 'existen desvios alternos':302, 'circulación por una vía':50, 'se habilitó un desvio alterno':6}.items():
        agregar(texto, n, alternativas.get(texto, 0), 'plan.md §3, fila 6')
    cifras.append(Cifra('fraccion_desvio (308/2617)', 308/2617, fraccion_desvio(df, e), 'plan.md §3, fila 6', 12))
    agregar('episodios d', 836, len(d), 'plan.md §3, fila 7')
    agregar('mediana d (d)', .5, d.duracion_d.median(), 'plan.md §3, fila 7', 1)
    agregar('P90 d (d)', 3.0, d.duracion_d.quantile(.9), 'plan.md §3, fila 7', 1)
    return cifras


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--csv', type=Path, default=ORO)
    args = parser.parse_args(argv)
    try:
        cifras = recalcular(args.csv)
    except (ValueError, OSError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 1
    print(f'SHA-256 verificado: {SHA256}')
    print('Duraciones: comparación redondeada a 1 decimal; obtenido sin redondear. Fechas locales Bolivia.')
    print('cifra (fuente de referencia) | esperado | obtenido | OK/FALLA')
    for c in cifras:
        print(f'{c.nombre} ({c.fuente}) | {c.esperado} | {c.obtenido} | {"OK" if c.ok else "FALLA"}')
    return int(any(not c.ok for c in cifras))


if __name__ == '__main__':
    sys.exit(main())
