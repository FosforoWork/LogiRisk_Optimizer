"""Paridad de la API con cifras congeladas de la orquestación de app.py (retirado)."""
from pathlib import Path
import pandas as pd
import pytest
from api_cliente import pedir
from test_api_http import api
from oraculo_util import leer, meta, assert_igual
from logirisk.api.serializacion import limpiar
from logirisk.api.main import crear_app
from logirisk.api.servicio import Servicio
from logirisk.api.esquemas import Seleccion
from logirisk.simulation import Params
from logirisk.ui.datos import cargar_snapshot, episodios_ventana, filas_origen

ROOT=Path(__file__).resolve().parents[1]
ORO=ROOT/'data/golden/data.csv'
NOMBRES=['episodios','origenes','asignacion','tramos','rutas','pool','serie']


@pytest.mark.skipif(not ORO.is_file(),reason='Oro ausente: se requiere data/golden/data.csv archivado para equivalencia')
@pytest.mark.parametrize('incluir_d', [False, True])
def test_equivalencia_oro_congelado_y_api(incluir_d):
    """La API reproduce lo que calculaba app.py (congelado en tests/oraculo/)."""
    tag='d' if incluir_d else 'base'
    servicio=Servicio(ORO.parent,ROOT/'config/rutas')
    s=servicio.snapshot(); q=Seleccion(incluir_d=incluir_d)
    _,_,cat,p,ventana,_=servicio.preparar(s,q)
    for nombre,nuevo in zip(NOMBRES,p):
        assert_igual(nuevo,leer(f'prep_{tag}_{nombre}'))
    if not incluir_d:
        assert p[2].id_episodio.nunique()==254
        assert int(p[6].any(axis=1).sum())==420
    esperado=meta(f'est_{tag}')
    app=crear_app(servicio)
    status,r,_=pedir(app,'POST','/simulaciones',{'sha256':s.sha,'incluir_d':incluir_d})
    assert status==200
    for i in (1,2,3):
        assert r['datos']['escenarios'][str(i)]==esperado['escenarios'][str(i)]
    assert r['datos']['comparacion']==esperado['comparacion']
    if not incluir_d:
        assert round(esperado['escenarios']['2']['costo_esperado_usd'],2)==3121.88
        assert round(esperado['escenarios']['3']['costo_esperado_usd'],2)==2783.17
    ident=r['datos']['resultado_id']
    cache=servicio.resultado(s,ident)
    assert_igual(cache['trazas']['quiebres'],leer(f'est_{tag}_quiebres'))
    assert limpiar(cache['replay']['ventana'])==esperado['ventana']

    for i in (1,2,3):
        replicas=leer(f'est_{tag}_replicas{i}')
        assert_igual(cache['escenarios'][i]['replicas'],replicas)
        status, tabla, _ = pedir(app,'GET',f'/simulaciones/{ident}/replicas?escenario={i}&limit=1000')
        assert status==200 and tabla['datos']['filas']==limpiar(replicas)


def test_paridad_tracking_con_adaptador(api):
    from logirisk.api.esquemas import Corte
    from logirisk.ui.corredor import cargar_corredor, perfil_longitudinal
    from logirisk.ui.tracking import trayectoria_catalogo, corte_tracking, recomendacion_tracking
    from logirisk.tracking.desvio import cargar_alternativas
    _,servicio,_=api
    s=servicio.snapshot()
    cat=cargar_corredor(servicio.routes_dir)
    df=cargar_snapshot(servicio.path)
    fin=df.fecha_consulta.max()
    a,t=leer('trk_asignacion'),leer('trk_tramos')  # sintético, congelado de app.py
    # La UI usa historia completa para tracking, aunque las métricas usan ventana.
    historia,v=episodios_ventana(df,incluir_d=False)
    origenes=filas_origen(df,v)
    indices=a.merge(t[['id_tramo','indice','n_insuficiente']],on='id_tramo')
    linea=trayectoria_catalogo(cat,'scz-cbba')
    # Corte sobre un episodio de la ruta para ejercer alertas y recomendaciones.
    hora=pd.Timestamp('2024-02-01T12:00:00')
    posiciones,activos,alertas=corte_tracking(linea,historia,origenes,hora,
        velocidad_kmh=60.,intervalo_s=30,ruido_m=0.,indices=indices,
        fecha_consulta_max=fin,perfil=perfil_longitudinal(cat,t))
    q=Corte(sha256=s.sha,t=hora.tz_localize('America/La_Paz').to_pydatetime(),ruido_m=0.)
    r=servicio.tracking(s,q)['datos']
    pd.testing.assert_frame_equal(r['posiciones'],posiciones)
    pd.testing.assert_frame_equal(r['activos'],activos)
    assert not alertas.empty
    esperado=alertas.sort_values(['id_camion','km_al_cruce','id_episodio']).copy() if not alertas.empty else alertas
    if not esperado.empty: esperado['tipo']='simulado'
    pd.testing.assert_frame_equal(r['alertas'],esperado)
    alt=cargar_alternativas(servicio.routes_dir).get('scz-cbba')
    assert len(r['recomendaciones'])==len(alertas)
    for (_,alerta),actual in zip(alertas.iterrows(),r['recomendaciones']):
        consejo=recomendacion_tracking(alerta,alt,Params(),posiciones.set_index('id_camion').loc[alerta.id_camion],
            linea,activos.set_index('id_episodio').loc[alerta.id_episodio],1000.,
            Params().stock_inicial_t+Params().stock_seguridad_t,q.r_respaldo_d,q.p_persistencia)
        assert actual['id_camion']==alerta.id_camion and actual['id_episodio']==alerta.id_episodio
        assert limpiar({k:actual[k] for k in consejo})==limpiar(consejo)
