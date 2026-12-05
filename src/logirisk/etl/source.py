"""Ingesta con integridad verificada y reemplazo atómico del snapshot."""
from pathlib import Path
from urllib.request import urlopen
import hashlib
import json
import os
import re
import tempfile

import pandas as pd

URL = "https://raw.githubusercontent.com/mauforonda/transitabilidad-bolivia/master/data.csv"
PACKAGE_URL = "https://raw.githubusercontent.com/mauforonda/transitabilidad-bolivia/master/datapackage.json"
REQUIRED = {
    "fecha_consulta", "fecha_reporte", "fecha_fin", "latitud", "longitud", "estado",
    "sección", "evento", "alternativa_de_circulación_o_desvios",
}


def leer(path: Path) -> pd.DataFrame:
    """Lee fechas locales de Bolivia, sin convertirlas a UTC."""
    df = pd.read_csv(path, low_memory=False)
    missing = REQUIRED - set(df.columns)
    if missing:
        raise ValueError(f"Faltan columnas en la fuente: {', '.join(sorted(missing))}")
    for column in ("fecha_consulta", "fecha_reporte", "fecha_fin"):
        df[column] = pd.to_datetime(df[column], format="mixed", errors="raise")
    return df


def _recurso(opener):
    limite = 1024 * 1024
    with opener(PACKAGE_URL, timeout=60) as response:
        contenido = response.read(limite + 1)
    if len(contenido) > limite:
        raise ValueError("El datapackage excede el límite de 1 MiB")
    try:
        package = json.loads(contenido)
    except (ValueError, UnicodeError) as exc:
        raise ValueError("El datapackage no contiene JSON válido") from exc
    if not isinstance(package, dict) or not isinstance(package.get("resources"), list):
        raise ValueError("El datapackage debe contener una lista resources")
    for resource in package["resources"]:
        if not isinstance(resource, dict):
            raise ValueError("Cada recurso del datapackage debe ser un objeto")
        if resource.get("name") == "data":
            digest = resource.get("hash")
            if not isinstance(digest, str) or not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", digest):
                raise ValueError("El recurso data no declara un hash SHA-256 válido")
            if type(resource.get("bytes")) is not int or resource["bytes"] < 0:
                raise ValueError("El recurso data no declara un tamaño en bytes válido")
            return resource
    raise ValueError("El datapackage no contiene el recurso data")


def hash_remoto(*, opener=urlopen) -> str:
    """Consulta solo el datapackage; devuelve sha256:<hex> para comparar cambios."""
    return _recurso(opener)["hash"].lower()


def actualizar(path: Path, *, opener=urlopen) -> None:
    """Valida bytes, SHA-256 y esquema antes de reemplazar el snapshot.

    `opener` sigue el contrato de urllib.request.urlopen, permitiendo pruebas
    sin red. Cualquier fallo conserva el snapshot anterior para el fallback.
    """
    resource = _recurso(opener)
    expected_size = resource.get("bytes")
    if type(expected_size) is not int or expected_size < 0:
        raise ValueError("El recurso data no declara un tamaño en bytes válido")
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    digest = hashlib.sha256()
    size = 0
    try:
        with opener(URL, timeout=60) as response, tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
            temp = Path(out.name)
            while chunk := response.read(min(1024 * 1024, expected_size - size + 1)):
                if size + len(chunk) > expected_size:
                    raise ValueError("La descarga excede el tamaño declarado; snapshot anterior conservado")
                out.write(chunk)
                digest.update(chunk)
                size += len(chunk)
            out.flush()
            os.fsync(out.fileno())
        if size != expected_size or f"sha256:{digest.hexdigest()}" != resource["hash"].lower():
            raise ValueError("Integridad de la descarga inválida: tamaño o SHA-256 no coincide con datapackage; snapshot anterior conservado")
        leer(temp)
        os.chmod(temp, 0o644)
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
