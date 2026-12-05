"""Contratos sintéticos de tracking offline y cálculos manuales."""
import json
from pathlib import Path
import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import Point
from streamlit.testing.v1 import AppTest

from logirisk.tracking.flota import simular_flota, proyectar
from logirisk.tracking.alerta import episodios_activos, evaluar_alerta
from logirisk.tracking.residual import duracion_residual
from logirisk.tracking.desvio import cargar_alternativas, ultimo_punto_decision
from logirisk.ui.tracking import mapa_tracking, corte_tracking

LINEA = [[-65.1,-17], [-65,-17], [-64.9,-17]]
T = pd.Timestamp('2024-01-05')


def episodios():
    return pd.DataFrame([dict(id_episodio=1, longitud=-65, latitud=-17,
        inicio=pd.Timestamp('2024-01-01'), fin=pd.Timestamp('2024-01-03'),
        abierto=True, duracion_d=2)])


def posicion(lon=-65.1):
    return dict(id_camion='SIM-001', lon=lon, lat=-17, t=T, velocidad_kmh=60)


def test_flota_determinismo_distancia_ruido_y_salidas():
    a = simular_flota(LINEA, 36, 10, 0, 2, 7, T, 30, 100)
    b = simular_flota(LINEA, 36, 10, 0, 2, 7, T, 30, 100)
    pd.testing.assert_frame_equal(a, b)
    assert a.simulado.all() and a.rotulo.str.contains('NO verificada').all()
    linea, crs = proyectar(LINEA)
    for _, g in a.groupby('id_camion'):
        segundos = (g.t-g.t.min()).dt.total_seconds()
        assert g.distancia_m.to_numpy() == pytest.approx(segundos*10)
        puntos = gpd.GeoSeries(gpd.points_from_xy(g.lon,g.lat), crs=4326).to_crs(crs)
        recorrida = puntos.iloc[0].distance(puntos.iloc[-1])
        assert recorrida == pytest.approx(segundos.iloc[-1]*10, abs=.05)
    assert a.groupby('id_camion').t.min().diff().dropna().iloc[0].total_seconds() == 30
    r = simular_flota(LINEA, 36, 10, 20, 2, 7, T, 30, 100)
    pd.testing.assert_frame_equal(r, simular_flota(LINEA,36,10,20,2,7,T,30,100))
    assert not r[['lon','lat']].equals(a[['lon','lat']])
    assert not r.equals(simular_flota(LINEA,36,10,20,2,8,T,30,100))
    # Desviación por eje medida sobre muchas muestras debe aproximar sigma.
    limpio = simular_flota(LINEA, 1, 1, 0, 1, 1, T, 0, 2000)
    ruido = simular_flota(LINEA, 1, 1, 20, 1, 1, T, 0, 2000)
    def xy(df):
        ps = gpd.GeoSeries(gpd.points_from_xy(df.lon,df.lat),crs=4326).to_crs(crs)
        return np.array([[p.x,p.y] for p in ps])
    assert (xy(ruido)-xy(limpio)).std(axis=0) == pytest.approx([20,20], rel=.05)


@pytest.mark.parametrize('opciones', [dict(velocidad_kmh=0),dict(intervalo_s=0),dict(ruido_m=-1),
    dict(n_camiones=0),dict(n_camiones=True),dict(seed=-1),dict(duracion_s=-1),dict(escalon_s=-1)])
def test_validacion_flota(opciones):
    with pytest.raises(ValueError):
        simular_flota(LINEA, **opciones)


@pytest.mark.parametrize('linea', [[[-65,-17]], [[0,0],[-65,-17]], [[-65,-17],[-65,-17]], [[-65,float('nan')],[-65,-17]]])
def test_polilineas_invalidas(linea):
    with pytest.raises(ValueError):
        simular_flota(linea)


def test_activos_limites_abierto_y_cruce_restante():
    e = episodios()
    cerrado = e.copy(); cerrado['abierto'] = False
    assert episodios_activos(e, T).id_episodio.tolist() == [1]
    assert episodios_activos(e, '2023-12-31').empty
    assert len(episodios_activos(cerrado, '2024-01-03')) == 0
    assert episodios_activos(cerrado, T).empty
    origen = pd.DataFrame(dict(id_episodio=[1,1],fecha_consulta=['2024-01-04 20:00','2024-01-04 22:00'], sección=['A','B']))
    a = evaluar_alerta(posicion(),LINEA,e,100,{1:.8},.3,origenes=origen)
    assert len(a) == 1 and a.iloc[0].severidad == 'alta'
    assert a.iloc[0].edad_dato_h == 2 and len(a.iloc[0].filas_origen) == 2
    assert 10 < a.iloc[0].km_al_cruce < 11
    assert a.iloc[0].eta_min == pytest.approx(a.iloc[0].km_al_cruce)  # 60 km/h
    assert evaluar_alerta(posicion(-64.95),LINEA,e,100).empty  # ya pasó
    assert evaluar_alerta(posicion(-65),LINEA,e,100).iloc[0].km_al_cruce == 0
    assert evaluar_alerta(posicion(),LINEA,e,100).iloc[0].severidad == 'sin índice'
    assert evaluar_alerta(posicion(),LINEA,e,100,{1:.3},.3).iloc[0].severidad == 'bajo umbral'
    lejos = e.copy(); lejos['latitud'] = -18
    assert evaluar_alerta(posicion(),LINEA,lejos,100).empty
    assert evaluar_alerta(posicion(),LINEA,e,100,fecha_consulta_max='2024-01-06').iloc[0].edad_dato_h == -24


def test_residual_manual_censura_y_minimo():
    # D=[1,3,5,9], edad=3 → [2,6], media=4, mediana empírica=2, P90=6.
    e = pd.DataFrame(dict(duracion_d=[1,3,5,9,100,200],abierto=[False]*4+[True,False],censurado=[False]*5+[True]))
    r = duracion_residual(e,3,2)
    assert r['n'] == 2 and r['n_cerrados'] == 4
    assert r['esperado_d'] == 4 and r['mediana_d'] == 2 and r['p90_d'] == 6
    assert 'sesgo' in r['sesgo']
    assert duracion_residual(e,3,3)['estado'] == 'insuficiente'
    assert duracion_residual(e,9,1)['esperado_d'] is None
    r = duracion_residual(e,0,1)
    assert r['esperado_d'] == 4.5 and r['mediana_d'] == 3 and r['p90_d'] == 9
    with pytest.raises(ValueError):
        duracion_residual(e,-1)
    with pytest.raises(ValueError):
        duracion_residual(e,1,0)


def test_desvio_catalogo_retrocompatible_y_punto(tmp_path):
    path=tmp_path/'ruta.json'
    path.write_text(json.dumps(dict(rutas=[dict(id='r')], tramos=[])))
    assert cargar_alternativas(tmp_path) == {}
    assert ultimo_punto_decision(posicion(),LINEA)['estado'] == 'sin alternativa en catálogo; no se sugiere desvío'
    alt = dict(geometria=dict(type='LineString',coordinates=[[-65,-17],[-64.95,-16.98],[-64.9,-17]]),verificada=False)
    path.write_text(json.dumps(dict(rutas=[dict(id='r',alternativa=alt)])))
    leida = cargar_alternativas(tmp_path)['r']
    antes = ultimo_punto_decision(posicion(),LINEA,leida)
    assert not antes['verificada'] and 10 < antes['km_decision'] < 11
    assert 'Params' in antes['regla']
    assert ultimo_punto_decision(posicion(-64.95),LINEA,leida)['estado'] == 'la alerta ya no permite desviar'
    prefijo = dict(geometria=dict(type='LineString',coordinates=[LINEA[0],LINEA[1],[-64.95,-16.98],LINEA[-1]]),verificada=True)
    assert ultimo_punto_decision(posicion(),LINEA,prefijo)['km_decision'] == pytest.approx(antes['km_decision'],abs=.001)
    alt['verificada'] = 'sí'
    path.write_text(json.dumps(dict(rutas=[dict(id='r',alternativa=alt)])))
    assert cargar_alternativas(tmp_path)['r']['error']


def test_corte_mapa_corredor():
    linea = LINEA
    p,e,a = corte_tracking(linea,episodios(),pd.DataFrame(columns=['id_episodio','fecha_consulta']),T, minimo_n=1)
    assert len(p)==3 and len(e)==1 and not a.empty
    deck = mapa_tracking(linea,p,e)
    assert deck.map_style is None and 'NO verificada' in deck.to_json()


def test_app_tracking_activo_y_cache(tmp_path,monkeypatch):
    from logirisk import simulation
    data=tmp_path/'data'; data.mkdir()
    rutas=tmp_path/'rutas'; rutas.mkdir()
    from test_ui import guardar_corredor
    guardar_corredor(rutas)
    monkeypatch.setenv('LOGIRISK_DATA_DIR',str(data)); monkeypatch.setenv('LOGIRISK_ROUTES_DIR',str(rutas))
    pd.DataFrame([dict(fecha_consulta='2023-01-01',fecha_reporte='2022-12-01',fecha_fin='2022-12-02',
        latitud=-17.,longitud=-65.,estado='e - conflicto',sección='anterior',evento='bloqueo',
        alternativa_de_circulación_o_desvios='sin alternativa'),dict(fecha_consulta='2024-03-01',fecha_reporte='2024-02-29',fecha_fin=None,
        latitud=-17.,longitud=-65.,estado='e - conflicto',sección='![x](http://evil)',evento='bloqueo',
        alternativa_de_circulación_o_desvios='sin alternativa')]).to_csv(data/'data.csv',index=False)
    llamadas=[]
    real=simulation.simular
    def contar(*a,**kw):
        llamadas.append(1); return real(*a,**kw)
    monkeypatch.setattr(simulation,'simular',contar)
    app=AppTest.from_file(Path('app.py').resolve(),default_timeout=60).run()
    assert not app.exception and not app.error
    tab=app.tabs[5]
    textos=' '.join(str(n.value) for tipo in ['text','warning','caption','info'] for n in tab.get(tipo))
    assert 'SIMULADO' in textos and 'NO verificada' in textos and 'exposición coincidente' in textos
    assert 'Tracking no disponible' not in textos
    assert any('id_camion' in d.value.columns and 'id_episodio' in d.value.columns for d in tab.dataframe)
    n=len(llamadas)
    assert n > 0
    next(x for x in tab.number_input if 'ruido' in x.label).set_value(0.).run()
    assert len(llamadas)==n and not app.exception
    app.tabs[5].date_input[0].set_value(pd.Timestamp('2024-01-01').date()).run()
    assert not app.exception
    assert any('Sin episodios activos' in x.value for x in app.tabs[5].info)


def test_indice_por_tramo_y_limite_memoria():
    e=episodios(); e['id_tramo']='t'
    indice=pd.DataFrame(dict(id_tramo=['t'],indice=[.6]))
    assert evaluar_alerta(posicion(),LINEA,e,100,indice).iloc[0].severidad == 'alta'
    with pytest.raises(ValueError,match='muestras'):
        simular_flota(LINEA,velocidad_kmh=.01,intervalo_s=1)
    with pytest.raises(ValueError):
        corte_tracking(LINEA,e,None,T,velocidad_kmh=0)


def test_app_catalogo_alternativa_tracking(tmp_path,monkeypatch):
    data=tmp_path/'data';data.mkdir()
    rutas=tmp_path/'rutas';rutas.mkdir()
    monkeypatch.setenv('LOGIRISK_DATA_DIR',str(data));monkeypatch.setenv('LOGIRISK_ROUTES_DIR',str(rutas))
    pd.DataFrame([dict(fecha_consulta=consulta,fecha_reporte=inicio,fecha_fin=fin,
        latitud=-17.,longitud=-65.,estado='e - conflicto',sección='sección',evento='bloqueo',
        alternativa_de_circulación_o_desvios='sin alternativa') for consulta,inicio,fin in [
            ('2023-01-01','2022-12-01','2022-12-02'),('2024-03-01','2024-02-29',None)]]).to_csv(data/'data.csv',index=False)
    (rutas/'scz_cbba.json').write_text(json.dumps(dict(tramos=[dict(id='t',nombre='t',geometria=dict(type='LineString',coordinates=LINEA))],
        rutas=[dict(id='scz-cbba',nombre='r',tramos=['t'],verificada=False,fuente_geometria='sintética',alternativa=dict(
            geometria=dict(type='LineString',coordinates=[[-65.08,-17],[-65,-16.95],[-64.9,-17]]),verificada=False))])))
    app=AppTest.from_file(Path('app.py').resolve(),default_timeout=60).run()
    assert not app.exception and not app.error
    tab=app.tabs[5]
    assert not any('Tracking no disponible' in x.value for x in tab.text)
    assert any('verificada=False' in x.value for x in tab.text)
    decisiones=next(d.value for d in tab.dataframe if 'km_decision' in d.value.columns)
    assert 'la alerta ya no permite desviar' in set(decisiones.estado)
    assert len(decisiones)>=1
    assert any('Apoyo a decisión' in x.value for x in tab.text)
    assert any('no es una pérdida observada ni garantía' in x.value for x in tab.text)
    assert not any('http://evil' in x.value for x in tab.markdown)


def test_prefijo_desplazado_y_exposicion():
    alt = dict(verificada=False, geometria=dict(type='LineString',
        coordinates=[[-65.1,-16.9999982],[-65,-16.9999982],[-64.95,-16.98],LINEA[-1]]))
    d = ultimo_punto_decision(posicion(), LINEA, alt)
    assert 10 < d['km_decision'] < 11
    assert ultimo_punto_decision(posicion(), LINEA, alt, km_al_cruce=5)['estado'] == 'la alternativa no evita la exposición detectada'


@pytest.mark.parametrize('datos', [{'rutas': {}}, {'rutas':[1]}, {'rutas':[1, {}]}])
def test_alternativas_malformadas(tmp_path, datos):
    (tmp_path/'r.json').write_text(json.dumps(datos))
    with pytest.raises(ValueError):
        cargar_alternativas(tmp_path)


def test_destino_fuera_ruta_dos_puntos_y_orden():
    e = episodios()
    final = posicion(-64.9)
    assert evaluar_alerta(final, LINEA, e, 100).attrs['estado'] == 'camión en destino'
    lejos = posicion(); lejos['lat'] = -17.1
    assert evaluar_alerta(lejos, LINEA, e, 100).attrs['estado'] == 'fuera de ruta'
    e2 = e.copy(); e2['id_episodio'] = 2; e2['longitud'] = -65.05
    tabla = evaluar_alerta(posicion(), [LINEA[0], LINEA[-1]], pd.concat([e,e2]),100)
    assert tabla.id_episodio.tolist() == [2,1]
    assert tabla.km_al_cruce.is_monotonic_increasing


def test_insuficiencia_indice():
    indices = pd.DataFrame(dict(id_episodio=[1], indice=[.8], n_insuficiente=[True]))
    a = evaluar_alerta(posicion(), LINEA, episodios(),100,indices)
    assert a.iloc[0].n_insuficiente and a.iloc[0].severidad == 'alta (n insuficiente)'


def test_residual_retrospectivo_sin_futuro_y_segundos():
    e = episodios(); e['abierto'] = False; e['fin'] = pd.Timestamp('2024-01-10')
    ref = e.copy(); ref['id_episodio'] = 2; ref['inicio'] = pd.Timestamp('2023-12-01')
    ref['fin'] = pd.Timestamp('2024-01-02'); ref['duracion_d'] = 32
    futuro = ref.copy(); futuro['id_episodio'] = 3; futuro['fin'] = T; futuro['duracion_d'] = 99
    corte = T + pd.Timedelta(seconds=17)
    # fin exactamente en t también se excluye de la referencia.
    futuro['fin'] = corte
    p, _, a = corte_tracking(LINEA, pd.concat([e,ref,futuro]),None,corte,
                             minimo_n=1,fecha_consulta_max=corte, ruido_m=0)
    fila = a[a.id_episodio == 1].iloc[0]
    assert fila.residual_n_cerrados == 1
    assert fila.residual_esperado_d == pytest.approx(32-(corte-e.iloc[0].inicio).total_seconds()/86400)
    assert a.edad_dato_h.min() == 0
    assert set(['residual_estado','residual_n','residual_n_cerrados','residual_esperado_d',
                'residual_mediana_d','residual_p90_d']) <= set(a.columns)
    assert p.edad_gps_s.between(0,30).all() and (p.edad_gps_s > 0).any()
    assert duracion_residual(pd.DataFrame(dict(abierto=[False],duracion_d=[4])),4,1)['n'] == 0


from logirisk.tracking.decision import recomendar_desvio
from logirisk.simulation import Params


def consejo(*, costo=10, stock=0, r=1, p90=1, alternativa=True, pos=None,
            residual_estado='estimación empírica', **kw):
    alt = dict(verificada=False, p_ex=1., geometria=dict(type='LineString',
        coordinates=[LINEA[0],[-65.08,-16.95],[-64.9,-16.95]])) if alternativa is True else alternativa
    return recomendar_desvio(dict(km_al_cruce=10), alt,
        dict(estado=residual_estado, esperado_d=r, p90_d=p90, n=20),
        Params(costo_extra_alternativa_usd_por_dia=costo),
        posicion=pos or posicion(), polilinea=LINEA, episodio=episodios().iloc[0],
        buffer_m=100, stock_disponible_t=stock, **kw)


def test_economia_manual_y_stock():
    c = consejo()
    assert c['terminos']['deficit_esperado_t'] == 1
    assert c['terminos']['quiebre_evitado_usd'] == 100
    assert c['terminos']['costo_desvio_esperado_usd'] == 10
    assert c['terminos']['beneficio_neto_usd'] == 90
    assert c['recomendacion'].startswith('DESVIAR')
    assert 'alternativa NO verificada' in c['recomendacion']
    assert not consejo(costo=101)['terminos']['desviar']
    assert 'stock cubre' in consejo(stock=1)['motivo']
    assert consejo(stock=1)['terminos']['beneficio_neto_usd'] == -10
    assert c['tipo'] == 'estimacion_condicional'
    assert c['advertencia'] == 'no es una pérdida observada ni garantía'


def test_economia_precondiciones_orden_y_buffer():
    assert 'sin alternativa' in consejo(alternativa=None)['motivo']
    assert 'ya pasó' in consejo(pos=posicion(-65.05))['motivo']
    tarde = dict(verificada=True, geometria=dict(type='LineString',
        coordinates=[LINEA[1],[-64.95,-16.95],LINEA[-1]]))
    assert 'no evita' in consejo(alternativa=tarde)['motivo']
    cruza = dict(verificada=True, geometria=dict(type='LineString',
        coordinates=[LINEA[0],[-65.05,-16.95],LINEA[1],LINEA[-1]]))
    assert 'cruza su buffer' in consejo(alternativa=cruza)['motivo']
    # Ya pasó prevalece aun cuando la alternativa atraviesa el bloqueo.
    assert 'ya pasó' in consejo(alternativa=cruza,pos=posicion(-65.04))['motivo']


def test_economia_respaldo_y_sensibilidad():
    c = consejo(residual_estado='insuficiente', r=None, p90=None, r_respaldo_d=2)
    assert c['terminos']['R_d'] == 2 and 'SUPUESTO R de respaldo' in c['fuente_R']
    assert consejo(residual_aplicable=False)['fuente_R'].startswith('SUPUESTO')
    c = consejo(stock=2,r=1,p90=4)
    assert c['decision_sensible_a_R'] and 'decisión sensible a R' in c['motivo']
    assert not c['terminos']['desviar'] and c['terminos_p90']['desviar']
    assert len(c['sensibilidad']) == 4


@pytest.mark.parametrize('costo', [0, 10, 100, 101])
def test_equivalencia_regla_motor(costo):
    from logirisk.simulation.engine import ejecutar
    p = Params(stock_inicial_t=0, stock_seguridad_mitigado_t=0, lead_time_dias=1,
               usar_alternativa=True, p_alternativa_disponible=1,
               costo_extra_alternativa_usd_por_dia=costo)
    bloqueos = np.ones((1,2), dtype=bool)
    out = ejecutar(p,bloqueos,3,np.zeros((1,2)),np.ones((1,2)))
    assert consejo(costo=costo)['terminos']['desviar'] == bool(out['llegadas'][0,1] > 0)
    assert consejo(costo=costo)['terminos']['desviar'] == (costo < 100)


def test_economia_probabilidades_fuentes_y_pago():
    alt = dict(verificada=True, p_ex=.5, indice_riesgo=.2, geometria=dict(type='LineString',
        coordinates=[LINEA[0],[-65.08,-16.95],[-64.9,-16.95]]))
    c = consejo(alternativa=alt)
    assert c['terminos']['beneficio_neto_usd'] == 35
    assert c['terminos']['costo_desvio_esperado_usd'] == 5
    del alt['p_ex']; del alt['indice_riesgo']
    c = consejo(alternativa=alt)
    assert c['terminos']['p_ex'] == .12 and c['terminos']['p_blq'] == 0
    assert any('Params.p_alternativa' in s for s in c['supuestos'])
    alt['p_ex'] = 2
    with pytest.raises(ValueError):
        consejo(alternativa=alt)


def test_persistencia_puede_invertir():
    assert consejo()['terminos']['desviar']
    bajo = consejo(p_persistencia=.01)
    assert not bajo['terminos']['desviar']
    assert bajo['terminos']['p_persistencia'] == .01
    assert any('R medido en t, no en t+ETA' in s for s in bajo['supuestos'])
    for p in [-.1, 1.1, float('nan')]:
        with pytest.raises(ValueError):
            consejo(p_persistencia=p)


def test_ejemplo_ficticio_y_error_aislado(tmp_path):
    from pathlib import Path
    from logirisk.geo.routes import cargar_catalogo
    from logirisk.ui.tracking import trayectoria_catalogo
    ejemplo = Path(__file__).resolve().parents[1]/'docs/ejemplos/ruta_ficticia.json'
    datos = json.loads(ejemplo.read_text())
    datos['rutas'].append(dict(id='mala', alternativa=dict(verificada=False, geometria=[])))
    (tmp_path/'ejemplo.json').write_text(json.dumps(datos))
    alts = cargar_alternativas(tmp_path)
    assert alts['mala']['error']
    assert ultimo_punto_decision(posicion(), LINEA, alts['mala'])['error']
    assert consejo(alternativa=alts['mala'])['motivo'].startswith('alternativa inválida')
    (tmp_path/'ejemplo.json').write_text(ejemplo.read_text())
    cat = cargar_catalogo(tmp_path)
    linea = trayectoria_catalogo(cat, 'demo-ficticia')
    assert list(map(list, linea[:2])) == datos['rutas'][0]['alternativa']['geometria']['coordinates'][:2]
    c = consejo(alternativa=alts['demo-ficticia'])
    assert c['terminos']['desviar']
    assert 'NO verificada' in c['recomendacion']
    no_diverge = dict(verificada=False, geometria=dict(type='LineString', coordinates=LINEA))
    assert ultimo_punto_decision(posicion(), LINEA, no_diverge)['error']
