"""Contrato offline de interfaz y adaptadores de presentación."""
import hashlib
import json
from pathlib import Path
import shutil

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from logirisk.ui.datos import (estado_snapshot, comparar_hash, episodios_ventana,
                               cargar_snapshot, filas_origen)
from logirisk.ui.corredor import cargar_corredor
from logirisk.ui.desvio import fraccion_desvio
from logirisk.ui.mapa import construir_mapa, color_riesgo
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


def texto(app):
    return '\n'.join(str(n.value) for tipo in ['warning', 'info', 'caption', 'markdown', 'subheader', 'text'] for n in app.get(tipo))


def arrancar():
    app = AppTest.from_file(ROOT / 'app.py', default_timeout=60).run()
    assert not app.exception, [x.message for x in app.exception]
    assert not app.error, [x.value for x in app.error]
    return app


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
    deck = construir_mapa(e, cat, t)
    assert deck.map_style is None
    assert 'NO verificada' in deck.to_json()
    assert color_riesgo(0)[1] > color_riesgo(1)[1]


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


def test_app_sin_snapshot(entorno):
    app = arrancar()
    assert 'Sin snapshot' in texto(app) and 'SUPUESTO' in texto(app)


def test_app_corredor_formulario(entorno, monkeypatch):
    from logirisk import simulation
    llamadas = []
    original = simulation.simular
    def contar(*args, **kwargs):
        llamadas.append(kwargs)
        return original(*args, **kwargs)
    monkeypatch.setattr(simulation, 'simular', contar)
    data, _ = entorno
    fuente().to_csv(data/'data.csv', index=False)
    app = arrancar()
    assert len(app.tabs) == 6
    assert 'fecha_fin es cota superior' in texto(app.tabs[0])
    assert 'Estimación condicional' in texto(app.tabs[1])
    assert 'trayectoria única determinista, no una esperanza' in texto(app.tabs[2])
    assert 'semilla fija 0' in texto(app.tabs[2])
    assert 'probabilidad_quiebre' not in app.tabs[2].dataframe[0].value
    antes = app.tabs[1].dataframe[0].value.copy()
    n = len(llamadas)
    stock = next(x for x in app.sidebar.number_input if 'stock_inicial_t' in x.label)
    stock.set_value(10000.0).run()
    assert len(llamadas) == n
    pd.testing.assert_frame_equal(antes, app.tabs[1].dataframe[0].value)
    next(x for x in app.sidebar.number_input if 'stock_inicial_t' in x.label).set_value(10000.0)
    app.sidebar.button[-1].click().run()
    assert not app.exception and not app.error
    assert len(llamadas) == n + 3
    assert all(x['max_replicas_traza'] == 0 for x in llamadas)
    assert not antes.equals(app.tabs[1].dataframe[0].value)


def test_app_catalogo(entorno):
    data, rutas = entorno
    fuente().to_csv(data/'data.csv', index=False)
    app = arrancar()
    assert not app.sidebar.selectbox
    assert 'Ruta sintética de prueba' in texto(app) and 'NO verificada' in texto(app)


def test_app_sin_exposicion(entorno):
    data, _ = entorno
    df = fuente().iloc[:1].copy()
    df = pd.concat([df, df], ignore_index=True)
    df.loc[1, 'fecha_consulta'] = '2024-03-01'
    df['fecha_fin'] = df.fecha_reporte
    df.to_csv(data/'data.csv', index=False)
    app = arrancar()
    assert 'Serie sin días bloqueados' in texto(app)


@pytest.mark.skipif(not GOLD.exists(), reason='No hay snapshot de oro local pinneado')
def test_oro_desvio_y_arranque(entorno):
    if hashlib.sha256(GOLD.read_bytes()).hexdigest() != SHA:
        pytest.skip('Snapshot local con hash distinto del oro')
    data, rutas = entorno
    shutil.copyfile(ROOT/'config/rutas/scz_cbba.json', rutas/'scz_cbba.json')
    shutil.copyfile(GOLD, data/'data.csv')
    df = cargar_snapshot(GOLD)
    e, _ = episodios_ventana(df, desde=None)
    assert len(e) == 2617 and fraccion_desvio(df, e) == pytest.approx(308/2617)
    app = arrancar()
    assert 'SUPUESTO' in texto(app) and 'NO verificada' in texto(app)
    assert 'SIMULADO' in texto(app.tabs[5]) and 'NO verificada' in texto(app.tabs[5])
    assert 'Tracking no disponible' not in texto(app.tabs[5])


def test_actualizar_hash_igual_y_sin_red(entorno, monkeypatch):
    from logirisk.etl import source
    data, _ = entorno
    path = data/'data.csv'
    fuente().to_csv(path, index=False)
    contenido = path.read_bytes()
    monkeypatch.setattr(source, 'hash_remoto', lambda: 'sha256:'+hashlib.sha256(contenido).hexdigest())
    def prohibida(*args, **kwargs):
        pytest.fail('No debe descargar un CSV si el hash coincide')
    monkeypatch.setattr(source, 'actualizar', prohibida)
    app = arrancar()
    app.sidebar.button[0].click().run()
    assert not app.exception
    assert any('al día' in x.value for x in app.success)
    def sin_red():
        raise OSError('Red no disponible (prueba)')
    monkeypatch.setattr(source, 'hash_remoto', sin_red)
    app.sidebar.button[0].click().run()
    assert not app.exception and 'snapshot anterior conservado' in texto(app)
    assert path.read_bytes() == contenido


def test_actualizar_hash_distinto(entorno, monkeypatch):
    from logirisk.etl import source
    data, _ = entorno
    path = data/'data.csv'
    fuente().to_csv(path, index=False)
    monkeypatch.setattr(source, 'hash_remoto', lambda: 'sha256:'+'0'*64)
    llamadas = []
    monkeypatch.setattr(source, 'actualizar', lambda p: llamadas.append(p))
    app = arrancar()
    app.sidebar.button[0].click().run()
    assert not app.exception and llamadas == [path]


def test_ventanas(entorno):
    data, _ = entorno
    fuente().to_csv(data/'data.csv', index=False)
    app = arrancar()
    app.sidebar.date_input[0].set_value(pd.Timestamp('2010-01-01').date())
    app.sidebar.button[-1].click().run()
    assert 'Ventana recortada' in texto(app)
    assert '2020-12-30' in texto(app.tabs[0])
    app.sidebar.date_input[0].set_value(pd.Timestamp('2025-01-01').date())
    app.sidebar.button[-1].click().run()
    assert 'Ventana inválida' in texto(app) and not app.exception
    app.sidebar.date_input[0].set_value(pd.Timestamp('2023-01-01').date())
    app.sidebar.date_input[1].set_value(pd.Timestamp('2022-01-01').date())
    app.sidebar.button[-1].click().run()
    assert 'Ventana inválida' in texto(app)


def test_mapa_corredor_y_conteos(entorno):
    df = fuente()
    e, _ = episodios_ventana(df, incluir_d=True)
    cat = cargar_corredor(entorno[1])
    a = asignar_episodios(e, cat)
    t, _, _ = calcular_metricas(e, a, cat, desde='2020-01-01', hasta='2024-03-01')
    deck = construir_mapa(e, cat, t)
    assert len(deck.layers[0].data) == 1
    assert 'n=3' in deck.layers[0].data[0]['texto']
    assert '-60.0' not in deck.to_json()
    assert deck.layers[-1].data[0]['color'] == color_riesgo(t.indice.iloc[0])
    assert 'n_insuficiente=True' in deck.to_json()
    assert 'verificada=False' in deck.to_json() and 'fuente_geometria=' in deck.to_json()
    assert deck.layers[-1].data[0]['dash'] == [4, 3]


def test_corrupto_reparable(entorno, monkeypatch):
    import io
    from logirisk.etl import source
    data, _ = entorno
    path = data/'data.csv'
    path.write_bytes(b'roto')
    viejo = estado_snapshot(path)['sha256']
    contenido = fuente().to_csv(index=False).encode()
    sha = hashlib.sha256(contenido).hexdigest()
    def opener(url, **kwargs):
        if url == source.PACKAGE_URL:
            return io.BytesIO(json.dumps({'resources': [{'name': 'data', 'hash': 'sha256:'+sha, 'bytes': len(contenido)}]}).encode())
        return io.BytesIO(contenido)
    actualizar = source.actualizar
    monkeypatch.setattr(source, 'hash_remoto', lambda: source._recurso(opener)['hash'])
    monkeypatch.setattr(source, 'actualizar', lambda p: actualizar(p, opener=opener))
    app = AppTest.from_file(ROOT / 'app.py').run()
    assert 'snapshot local' in app.error[0].value
    assert str(data) not in app.error[0].value
    app.sidebar.button[0].click().run(timeout=60)
    assert not app.error and not app.exception
    assert 'Snapshot actualizado' in app.success[0].value
    assert estado_snapshot(path)['sha256'] == sha != viejo
    assert len(app.tabs) == 6


def test_cache_sha(entorno, monkeypatch):
    from logirisk import simulation
    llamadas = []
    original = simulation.simular
    def contar(*a, **kw):
        llamadas.append(1)
        return original(*a, **kw)
    monkeypatch.setattr(simulation, 'simular', contar)
    data, _ = entorno
    path = data/'data.csv'
    fuente().to_csv(path, index=False)
    app = arrancar()
    n = len(llamadas)
    app.run()
    assert len(llamadas) == n
    with path.open('a') as f:
        f.write('\n')  # Misma serie, bytes/SHA distintos: debe invalidar.
    app.run()
    assert len(llamadas) == n + 3


def test_cabecera_y_catalogo_ausente(entorno):
    data, rutas = entorno
    fuente().iloc[:0].to_csv(data/'data.csv', index=False)
    app = arrancar()
    assert 'Snapshot sin filas' in texto(app)
    (rutas/'scz_cbba.json').unlink()
    rutas.rmdir()
    fuente().to_csv(data/'data.csv', index=False)
    app = AppTest.from_file(ROOT/'app.py').run()
    assert not app.exception
    assert 'generar_catalogo_valhalla.py' in app.error[0].value


def test_markdown_hostil(entorno):
    data, rutas = entorno
    hostil = '![x](http://evil) $precio:valor'
    df = fuente()
    df['sección'] = hostil
    df.to_csv(data/'data.csv', index=False)
    guardar_corredor(rutas, hostil)
    app = arrancar()
    assert hostil in '\n'.join(x.value for x in app.text)
    assert not any(hostil in x.value for x in app.markdown)
    assert not app.sidebar.selectbox


@pytest.mark.parametrize('fallo_inesperado', [False, True])
def test_tracking_falla_aislado_y_segundos(entorno, monkeypatch, fallo_inesperado):
    from logirisk.tracking import desvio
    data, _ = entorno
    df = fuente(); df.loc[df.index[-1], 'fecha_consulta'] = '2024-03-01 00:00:17'
    df.to_csv(data/'data.csv',index=False)
    app = arrancar()
    assert app.tabs[5].time_input[0].value.second == 17
    assert 'Corte retrospectivo' not in texto(app.tabs[5])
    # Un fallo inesperado del parser de alternativas no debe detener las otras pestañas.
    if fallo_inesperado:
        monkeypatch.setattr(desvio, 'cargar_alternativas', lambda *a: (_ for _ in ()).throw(RuntimeError('/ruta/privada')))
    # La alternativa del corredor se carga sin afectar las otras pestañas.
    _, rutas = entorno
    (rutas/'scz_cbba.json').write_text(json.dumps(dict(
        tramos=[dict(id='t',nombre='t',geometria=dict(type='LineString',coordinates=[[-65.1,-17],[-64.9,-17]]))],
        rutas=[dict(id='scz-cbba',nombre='r',tramos=['t'],verificada=False,fuente_geometria='sintética',
                    alternativa=dict(verificada=False,geometria=[]))])))
    app = arrancar()
    assert ('Tracking no disponible' in texto(app.tabs[5])) == fallo_inesperado
    assert '/ruta/privada' not in texto(app)
    if not fallo_inesperado:
        assert 'alternativa inválida' in str([x.value for x in app.tabs[5].dataframe]) or 'alternativa inválida' in texto(app.tabs[5])
    assert len(app.tabs[1].dataframe) > 0
    assert 'Medición histórica: ventana' in texto(app.tabs[2])
    assert 'Trazas del replay' in texto(app.tabs[3])


def test_tracking_economia_formulario_sin_montecarlo(entorno, monkeypatch):
    from logirisk import simulation
    data, _ = entorno
    fuente().to_csv(data/'data.csv', index=False)
    llamadas = []
    original = simulation.simular
    def contar(*args, **kwargs):
        llamadas.append(1)
        return original(*args, **kwargs)
    monkeypatch.setattr(simulation, 'simular', contar)
    app = arrancar()
    n = len(llamadas)
    next(x for x in app.sidebar.number_input if 'R de respaldo' in x.label).set_value(8.)
    next(x for x in app.sidebar.number_input if 'stock disponible' in x.label).set_value(0.)
    app.sidebar.button[-1].click().run()
    assert not app.exception and not app.error
    assert len(app.tabs) == 6 and len(llamadas) == n
    assert 'estimación condicional' in texto(app.tabs[5])


def test_oro_solo_lectura_y_demo(entorno, monkeypatch):
    from logirisk.ui.datos import snapshot_referencia
    data, _ = entorno
    oro = data/'golden'
    oro.mkdir()
    fuente().to_csv(oro/'data.csv', index=False)
    contenido = (oro/'data.csv').read_bytes()
    monkeypatch.setenv('LOGIRISK_DATA_DIR', str(oro))
    app = arrancar()
    assert app.sidebar.button[0].disabled
    assert 'snapshot de referencia (solo lectura)' in texto(app)
    assert (oro/'data.csv').read_bytes() == contenido
    enlace = data/'enlace'
    enlace.symlink_to(oro, target_is_directory=True)
    assert snapshot_referencia(enlace/'data.csv')
    demo = (ROOT/'docs/demo.md').read_text()
    assert 'cp data/golden/data.csv data/snapshots/data.csv' in demo
    assert 'export LOGIRISK_DATA_DIR="$PWD/data/golden"' not in demo


def test_tracking_rotula_divergencia_buffer(entorno):
    data, rutas = entorno
    fuente().to_csv(data/'data.csv', index=False)
    guardar_corredor(rutas, buffer=100)
    app = arrancar()
    assert 'Tracking usa buffer general=1000.0' in texto(app.tabs[5])
    assert 't: 100 m' in texto(app.tabs[5])
    assert 'p_persistencia=1.0' in texto(app.tabs[5])
    assert 'Tracking no disponible' not in texto(app.tabs[5])
