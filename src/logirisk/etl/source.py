"""Descarga y validación mínima de la fuente histórica."""
from pathlib import Path
from urllib.request import urlopen
import os
import tempfile

import pandas as pd

URL = "https://raw.githubusercontent.com/mauforonda/transitabilidad-bolivia/master/data.csv"
REQUIRED = {"fecha_consulta", "fecha_reporte", "fecha_fin", "latitud", "longitud", "estado"}


def leer(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, low_memory=False)
    missing = REQUIRED - set(df.columns)
    if missing:
        raise ValueError(f"Faltan columnas en la fuente: {', '.join(sorted(missing))}")
    return df


def actualizar(path: Path) -> None:
    """Valida la descarga antes de reemplazar el snapshot existente."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with urlopen(URL, timeout=60) as response, tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
            temp = Path(out.name)
            while chunk := response.read(1024 * 1024):
                out.write(chunk)
        leer(temp)
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
