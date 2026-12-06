"""Paridad con la orquestación literal de app.py, sin ejecutar Streamlit."""
import ast
from pathlib import Path
import pandas as pd
import pytest
from api_cliente import pedir
from test_api_http import api
from logirisk.api.main import crear_app
from logirisk.api.servicio import Servicio
from logirisk.api.esquemas import Seleccion
from logirisk.simulation import Params, simular, comparar, replay, serie_diaria
from logirisk.ui.datos import cargar_snapshot, episodios_ventana, filas_origen
from logirisk.geo.assign import asignar_episodios
from logirisk.risk.metrics import calcular_metricas

ROOT=Path(__file__).resolve().parents[1]
ORO=ROOT/'data/golden/data.csv'


def funciones_app():
    arbol=ast.parse((ROOT/'app.py').read_text())
    funciones=[]
    for nodo in arbol.body:
        if isinstance(nodo,ast.FunctionDef) and nodo.name in {'preparar','estimar'}:
            nodo.decorator_list=[]
            funciones.append(nodo)
    contexto=dict(pd=pd, snapshot_cache=lambda path,sha:cargar_snapshot(path),
        historia_cache=lambda path,sha,incluir_d:episodios_ventana(cargar_snapshot(path),incluir_d=incluir_d),
        filas_origen=filas_origen, asignar_episodios=asignar_episodios, calcular_metricas=calcular_metricas,
        serie_diaria=serie_diaria, simular=simular, comparar=comparar, replay=replay)
    exec(compile(ast.Module(body=funciones,type_ignores=[]),'app.py','exec'),contexto)
    return contexto


@pytest.mark.skipif(not ORO.is_file(),reason='Oro ausente: se requiere data/golden/data.csv archivado para equivalencia')
@pytest.mark.parametrize('incluir_d', [False, True])
def test_equivalencia_oro_app_y_api(incluir_d):
    servicio=Servicio(ORO.parent,ROOT/'config/rutas')
    s=servicio.snapshot(); q=Seleccion(incluir_d=incluir_d)
    _,_,cat,p,ventana,_=servicio.preparar(s,q)
    contexto=funciones_app()
    df=cargar_snapshot(ORO)
    inicio=max(pd.Timestamp('2021-01-01'), df.fecha_consulta.min().normalize())
    fin=min(df.fecha_consulta.max().normalize()+pd.Timedelta(days=1), df.fecha_consulta.max())
    anterior=contexto['preparar'](str(ORO),s.sha,str(inicio),str(fin),incluir_d,cat,'scz-cbba',1000.)
    for nuevo,viejo in zip(p,anterior):
        pd.testing.assert_frame_equal(nuevo,viejo)
    if not incluir_d:
        assert p[2].id_episodio.nunique()==254
        assert int(p[6].any(axis=1).sum())==420
    # También ejecuta estimar de app.py: tres escenarios y semilla idénticos.
    esperados,comp,rep,trazas=contexto['estimar']((1000,14,0,90),Params(),anterior[6],anterior[0],anterior[1])
    app=crear_app(servicio)
    status,r,_=pedir(app,'POST','/simulaciones',{'sha256':s.sha,'incluir_d':incluir_d})
    assert status==200
    for i in (1,2,3):
        from logirisk.api.serializacion import limpiar
        assert r['datos']['escenarios'][str(i)]==limpiar({k:v for k,v in esperados[i].items() if k != 'replicas'})
    assert r['datos']['comparacion']==comp
    if not incluir_d:
        assert round(esperados[2]['costo_esperado_usd'],2)==3121.88
        assert round(esperados[3]['costo_esperado_usd'],2)==2783.17
    ident=r['datos']['resultado_id']
    cache=servicio.resultado(s,ident)
    pd.testing.assert_frame_equal(cache['trazas']['quiebres'],trazas['quiebres'])
    assert cache['replay']['ventana']==rep['ventana']

    for i in (1,2,3):
        pd.testing.assert_frame_equal(cache['escenarios'][i]['replicas'], esperados[i]['replicas'])
        status, tabla, _ = pedir(app,'GET',f'/simulaciones/{ident}/replicas?escenario={i}&limit=1000')
        assert status==200 and tabla['datos']['filas']==limpiar(esperados[i]['replicas'])


def test_paridad_tracking_con_adaptador(api):
    from logirisk.api.esquemas import Corte
    from logirisk.api.serializacion import limpiar
    from logirisk.ui.corredor import cargar_corredor, perfil_longitudinal
    from logirisk.ui.tracking import trayectoria_catalogo, corte_tracking, recomendacion_tracking
    from logirisk.tracking.desvio import cargar_alternativas
    _,servicio,_=api
    s=servicio.snapshot()
    cat=cargar_corredor(servicio.routes_dir)
    df=cargar_snapshot(servicio.path)
    inicio=max(pd.Timestamp('2021-01-01'),df.fecha_consulta.min().normalize())
    fin=df.fecha_consulta.max()
    e,o,a,t,_,_,_=funciones_app()['preparar'](str(servicio.path),s.sha,str(inicio),str(fin),False,cat,'scz-cbba',1000.)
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
