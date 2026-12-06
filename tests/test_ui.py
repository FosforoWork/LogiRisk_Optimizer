"""Contrato offline de interfaz y adaptadores de presentación."""
import hashlib
import json
from pathlib import Path
import shutil

import pandas as pd
import pytest

from logirisk.ui.datos import (estado_snapshot, comparar_hash, episodios_ventana,
                               cargar_snapshot, filas_origen)
from logirisk.ui.corredor import cargar_corredor
from logirisk.ui.desvio import fraccion_desvio
from logirisk.ui.resultados import alertas, cadena_causal, metricas_tabla
from logirisk.geo.assign import asignar_episodios
from logirisk.risk.metrics import calcular_metricas

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / 'data/golden/data.csv'
SHA = '30a82498ee722932aaf2efdfeea410348fe8f6b2d0df9e3e35e9a1c78ec4c0d3'


def fuente():
    return pd.DataFrame([
        dict(fecha_consulta=('2020-12-30' if inicio.startswith('2020') else '2024-03-01'), fecha_reporte=inicio, fecha_fin=fin,
             latitud=-17., longitud=-65., estado=estado, sección='Sección ABC',
             evento='bloqueo', alternativa_de_circulación_o_desvios=desvio)
        for inicio, fin, estado, desvio in [
            ('2020-12-30', '2021-01-04', 'e - conflicto', 'sin alternativa'),
            ('2024-01-01', '2024-01-10', 'e - conflicto', 'existen desvios alternos'),
            ('2024-02-01', '2024-02-10', 'd - cierre', 'sin alternativa')]])


def guardar_corredor(rutas, nombre='Ruta sintética de prueba', buffer=None):
    tramo = dict(id='t', nombre=nombre, geometria=dict(type='LineString', coordinates=[[-65.1,-17],[-64.9,-17]]))
    if buffer is not None:
        tramo['buffer_m'] = buffer
    (rutas/'scz_cbba.json').write_text(json.dumps(dict(tramos=[tramo], rutas=[dict(
        id='scz-cbba', nombre=nombre, tramos=['t'], verificada=False, fuente_geometria='Fixture sintético')])) )


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    data, rutas = tmp_path/'datos', tmp_path/'rutas'
    data.mkdir(); rutas.mkdir()
    guardar_corredor(rutas)
    monkeypatch.setenv('LOGIRISK_DATA_DIR', str(data))
    monkeypatch.setenv('LOGIRISK_ROUTES_DIR', str(rutas))
    return data, rutas






def test_datos_y_corredor_puros(entorno):
    data, rutas = entorno
    path = data/'data.csv'
    fuente().to_csv(path, index=False)
    estado = estado_snapshot(path)
    assert estado['bytes'] == path.stat().st_size
    assert estado['sha256'] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert 'desde' not in estado  # Estado de bytes independiente del parseo CSV.
    assert comparar_hash(estado['sha256'], 'sha256:'+estado['sha256']) == 'al día'
    assert comparar_hash(estado['sha256'], '0'*64) == 'hay cambios'
    assert comparar_hash(estado['sha256']) == 'sin red'
    df = cargar_snapshot(path)
    e, v = episodios_ventana(df, desde='2021-01-01', hasta='2024-03-01', incluir_d=True)
    assert len(e) == 3 and e.id_episodio.is_unique
    assert set(e.clase) == {'e', 'd'}
    assert len(filas_origen(df, v)) == 3
    cat = cargar_corredor(rutas)
    a = asignar_episodios(e, cat)
    t, r, _ = calcular_metricas(e, a, cat, desde='2021-01-01', hasta='2024-03-01')
    assert metricas_tabla(t)['n'].iloc[0] == 3
    assert len(alertas(r, 0)) == 1 and alertas(r, 1).empty


def test_desvio_sintetico():
    df = fuente()
    e, _ = episodios_ventana(df)
    assert fraccion_desvio(df, e) == .5
    assert fraccion_desvio(df, e.iloc[:0]) == 0


def test_cadena_causal_multiple():
    q = pd.DataFrame(dict(id_quiebre=['q', 'q'], id_evento=[1, 2],
                         tramo=['a','b'], unidades_faltantes=[2,2], costo=[20,20], atribucion_multiple=[True,True]))
    e = pd.DataFrame(dict(id_episodio=[1,2], inicio=['2024-01-01']*2, fin=['2024-01-03']*2))
    v = pd.DataFrame(dict(id_episodio=[1,1,2], sección=['A','A','B']))
    c = cadena_causal(q, 'q', e, v)
    assert len(c['filas']) == 3 and len(c['eventos']) == 2
    assert 'deduplicar' in c['limites']


































