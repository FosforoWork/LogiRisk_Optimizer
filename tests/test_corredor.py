"""Contratos del corredor y equivalencia exacta del índice espacial."""
import importlib.util
from pathlib import Path
import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import LineString
from logirisk.geo.routes import Catalogo
from logirisk.geo.assign import asignar_episodios, COLUMNAS
from logirisk.ui.corredor import perfil_longitudinal, estacionalidad, tiempo_viaje, cargar_corredor
from logirisk.ui.datos import cargar_snapshot, episodios_ventana
from logirisk.simulation import serie_diaria
from test_ui import guardar_corredor, GOLD, ROOT, entorno


def test_perfil_km_orden_y_critico():
    # Dos segmentos métricos contiguos de 1 y 2 km; orden inverso en el frame.
    geos = gpd.GeoSeries([LineString([(500000,8100000),(501000,8100000)]),
                         LineString([(501000,8100000),(503000,8100000)])], crs=32720).to_crs(4326)
    tramos = gpd.GeoDataFrame(dict(id=['b','a'], geometry=geos), crs=4326)
    cat = Catalogo(tramos.iloc[::-1], pd.DataFrame([dict(id='scz-cbba', tramos=['b','a'])]))
    perfil = perfil_longitudinal(cat, pd.DataFrame(dict(id_tramo=['a','b'], indice=[.7,.1])))
    assert perfil.id_tramo.tolist() == ['b','a']
    assert perfil.km_inicio.tolist() == pytest.approx([0,1], abs=1e-7)
    assert perfil.km_fin.tolist() == pytest.approx([1,3], abs=1e-7)
    assert perfil.critico.tolist() == [False,True]


def test_estacionalidad_manual():
    e = pd.DataFrame(dict(id_episodio=[1,2,3], inicio=pd.to_datetime(['2024-01-31','2024-02-01','2024-02-03']),
                         fin=pd.to_datetime(['2024-02-02','2024-02-03','2024-02-05'])))
    a = pd.DataFrame(dict(id_episodio=[1,1,2], id_tramo=['a','b','a']))
    serie = pd.DataFrame({'a':[True, True, True, False]}, index=pd.date_range('2024-01-31', periods=4))
    m = estacionalidad(e,a,serie,'2024-01-31','2024-02-04').set_index('mes')
    assert len(m) == 12
    assert m.loc[1].tolist() == [1,1,1,1,1.]
    assert m.loc[2].tolist() == pytest.approx([2,2,3,1,2/3])
    assert m.loc[3, ['n','dias_bloqueados','dias_observados','n_anios_observados']].tolist() == [0,0,0,0]
    assert pd.isna(m.loc[3,'fraccion_dias_expuestos'])


def test_tiempo_viaje_configurable(tmp_path, monkeypatch):
    guardar_corredor(tmp_path)
    r = pd.DataFrame(dict(id_ruta=['scz-cbba'], fraccion_dias_bloqueados=[.25]))
    t = pd.DataFrame(dict(id_tramo=['t'], n_episodios=[2], fraccion_dias_bloqueados=[.25]))
    assert tiempo_viaje(tmp_path,r,t)['horas_base'] == 6.07
    assert tiempo_viaje(tmp_path,r,t)['probabilidad'] == .25
    monkeypatch.setenv('LOGIRISK_TIEMPO_BASE_H', '8')
    assert tiempo_viaje(tmp_path,r,t)['horas_base'] == 8
    monkeypatch.setenv('LOGIRISK_TIEMPO_BASE_H', 'nan')
    assert tiempo_viaje(tmp_path,r,t)['error']
    assert tiempo_viaje(tmp_path,r,t)['horas_base'] == 6.07


def test_falta_catalogo(tmp_path):
    with pytest.raises(ValueError, match='generar_catalogo_valhalla.py'):
        cargar_corredor(tmp_path)


def anterior(episodios, catalogo, buffer_m=1000):
    """Bucle original de assign.py, guardado solo como oráculo de prueba."""
    lineas = catalogo.tramos.to_crs(catalogo.tramos.estimate_utm_crs())
    puntos = gpd.GeoSeries(gpd.points_from_xy(episodios.longitud, episodios.latitud), crs=4326).to_crs(lineas.crs)
    filas = []
    for ident,punto in zip(episodios.id_episodio,puntos):
        candidatos = []
        for tramo in lineas.itertuples():
            limite = buffer_m if pd.isna(tramo.buffer_m) else tramo.buffer_m
            distancia = punto.distance(tramo.geometry)
            if distancia <= limite+1e-6:
                candidatos.append((tramo.id,distancia))
        for tramo, distancia in candidatos:
            filas.append((ident,tramo,distancia,len(candidatos),len(candidatos)>1))
    return pd.DataFrame(filas,columns=COLUMNAS).sort_values(['id_episodio','distancia_m','id_tramo'],ignore_index=True)


@pytest.mark.skipif(not GOLD.exists(), reason='Oro ausente')
def test_asignacion_equivalencia_golden():
    df = cargar_snapshot(GOLD)
    e,_ = episodios_ventana(df,'2021-01-01',df.fecha_consulta.max())
    cat = cargar_corredor(ROOT/'config/rutas')
    a = asignar_episodios(e,cat)
    pd.testing.assert_frame_equal(a,anterior(e,cat),check_exact=True)
    assert a.id_episodio.nunique() == 254
    assert a.ambiguo.sum() == 46  # 46 asignaciones ambiguas, 23 episodios únicos.
    assert a.loc[a.ambiguo].id_episodio.nunique() == 23
    serie = serie_diaria(e,a,cat,'scz-cbba','2021-01-01',df.fecha_consulta.max())
    assert serie.any(axis=1).sum() == 420
    from logirisk.simulation import simular, Params
    previa = serie_diaria(e,anterior(e,cat),cat,'scz-cbba','2021-01-01',df.fecha_consulta.max())
    pd.testing.assert_frame_equal(serie, previa, check_exact=True)
    assert serie.attrs == previa.attrs
    for escenario in (1,2,3):
        actual,_ = simular(Params(),serie,escenario,1000,14,0,max_replicas_traza=0)
        original,_ = simular(Params(),previa,escenario,1000,14,0,max_replicas_traza=0)
        for clave in actual:
            if isinstance(actual[clave], pd.DataFrame):
                pd.testing.assert_frame_equal(actual[clave],original[clave],check_exact=True)
            else:
                assert actual[clave] == original[clave]



def test_medidor_importable():
    spec = importlib.util.spec_from_file_location('medidor',ROOT/'scripts/medir_rendimiento.py')
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    assert callable(modulo.medir) and callable(modulo.main)






def test_tracking_km_y_tramo(entorno):
    from logirisk.ui.tracking import corte_tracking, trayectoria_catalogo
    from logirisk.risk.metrics import calcular_metricas
    from test_ui import fuente
    df = fuente()
    e,v = episodios_ventana(df)
    cat = cargar_corredor(entorno[1])
    a = asignar_episodios(e,cat)
    t,_,_ = calcular_metricas(e,a,cat,desde='2021-01-01',hasta='2024-03-01')
    perfil = perfil_longitudinal(cat,t)
    _,_,alertas = corte_tracking(trayectoria_catalogo(cat,'scz-cbba'),e, pd.DataFrame(columns=['id_episodio']),
                                '2024-01-02', ruido_m=0, perfil=perfil)
    assert not alertas.empty
    assert alertas.tramo_primer_cruce.eq('t').all()
    assert (alertas.km_ruta_cruce >= alertas.km_al_cruce).all()
    assert alertas.km_ruta_cruce.between(0,perfil.km_fin.max()).all()


def test_asignacion_equivalencia_sin_oro():
    import numpy as np
    from shapely.geometry import Point
    rng = np.random.default_rng(1701)
    geos = gpd.GeoSeries([LineString([(500000,8100000),(504000,8100000)]),
                         LineString([(500000,8100500),(504000,8100500)]),
                         LineString([(500000,8102000),(504000,8102000)])], crs=32720).to_crs(4326)
    cat = Catalogo(gpd.GeoDataFrame(dict(id=['z','a','b'], buffer_m=[float('nan'),750.,250.], geometry=geos), crs=4326), pd.DataFrame())
    # Bordes métricos exactos antes del roundtrip WGS84 (< tolerancia de 1 µm).
    coords = [(502000,8101000), (502000,8101250), (502000,8102250),
              (502000,8100250), (510000,8110000)]
    coords += list(zip(rng.uniform(499000,505000,100),rng.uniform(8098500,8103500,100)))
    puntos = gpd.GeoSeries([Point(*xy) for xy in coords], crs=32720).to_crs(4326)
    e = pd.DataFrame(dict(id_episodio=rng.permutation(len(puntos)), longitud=puntos.x, latitud=puntos.y))
    actual = asignar_episodios(e, cat)
    pd.testing.assert_frame_equal(actual, anterior(e,cat), check_exact=True)
    assert actual.columns.tolist() == COLUMNAS
    assert actual.ambiguo.any()
    assert e.id_episodio.iloc[4] not in set(actual.id_episodio)
    for i, tramo in [(0,'z'),(1,'a'),(2,'b')]:
        fila = actual[(actual.id_episodio == e.id_episodio.iloc[i]) & (actual.id_tramo == tramo)]
        assert len(fila) == 1
        assert fila.distancia_m.iloc[0] == pytest.approx([1000,750,250][i], abs=1e-6)


def test_perfil_sin_exposicion(entorno):
    cat = cargar_corredor(entorno[1])
    perfil = perfil_longitudinal(cat, pd.DataFrame(dict(id_tramo=['t'], indice=[0.], n_insuficiente=[True])))
    assert not perfil.critico.any()


def test_tracking_primer_cruce_dos_tramos(monkeypatch):
    from logirisk.ui import tracking
    from shapely.geometry import Point
    coords = gpd.GeoSeries([Point(500000,8100000), Point(501000,8100000), Point(503000,8100000)], crs=32720).to_crs(4326)
    polilinea = [[p.x,p.y] for p in coords]
    punto = gpd.GeoSeries([Point(501500,8100000)], crs=32720).to_crs(4326).iloc[0]
    ep = pd.DataFrame([dict(id_episodio=1, inicio=pd.Timestamp('2024-01-01'), fin=pd.Timestamp('2024-01-10'), abierto=False, duracion_d=9., longitud=punto.x, latitud=punto.y)])
    monkeypatch.setattr(tracking, 'ultimas_posiciones', lambda *a: pd.DataFrame([dict(id_camion=1, t=pd.Timestamp('2024-01-02'), lon=coords.iloc[0].x, lat=coords.iloc[0].y, km_recorridos=0., velocidad_kmh=60.)]))
    perfil = pd.DataFrame(dict(id_tramo=['primero','segundo'], km_inicio=[0.,1.], km_fin=[1.,3.]))
    _,_,alertas = tracking.corte_tracking(polilinea, ep, pd.DataFrame(columns=['id_episodio']), '2024-01-02', perfil=perfil, buffer_m=1000)
    # Episodio en km 1,5: primer contacto con radio 1 km en km 0,5.
    assert alertas.km_ruta_cruce.tolist() == pytest.approx([.5], abs=1e-6)
    assert alertas.tramo_primer_cruce.tolist() == ['primero']
    tramos = gpd.GeoDataFrame(dict(id=['primero','segundo'], buffer_m=[1000.,1000.], geometry=[LineString(polilinea[:2]),LineString(polilinea[1:])]), crs=4326)
    asignacion = asignar_episodios(ep,Catalogo(tramos,pd.DataFrame()))
    assert asignacion.iloc[0].id_tramo == 'segundo'










def test_generador_metadatos(tmp_path, monkeypatch):
    import json
    import sys
    spec = importlib.util.spec_from_file_location('generador', ROOT/'scripts/generar_catalogo_valhalla.py')
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    respuesta, salida = tmp_path/'respuesta.txt', tmp_path/'scz_cbba.json'
    respuesta.write_text(json.dumps(dict(trip=dict(legs=[dict(shape='principal')], summary=dict(time=25200,length=470.)), alternates=[dict(trip=dict(legs=[dict(shape='alterna')]))])))
    monkeypatch.setattr(modulo,'decodificar',lambda s: [[-65.1,-17],[-65,-17],[-64.9,-17 if s == 'principal' else -16.9]])
    monkeypatch.setattr(sys,'argv',['generar',str(respuesta),str(salida),'--id','scz-cbba','--nombre','Prueba','--proveniencia','Fixture','--costing','truck'])
    modulo.main()
    ruta = json.loads(salida.read_text())['rutas'][0]
    assert (ruta['tiempo_base_h'],ruta['longitud_km'],ruta['costing']) == (7.,470.,'truck')
    assert len(cargar_corredor(tmp_path).rutas) == 1


