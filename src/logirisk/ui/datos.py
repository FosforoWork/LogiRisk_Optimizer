"""Snapshot local y selección de amenazas, sin acceso implícito a red."""
from datetime import datetime
import hashlib
import os
from pathlib import Path

import pandas as pd
from logirisk.etl.source import leer
from logirisk.etl.episodes import construir_episodios


def directorios():
    return (Path(os.environ.get('LOGIRISK_DATA_DIR', 'data/snapshots')),
            Path(os.environ.get('LOGIRISK_ROUTES_DIR', 'config/rutas')))


def snapshot_referencia(path):
    return 'golden' in Path(path).absolute().parts or 'golden' in Path(path).resolve().parts


def estado_snapshot(path):
    path = Path(path)
    return dict(ruta=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                bytes=path.stat().st_size,
                modificacion=datetime.fromtimestamp(path.stat().st_mtime))


def comparar_hash(local, remoto=None):
    if remoto is None:
        return 'sin red'
    return 'al día' if local.removeprefix('sha256:').lower() == remoto.removeprefix('sha256:').lower() else 'hay cambios'


def cargar_snapshot(path):
    return leer(Path(path))


def episodios_ventana(df, desde=None, hasta=None, incluir_d=False):
    """Fusiona historia completa y selecciona intersecciones, conservando IDs.

    e y d se fusionan por separado: segunda amenaza, nunca una mezcla de estados.
    IDs d se desplazan sobre el máximo e de toda la historia para evitar colisiones.
    """
    e, v = construir_episodios(df, desde=None)
    e['clase'] = 'e'
    if incluir_d:
        d, w = construir_episodios(df, estado='d -%', desde=None)
        offset = int(e.id_episodio.max()) if len(e) else 0
        d['id_episodio'] += offset
        w['id_episodio'] += offset
        d['clase'] = 'd'
        e, v = pd.concat([e, d], ignore_index=True), pd.concat([v, w], ignore_index=True)
    if desde is not None:
        e = e[e.fin > pd.Timestamp(desde)]
    if hasta is not None:
        e = e[e.inicio < pd.Timestamp(hasta)]
    return e.reset_index(drop=True), v[v.id_episodio.isin(e.id_episodio)].reset_index(drop=True)


def filas_origen(df, vinculos):
    """Recupera texto y todas las columnas originales mediante la clave natural."""
    fuente = df.copy()
    fuente['fecha_reporte'] = pd.to_datetime(fuente.fecha_reporte, format='mixed')
    return vinculos.merge(fuente, on=['fecha_reporte', 'latitud', 'longitud'], how='left')
