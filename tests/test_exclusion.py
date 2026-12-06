"""Alternativas por episodio: contratos métricos, aislamiento e integración offline."""
import copy
import json
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from logirisk.geo.routes import cargar_catalogo
from logirisk.simulation import Params
from logirisk.tracking.alerta import evaluar_alerta
from logirisk.tracking.desvio import cargar_alternativas, elegir_alternativa
from logirisk.ui.tracking import recomendacion_tracking

ROOT = Path(__file__).resolve().parents[1]
LINEA = [[-65.1, -17], [-65.05, -17], [-65, -17], [-64.9, -17]]


def alternativa(*, n=1, lon=-65., extra=1.7):
    return dict(tramo='t', excluye=dict(lat=-17., lon=lon, n_episodios=n),
        verificada=False, extra_km_vs_principal=extra, tiempo_h=1.1,
        longitud_km=23., fuera_de_ruta_km=3., geometria=dict(type='LineString',
        coordinates=[LINEA[0], LINEA[1], [-65.025, -16.99], [-64.975, -16.99], LINEA[-1]]))


def test_seleccion_proximidad_empate_tolerancia():
    ep = dict(longitud=-65., latitud=-17.)
    cerca, lejos, frecuente = alternativa(), alternativa(lon=-65.01, n=100), alternativa(n=3)
    general = dict(nombre='general')
    assert elegir_alternativa(ep, [lejos, cerca], general) == (cerca, 'exclusion', 0.)
    assert elegir_alternativa(ep, [cerca, frecuente], general) == (frecuente, 'exclusion', 0.)
    assert elegir_alternativa(ep, [lejos], general, tolerancia_m=100) == (general, 'general', None)
    assert elegir_alternativa(ep, [], None) == (None, None, None)
    # 0.01 grados de longitud a esta latitud: aproximadamente 1065 metros.
    assert 1000 < elegir_alternativa(ep, [lejos], general)[2] < 1100


@pytest.mark.parametrize('campo,valor', [('verificada', 'false'), ('geometria', []),
    ('tramo', 10), ('excluye', dict(lat='-17', lon=-65)),
    ('excluye', dict(lat=float('nan'), lon=-65)), ('excluye', dict(lat=True, lon=-65))])
def test_entrada_invalida_aislada(tmp_path, campo, valor):
    buena = alternativa()
    mala = dict(buena, **{campo: valor})
    general = dict(buena)
    (tmp_path/'r.json').write_text(json.dumps(dict(rutas=[dict(id='r', alternativa=general,
        alternativas_por_exclusion=[mala, buena])])) )
    resultado = cargar_alternativas(tmp_path)['r']
    assert resultado['alternativa_general'] == general
    assert resultado['alternativas_por_exclusion'] == [buena]
    assert len(resultado['errores_exclusion']) == 1
    assert str(tmp_path) not in resultado['errores_exclusion'][0]
    assert elegir_alternativa(dict(longitud=-65, latitud=-17), resultado['alternativas_por_exclusion'], general)[0] == buena


def test_catalogo_viejo_y_solo_exclusiones(tmp_path):
    general = alternativa()
    (tmp_path/'r.json').write_text(json.dumps(dict(rutas=[dict(id='vieja', alternativa=general),
        dict(id='vacia'), dict(id='nueva', alternativas_por_exclusion=[general])])) )
    resultado = cargar_alternativas(tmp_path)
    assert resultado['vieja'] == general
    assert 'vacia' not in resultado
    assert resultado['nueva']['alternativa_general'] is None
    assert resultado['nueva']['alternativas_por_exclusion'] == [general]


def test_alerta_local_y_general_ya_pasada(tmp_path):
    local = alternativa()
    general = dict(local, geometria=dict(type='LineString',
        coordinates=[LINEA[0], [-65.08, -16.95], [-64.9, -16.95]]))
    (tmp_path/'r.json').write_text(json.dumps(dict(rutas=[dict(id='r', alternativa=general,
        tiempo_base_h=1., alternativas_por_exclusion=[local])])) )
    catalogo = cargar_alternativas(tmp_path)['r']
    original = copy.deepcopy(catalogo)
    t = pd.Timestamp('2024-01-05')
    ep = pd.DataFrame([dict(id_episodio=1, longitud=-65., latitud=-17.,
        inicio=t-pd.Timedelta(days=1), abierto=True, fin=pd.NaT)])
    pos = dict(id_camion='SIM', t=t, lon=-65.075, lat=-17., velocidad_kmh=60.)
    alerta = evaluar_alerta(pos, LINEA, ep, 100).iloc[0]
    def decidir(alt):
        return recomendacion_tracking(alerta, alt,
            Params(p_alternativa_disponible=1., p_bloqueo_alternativa=0.,
                costo_extra_alternativa_usd_por_dia=10.),
            pos, LINEA, ep.iloc[0], 100, 0., 1.)
    c = decidir(catalogo)
    assert c['recomendacion'].startswith('DESVIAR')
    assert c['origen_alternativa'] == 'exclusion'
    assert c['datos_alternativa'] == dict(extra_km_vs_principal=1.7, tiempo_h=1.1, tiempo_extra_h=pytest.approx(.1))
    assert c['terminos']['beneficio_neto_usd'] == 90.
    assert 'desvío local' in c['detalle_alternativa']
    assert 'disponibilidad real no verificada' in c['detalle_alternativa']
    assert catalogo == original
    c = decidir(dict(catalogo, alternativas_por_exclusion=[]))
    assert not c['recomendacion'].startswith('DESVIAR')
    assert 'diverge antes' in c['motivo'] and 'ya no permite desviar' in c['motivo']
    assert c['origen_alternativa'] == 'general'


@pytest.mark.parametrize('lat,lon,extra', [(-17.393, -66.063, 1.7), (-17.319, -63.316, 25.6)])
def test_seleccion_catalogo_real(lat, lon, extra):
    rutas = ROOT/'config/rutas'
    catalogo = cargar_alternativas(rutas)['scz-cbba']
    alt, origen, distancia = elegir_alternativa(dict(latitud=lat, longitud=lon),
        catalogo['alternativas_por_exclusion'], catalogo['alternativa_general'])
    assert origen == 'exclusion' and distancia == 0.
    assert alt['extra_km_vs_principal'] == extra
    assert len(catalogo['alternativas_por_exclusion']) == 6
    assert not catalogo['errores_exclusion']
    # El cargador geográfico ignora los campos opcionales sin alterar su esquema.
    assert 'alternativas_por_exclusion' not in cargar_catalogo(rutas).rutas.columns


@pytest.mark.skipif(not (ROOT/'data/golden/data.csv').exists(), reason='Oro ausente')
def test_app_golden_catalogo_real(monkeypatch):
    monkeypatch.setenv('LOGIRISK_DATA_DIR', str(ROOT/'data/golden'))
    monkeypatch.setenv('LOGIRISK_ROUTES_DIR', str(ROOT/'config/rutas'))
    app = AppTest.from_file(ROOT/'app.py', default_timeout=120).run()
    assert not app.exception and not app.error
    textos = '\n'.join(x.value for x in app.tabs[5].text)
    assert 'Tracking no disponible' not in textos
    assert 'Apoyo a decisión' in textos
