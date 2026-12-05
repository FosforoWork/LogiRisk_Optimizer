import hashlib
import io
import json
from pathlib import Path

import pandas as pd
import pytest

from logirisk.etl.episodes import construir_episodios
from logirisk.etl.source import PACKAGE_URL, URL, actualizar, hash_remoto, leer


def fila(inicio, fin, lat=-17, lon=-65, estado="e - conflicto", consulta="2026-12-05"):
    return dict(fecha_reporte=inicio, fecha_fin=fin, fecha_consulta=consulta,
                latitud=lat, longitud=lon, estado=estado, sección="sección",
                evento="evento", alternativa_de_circulación_o_desvios="sin alternativa")


def test_intervalos_y_trazabilidad():
    datos = pd.DataFrame([
        fila("2026-01-01", "2026-01-10"),
        fila("2026-01-02", "2026-01-03"),
        fila("2026-01-11", "2026-01-12", lon=65),  # exactamente 24 h del máximo
        fila("2026-01-13 00:00:01", "2026-01-14"),
        fila("2026-01-01", "2026-01-30", lat=0, lon=0),
        fila("2026-01-01", "2026-01-30", estado="d - cierre"),
    ])
    episodios, vinculos = construir_episodios(datos)
    assert episodios.n_filas.tolist() == [3, 1]
    assert episodios.longitud.tolist() == [-65, -65]
    assert episodios.duracion_d.tolist() == pytest.approx([11, 1 - 1 / 86400])
    assert len(vinculos) == 4
    assert 65 in vinculos.longitud.values
    for a, b in zip((episodios, vinculos), construir_episodios(datos.sample(frac=1, random_state=7))):
        pd.testing.assert_frame_equal(a, b)
    assert len(construir_episodios(datos, estado="d -%")[0]) == 1


def test_abierto_usa_ultima_consulta_global():
    datos = pd.DataFrame([
        fila("2026-01-01", None, consulta="2026-01-02"),
        fila("2026-01-04", "2026-01-05", lat=-18, estado="d - cierre", consulta="2026-01-06"),
    ])
    episodios, _ = construir_episodios(datos)
    assert episodios.iloc[0].abierto
    assert episodios.iloc[0].fin == pd.Timestamp("2026-01-06")
    assert episodios.iloc[0].duracion_d == 5


def test_ventana_por_inicio_sin_recortar():
    datos = pd.DataFrame([
        fila("2020-12-31", "2021-01-02"),
        fila("2021-01-01", "2021-01-03"),  # mismo episodio iniciado antes del límite
        fila("2021-01-01", "2021-01-02", lat=-18),
        fila("2022-01-01", "2022-01-02", lat=-19),
    ])
    assert len(construir_episodios(datos, desde=None)[0]) == 3
    episodios, vinculos = construir_episodios(datos, hasta="2022-01-01")
    assert episodios.inicio.tolist() == [pd.Timestamp("2021-01-01")]
    assert len(vinculos) == 1
    assert construir_episodios(datos, desde="2030-01-01")[0].empty
    assert construir_episodios(datos, estado="z%")[1].empty


def descarga(payload, *, contenido=None, size=None, digest=None):
    llamadas = []
    def opener(url, timeout):
        llamadas.append(url)
        if url == PACKAGE_URL:
            return io.BytesIO(json.dumps({"resources": [{"name": "data", "hash":
                "sha256:" + (digest or hashlib.sha256(payload).hexdigest()),
                "bytes": len(payload) if size is None else size}]}).encode())
        assert url == URL
        return io.BytesIO(payload if contenido is None else contenido)
    return opener, llamadas


def test_descarga_correcta_y_hash_sin_csv(tmp_path):
    payload = pd.DataFrame([fila("2026-01-01", None)]).to_csv(index=False).encode()
    opener, llamadas = descarga(payload)
    assert hash_remoto(opener=opener) == "sha256:" + hashlib.sha256(payload).hexdigest()
    assert llamadas == [PACKAGE_URL]
    path = tmp_path / "data.csv"
    path.write_bytes(b"anterior")
    actualizar(path, opener=opener)
    assert path.read_bytes() == payload
    datos = leer(path)
    assert datos.fecha_reporte.iloc[0] == pd.Timestamp("2026-01-01")
    assert pd.isna(datos.fecha_fin.iloc[0])
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("fallo", ["hash", "bytes", "esquema", "red"])
def test_descarga_fallida_conserva_snapshot(tmp_path, fallo):
    payload = pd.DataFrame([fila("2026-01-01", None)]).to_csv(index=False).encode()
    if fallo == "esquema":
        payload = b"otra\ncolumna\n"
    opener, _ = descarga(payload, digest="0" * 64 if fallo == "hash" else None,
                          size=len(payload) + 1 if fallo == "bytes" else None)
    if fallo == "red":
        original = opener
        def opener(url, timeout):
            if url == URL:
                raise OSError("sin red")
            return original(url, timeout)
    path = tmp_path / "data.csv"
    path.write_bytes(b"snapshot previo")
    with pytest.raises((ValueError, OSError)):
        actualizar(path, opener=opener)
    assert path.read_bytes() == b"snapshot previo"
    assert list(tmp_path.iterdir()) == [path]


@pytest.fixture(scope="module")
def oro():
    path = Path(__file__).resolve().parents[1] / "data/golden/data.csv"
    esperado = "30a82498ee722932aaf2efdfeea410348fe8f6b2d0df9e3e35e9a1c78ec4c0d3"
    if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != esperado:
        pytest.skip(f"Oro ausente o SHA-256 distinto: copiar a data/golden/data.csv el snapshot con SHA-256 {esperado}")
    return construir_episodios(leer(path), desde=None)[0]


def test_oro_conteos(oro):
    assert len(oro) == 2617
    assert (oro.inicio.dt.year == 2026).sum() == 530


def test_oro_duracion(oro):
    assert round(oro.duracion_d.median(), 1) == 1.0
    assert round(oro.duracion_d.quantile(0.9), 1) == 6.6


def test_oro_simultaneos(oro):
    # Definición del README de la fuente: episodios activos a las 12:00 de cada día.
    dias = pd.date_range(oro.inicio.min().normalize(), oro.fin.max().normalize())
    activos = pd.Series([((oro.inicio <= dia + pd.Timedelta(hours=12)) &
                          (oro.fin >= dia + pd.Timedelta(hours=12))).sum() for dia in dias], index=dias)
    assert activos.max() == 97
    assert activos.loc["2024-08-01"] == 97


@pytest.mark.parametrize('contenido', [b'{', b'[]', b'{}', b'{"resources": {}}',
    b'{"resources": [null]}', b'{"resources": [{"name":"data", "hash":42}]}',
    b'{"resources": [{"name":"data", "hash":"invalido"}]}', b' ' * (1024*1024+1)])
def test_datapackage_malformado(contenido, tmp_path):
    def opener(url, timeout):
        assert url == PACKAGE_URL
        return io.BytesIO(contenido)
    with pytest.raises(ValueError, match='datapackage|recurso'):
        actualizar(tmp_path / 'data.csv', opener=opener)
    with pytest.raises(ValueError):
        hash_remoto(opener=opener)


def test_descarga_excesiva_se_detiene(tmp_path):
    path = tmp_path / 'data.csv'
    path.write_bytes(b'previo')
    class Respuesta(io.BytesIO):
        leidos = 0
        def read(self, n=-1):
            assert 0 < n <= 4
            chunk = super().read(n)
            self.leidos += len(chunk)
            return chunk
    respuesta = Respuesta(b'x' * 10000)
    metadata, _ = descarga(b'abc')
    def opener(url, timeout):
        return metadata(url, timeout) if url == PACKAGE_URL else respuesta
    with pytest.raises(ValueError, match='excede'):
        actualizar(path, opener=opener)
    assert respuesta.leidos == 4
    assert path.read_bytes() == b'previo'
    assert list(tmp_path.iterdir()) == [path]


def test_descarga_inicial_directorio_y_permisos(tmp_path):
    payload = pd.DataFrame([fila('2026-01-01', None)]).to_csv(index=False).encode()
    opener, _ = descarga(payload)
    path = tmp_path / 'nuevo' / 'data.csv'
    actualizar(path, opener=opener)
    assert path.read_bytes() == payload
    assert path.stat().st_mode & 0o777 == 0o644


def test_empate_y_abierto_intermedio():
    datos = pd.DataFrame([
        fila('2026-01-01', '2026-01-02', consulta='2026-01-02'),
        fila('2026-01-01', '2026-01-04', consulta='2026-01-04'),
        fila('2026-01-03', None, consulta='2026-01-04'),
        fila('2026-01-10', '2026-01-11', consulta='2026-01-12'),
    ])
    ep, vinculos = construir_episodios(datos)
    assert len(ep) == 1 and ep.iloc[0].abierto
    assert ep.iloc[0].fin == pd.Timestamp('2026-01-12')
    assert ep.iloc[0].n_filas == 4
    for seed in range(3):
        for a, b in zip((ep, vinculos), construir_episodios(datos.sample(frac=1, random_state=seed))):
            pd.testing.assert_frame_equal(a, b)
