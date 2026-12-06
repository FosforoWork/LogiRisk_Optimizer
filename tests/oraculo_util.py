"""Lectura del oráculo congelado (cifras que calculó app.py antes de retirar Streamlit)."""
import json
from pathlib import Path
import pandas as pd

DIR = Path(__file__).resolve().parent / 'oraculo'


def guardar_frame(df, nombre):
    c = df.copy(); c.attrs = {}
    c.to_parquet(DIR / f'{nombre}.parquet', index=True)
    (DIR / f'{nombre}.dtypes.json').write_text(json.dumps({k: str(v) for k, v in c.dtypes.items()}))
    assert_igual(leer(nombre), c)


def leer(nombre):
    df = pd.read_parquet(DIR / f'{nombre}.parquet')
    dtypes = json.loads((DIR / f'{nombre}.dtypes.json').read_text())
    return df.astype(dtypes)


def meta(nombre):
    return json.loads((DIR / f'{nombre}.json').read_text())


def assert_igual(actual, esperado):
    # parquet no conserva freq del índice: es lo único que se relaja.
    pd.testing.assert_frame_equal(actual, esperado, check_freq=False)
