"""Contrato HTTP offline y límites del transporte local."""
import hashlib
import io
import json
import socket
from pathlib import Path
from threading import Thread, Event

import numpy as np
import pandas as pd
import pytest
from api_cliente import pedir
from logirisk.api.main import crear_app
from logirisk.api.servicio import Servicio, Cache
from logirisk.api.serializacion import codificar
from logirisk.etl import source

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def api(tmp_path):
    datos, rutas = tmp_path/'datos', tmp_path/'rutas'
    datos.mkdir(); rutas.mkdir()
    filas = [dict(fecha_consulta=c, fecha_reporte=i, fecha_fin=f, latitud=-17., longitud=l,
        estado=estado, sección='<script>alert(1)</script>', evento='bloqueo',
        alternativa_de_circulación_o_desvios='sin alternativa', extra_fuente='texto adicional')
        for c,i,f,l,estado in [('2023-12-01','2023-12-30','2024-01-03',-65.,'e - conflicto'),
            ('2024-03-01','2024-01-10',None,-65.,'e - conflicto'),
            ('2024-03-01','2024-02-01','2024-02-10',65.,'d - cierre')]]
    pd.DataFrame(filas).to_csv(datos/'data.csv',index=False)
    tramo = dict(id='t',nombre='Ruta sintética',geometria=dict(type='LineString',coordinates=[[-65.1,-17.],[-65.,-17.],[-64.9,-17.]]))
    alternativa = dict(nombre='Alternativa sintética', verificada=False,fuente_geometria='fixture',
        geometria=dict(type='LineString', coordinates=[[-65.1,-17.],[-65.1,-17.1],[-64.9,-17.1],[-64.9,-17.]]))
    (rutas/'scz_cbba.json').write_text(json.dumps(dict(tramos=[tramo],rutas=[dict(id='scz-cbba',nombre='Ruta',
        tramos=['t'], verificada=False, fuente_geometria='Fixture',alternativa=alternativa)])))
    servicio=Servicio(datos,rutas)
    app=crear_app(servicio,dist=tmp_path/'sin-web')
    sha=pedir(app,'GET','/estado')[1]['sha256']
    return app,servicio,sha


def comprobar(r,status=200):
    assert r[0]==status, r[1]
    assert {'sha256','cobertura','advertencias'} <= r[1].keys()
    contenido=json.dumps(r[1],allow_nan=False)
    assert str(ROOT) not in contenido and '/tmp/' not in contenido
    assert dict(r[2])['x-content-type-options']=='nosniff'
    return r[1]


def test_estado_corredor_metodologia_geometria(api):
    app,s,sha=api
    estado=comprobar(pedir(app,'GET','/api/v1/estado'))
    assert estado['sha256']==sha and estado['datos']['legible']
    assert 'ruta' not in estado['datos']
    assert estado['cobertura']['hasta'].endswith('-04:00')
    c=comprobar(pedir(app,'GET','/corredor'))
    assert len(c['datos']['estacionalidad'])==12
    assert 'n_episodios' in c['datos']['tramos'][0]
    assert 'n insuficiente' in ' '.join(c['advertencias'])
    assert any('NO verificada' in x for x in c['advertencias'])
    assert c['esquema']['alertas_tramos[].indice']['tipo']=='medicion_historica'
    for uso,tol in [('mapa',10),('3d',2)]:
        g=comprobar(pedir(app,'GET','/corredor/geometria?uso='+uso))['datos']
        assert g['tolerancia_m']==tol
        assert g['puntos_originales']==3 and g['puntos_simplificados']>=2
        assert g['delta_longitud_km']==pytest.approx(g['longitud_simplificada_km']-g['longitud_original_km'])
    m=comprobar(pedir(app,'GET','/metodologia'))['datos']
    assert 'Kaplan' not in m['secciones'][0]['texto']  # solo bloque original
    assert 'SIMULADO' in m['banner_tracking'] and 'sesgo' in m['sesgo_residual']
    p=comprobar(pedir(app,'GET','/simulacion/parametros'))['datos']['parametros']
    assert len(p)==12 and all(x['rotulo']=='SUPUESTO' for x in p)


def test_episodios_paginacion_y_origenes(api):
    app,s,sha=api
    e=comprobar(pedir(app,'GET','/episodios?limit=1'))['datos']
    assert e['hay_mas'] and e['filas'][0]['inicio'].startswith('2023-12-30')
    siguiente=comprobar(pedir(app,'GET','/episodios?limit=1&offset=1'))['datos']
    assert not siguiente['hay_mas'] and siguiente['filas']!=e['filas']
    ident=e['filas'][0]['id_episodio']
    origen=comprobar(pedir(app,'GET',f'/episodios/{ident}/origenes?sha256={sha}'))['datos']['filas'][0]
    assert origen['extra_fuente']=='texto adicional' and origen['sección'].startswith('<script>')
    activos=comprobar(pedir(app,'GET','/episodios/activos?t=2025-01-01T00:00:00-04:00'))
    assert len(activos['datos']['filas'])==1 and any('posterior' in x for x in activos['advertencias'])
    comprobar(pedir(app,'GET',f'/episodios/999/origenes?sha256={sha}'),404)
    comprobar(pedir(app,'GET',f'/episodios/{ident}/origenes?sha256={"0"*64}'),409)


@pytest.mark.parametrize('url', ['/corredor?buffer_m=9','/corredor?buffer_m=10001','/corredor?umbral=nan',
    '/corredor?desde=2024-01-01','/corredor?hasta=1900-01-01T00:00:00-04:00',
    '/episodios?limit=1001','/episodios?offset=-1','/episodios/activos?t=sin-fecha',
    '/corredor/geometria?tolerancia_m=51','/corredor/geometria?uso=terreno', '/corredor?path=/tmp/secreto'])
def test_validacion_query(api,url):
    comprobar(pedir(api[0],'GET',url),422)


@pytest.mark.parametrize('url,cambios', [('/simulaciones',{'n_replicas':20001}),('/simulaciones',{'n_replicas':True}),
    ('/simulaciones',{'n_replicas':'100'}),('/simulaciones',{'params':{'demanda_diaria_t':'1'}}),
    ('/simulaciones',{'params':{'demanda_diaria_t':True}}),('/simulaciones',{'params':{'p_alternativa_disponible':1.1}}),
    ('/simulaciones',{'params':{'horizonte_dias':3661}}),('/simulaciones',{'seed':-1}),
    ('/tracking/corte',{'n_camiones':51}),('/tracking/corte',{'t':'2024-01-01'}),
    ('/tracking/posiciones',{'intervalo_s':0}),('/tracking/posiciones',{'url':'https://example.com'})])
def test_validacion_json(api,url,cambios):
    comprobar(pedir(api[0],'POST',url,{'sha256':api[2],**cambios}),422)


def test_simulacion_replay_trazas_replicas(api):
    app,s,sha=api
    resultado=comprobar(pedir(app,'POST','/simulaciones',{'sha256':sha,'n_replicas':10,'dias_replay':20,
        'params':{'stock_inicial_t':0.,'stock_seguridad_mitigado_t':0.}}))
    datos=resultado['datos']; ident=datos['resultado_id']
    assert set(datos['escenarios'])=={'1','2','3'}
    assert all('replicas' not in x for x in datos['escenarios'].values())
    reps=comprobar(pedir(app,'GET',f'/simulaciones/{ident}/replicas?escenario=2&limit=3'))['datos']
    assert len(reps['filas'])==3 and reps['hay_mas']
    rep=comprobar(pedir(app,'GET',f'/simulaciones/{ident}/replay'))['datos']
    assert all(len(x['replicas'])==1 for x in rep['escenarios'].values())
    q=comprobar(pedir(app,'GET',f'/simulaciones/{ident}/trazas?limit=1'))['datos']
    assert q['quiebres']
    quiebre=q['quiebres'][0]['id_quiebre']
    cadena=comprobar(pedir(app,'GET',f'/simulaciones/{ident}/trazas?id_quiebre={quiebre}&limit=1'))['datos']
    assert set(cadena)=={'quiebre','eventos','filas','limites'}
    assert 'deduplicar' in cadena['limites']
    comprobar(pedir(app,'GET',f'/simulaciones/{ident}/trazas/origenes?limit=2'))
    comprobar(pedir(app,'GET',f'/simulaciones/{ident}/trazas?id_quiebre=desconocido'),404)
    comprobar(pedir(app,'GET',f'/simulaciones/{ident}/replicas?escenario=4'),422)
    comprobar(pedir(app,'GET','/simulaciones/desconocido/replay'),404)
    comprobar(pedir(app,'POST','/simulaciones',{'sha256':sha,'longitud_bloque':9999}),422)
    comprobar(pedir(app,'POST','/simulaciones',{'sha256':sha,'n_replicas':20000,'params':{'horizonte_dias':3660}}),413)
    comprobar(pedir(app,'GET','/corredor?ruta_id=otra'),404)

def test_replay_diario_paginado_tipado_y_errores(api):
    app,s,sha=api
    ident=comprobar(pedir(app,'POST','/simulaciones',{'sha256':sha,'n_replicas':10,'dias_replay':20,
        'params':{'stock_inicial_t':0.,'stock_seguridad_mitigado_t':0.}}))['datos']['resultado_id']
    ruta=f'/simulaciones/{ident}/replay/diario'
    r=comprobar(pedir(app,'GET',f'{ruta}?escenario=2&limit=200'))
    datos=r['datos']
    assert datos['escenario']==2 and datos['total']==20 and not datos['hay_mas']
    assert [f['dia'] for f in datos['diario']]==list(range(20))
    assert datos['inventario_inicial_t']==0 and any('SUPUESTO' in n for n in datos['notas'])
    assert all(f['dia_historico'].endswith('-04:00') for f in datos['diario'])
    # Honestidad: la medición histórica no se mezcla con lo estimado por el modelo.
    e=r['esquema']
    assert e['diario[].bloqueado_historico']['tipo']==e['diario[].dia_historico']['tipo']=='medicion_historica'
    for campo,unidad in (('inventario_t','t'),('faltante_t','t'),('arribo_t','t'),('pendiente_t','t'),
                         ('pedido_liberado_t','t'),('costo_usd','USD'),('uso_alternativa','adimensional')):
        assert e[f'diario[].{campo}']['tipo']=='estimacion_condicional' and e[f'diario[].{campo}']['unidad']==unidad
    # Paginación estable y coherente con el escenario pedido.
    p1=comprobar(pedir(app,'GET',f'{ruta}?escenario=3&limit=7&offset=0'))['datos']
    p2=comprobar(pedir(app,'GET',f'{ruta}?escenario=3&limit=7&offset=14'))['datos']
    assert p1['hay_mas'] and not p2['hay_mas'] and len(p2['diario'])==6
    assert [f['dia'] for f in p2['diario']]==list(range(14,20)) and {f['escenario'] for f in p1['diario']}=={3}
    # Coincide con el resumen del replay: el costo diario suma el de la única réplica.
    rep=comprobar(pedir(app,'GET',f'/simulaciones/{ident}/replay'))['datos']
    for esc in (1,2,3):
        filas=comprobar(pedir(app,'GET',f'{ruta}?escenario={esc}&limit=1000'))['datos']['diario']
        assert sum(f['costo_usd'] for f in filas)==pytest.approx(rep['escenarios'][str(esc)]['replicas'][0]['costo_usd'])
    # Errores: genéricos, sin rutas internas.
    comprobar(pedir(app,'GET',f'{ruta}'),422)
    comprobar(pedir(app,'GET',f'{ruta}?escenario=4'),422)
    comprobar(pedir(app,'GET',f'{ruta}?escenario=1&limit=1001'),422)
    comprobar(pedir(app,'GET','/simulaciones/desconocido/replay/diario?escenario=1'),404)


def test_tracking_corte_y_viaje_fijo(api):
    app,s,sha=api
    r=comprobar(pedir(app,'POST','/tracking/corte',{'sha256':sha,'t':'2024-02-01T12:00:00-04:00',
        'ruido_m':0.,'stock_disponible_t':0.}))
    d=r['datos']
    assert len(d['posiciones'])==3 and d['activos'] and d['alertas']
    assert all(a['tipo']=='simulado' for a in d['alertas'])
    assert d['recomendaciones'][0]['alternativa_elegida']['nombre']=='Alternativa sintética'
    assert 'terminos_p90' in d['recomendaciones'][0]
    elegida=d['recomendaciones'][0]['alternativa_elegida']
    assert elegida['geometria'] is None and elegida['geometria_ref'] in d['alternativas']
    assert d['alternativas'][elegida['geometria_ref']]['simplificacion']['tolerancia_m']==10
    assert any('retrospectivo' in x for x in r['advertencias'])
    r=comprobar(pedir(app,'POST','/tracking/posiciones',{'sha256':sha,'duracion_s':60.,'limit':2}))
    assert len(r['datos']['filas'])==2 and r['datos']['hay_mas']
    segunda=comprobar(pedir(app,'POST','/tracking/posiciones',{'sha256':sha,'duracion_s':60.,'limit':2,'offset':2}))
    assert segunda['datos']['filas']!=r['datos']['filas']
    comprobar(pedir(app,'POST','/tracking/posiciones',{'sha256':sha,'n_camiones':50,'velocidad_kmh':1.,'intervalo_s':1}),413)


def test_seguridad_y_errores(api,monkeypatch):
    app,s,sha=api
    for headers,status in [({'host':'malicioso.example'},400),({'origin':'https://malicioso.example'},403),
                           ({'content-type':'text/plain'},422),({'content-length':'999999'},413)]:
        comprobar(pedir(app,'POST','/datos/actualizar',{},headers=headers),status)
    comprobar(pedir(app,'POST','/datos/actualizar',body=b'{}',headers={'content-type':'application/json'}),403)
    comprobar(pedir(app,'GET','/estado',body=b'{}'),422)
    comprobar(pedir(app,'POST','/datos/actualizar',body=b'x'*65537,headers={'content-type':'application/json','x-logirisk-client':'local','content-length':'1'}),413)
    comprobar(pedir(app,'GET','/inexistente'),404)
    def fallo(*a,**k): raise ValueError('/tmp/secretos.csv texto externo')
    monkeypatch.setattr(s,'corredor',fallo)
    # ServerErrorMiddleware vuelve a elevar tras enviar el 503; el cliente lo
    # recoge únicamente si la respuesta ya fue emitida.
    comprobar(pedir(app,'GET','/corredor'),503)


def test_actualizacion_solo_post_con_opener(api):
    app,s,sha=api
    payload=s.path.read_bytes()
    llamadas=[]
    def opener(url,timeout):
        llamadas.append(url)
        if url==source.PACKAGE_URL:
            return io.BytesIO(json.dumps({'resources':[{'name':'data','hash':'sha256:'+hashlib.sha256(payload).hexdigest(),'bytes':len(payload)}]}).encode())
        return io.BytesIO(payload)
    s.opener=opener
    r=comprobar(pedir(app,'POST','/datos/actualizar',{}))['datos']
    assert r['estado']=='al día' and llamadas==[source.PACKAGE_URL]
    payload=payload.replace(b'texto adicional',b'otra columna')
    llamadas.clear()
    r=comprobar(pedir(app,'POST','/datos/actualizar',{}))
    assert r['datos']['estado']=='actualizado' and r['sha256']!=sha
    assert source.URL in llamadas
    anterior=s.path.read_bytes()
    def fallo(*a,**k): raise OSError('/tmp/privado')
    s.opener=fallo
    r=comprobar(pedir(app,'POST','/datos/actualizar',{}),502)
    assert r['datos']['snapshot_conservado'] and s.path.read_bytes()==anterior


def test_oro_y_symlink_solo_lectura_antes_de_red(api,tmp_path):
    _,s,_=api
    oro=tmp_path/'golden';oro.mkdir(); (oro/'data.csv').write_bytes(s.path.read_bytes())
    enlace=tmp_path/'enlace';enlace.mkdir();(enlace/'data.csv').symlink_to(oro/'data.csv')
    def prohibido(*a,**k): pytest.fail('Red antes de SOLO_LECTURA')
    for directorio in (oro,enlace):
        app=crear_app(Servicio(directorio,s.routes_dir,opener=prohibido))
        comprobar(pedir(app,'POST','/datos/actualizar',{}),409)


def test_get_no_abre_red(api,monkeypatch):
    app,s,sha=api
    # socket.socket se conserva para el socketpair interno de asyncio. Toda
    # apertura/conexión de red (incluidas urllib y create_connection) falla.
    def no_red(*a,**k): pytest.fail('GET intentó acceder a red')
    original_socket=socket.socket
    class SocketSinRed(original_socket):
        def __init__(self,family=socket.AF_INET,*a,**k):
            if family in (socket.AF_INET,socket.AF_INET6):
                no_red()
            super().__init__(family,*a,**k)
        connect=no_red
    monkeypatch.setattr(socket,'socket',SocketSinRed)
    monkeypatch.setattr(socket,'create_connection',no_red)
    for url in ['/estado','/corredor','/corredor/geometria','/episodios','/metodologia','/simulacion/parametros',
        '/episodios/activos?t=2024-01-01T00:00:00-04:00',f'/episodios/1/origenes?sha256={sha}']:
        comprobar(pedir(app,'GET',url))


def test_raiz_dist_y_symlinks(api,tmp_path):
    _,s,_=api
    web=tmp_path/'dist'
    assert pedir(crear_app(s,dist=web),'GET','/')[1]['datos']['frontend'] is False
    web.mkdir();(web/'index.html').write_text('<h1>Frontend local</h1>')
    assert pedir(crear_app(s,dist=web),'GET','/')[1]==b'<h1>Frontend local</h1>'
    (web/'secreto').symlink_to(s.path)
    assert pedir(crear_app(s,dist=web),'GET','/')[1]['datos']['frontend'] is False


def test_vacios_invalidos_y_cache(api,tmp_path):
    _,s,_=api
    app=crear_app(Servicio(tmp_path/'ausente',s.routes_dir))
    assert comprobar(pedir(app,'GET','/estado'))['sha256'] is None
    comprobar(pedir(app,'GET','/corredor'),404)
    s.path.write_text('invalido\n')
    app=crear_app(s)
    assert not comprobar(pedir(app,'GET','/estado'))['datos']['legible']
    comprobar(pedir(app,'GET','/corredor'),503)
    cache=Cache(2)
    for i in range(3): cache.obtener(str(i),lambda:i)
    assert list(cache.valores)==['1','2']
    assert json.loads(codificar({'nan':np.nan,'nat':pd.NaT,'i':np.int64(2),'b':np.bool_(True)}))=={'nan':None,'nat':None,'i':2,'b':True}


def test_presupuesto_respuesta_ocupado_y_catalogo(api,monkeypatch):
    app,s,sha=api
    for _ in range(3): assert s.admision.acquire(blocking=False)
    try:
        comprobar(pedir(app,'POST','/simulaciones',{'sha256':sha}),429)
    finally:
        for _ in range(3): s.admision.release()
    s.actualizacion.acquire()
    try:
        comprobar(pedir(app,'POST','/datos/actualizar',{}),409)
    finally:
        s.actualizacion.release()
    comprobar(pedir(app,'GET','/corredor/geometria?sha256_catalogo='+'0'*64),409)
    (s.routes_dir/'scz_cbba.json').write_text('{}')
    comprobar(pedir(app,'GET','/corredor'),503)
    import logirisk.api.main as main
    monkeypatch.setattr(main,'MAX_RESPONSE',10)
    comprobar(pedir(app,'GET','/metodologia'),413)


def test_snapshot_vacio_y_sin_exposicion(api):
    app,s,sha=api
    df=pd.read_csv(s.path)
    df.iloc[:0].to_csv(s.path,index=False)
    estado=comprobar(pedir(app,'GET','/estado'))
    assert estado['datos']['legible'] and estado['cobertura']=={'desde':None,'hasta':None}
    comprobar(pedir(app,'GET','/corredor'),422)
    df['estado']='a - normal'; df.to_csv(s.path,index=False)
    sha=comprobar(pedir(app,'GET','/estado'))['sha256']
    r=comprobar(pedir(app,'POST','/simulaciones',{'sha256':sha}))
    assert r['datos']['estado']=='sin_dias_bloqueados' and r['datos']['resultado_id'] is None
    comprobar(pedir(app,'POST','/tracking/corte',{'sha256':'0'*64}),409)


def test_invalidacion_cache_por_sha_y_deduplicacion(api):
    app,s,sha=api
    r=comprobar(pedir(app,'POST','/simulaciones',{'sha256':sha,'n_replicas':2}))
    assert len(s.resultados.valores)==1
    contenido=s.path.read_text().replace('texto adicional','texto cambiado')
    s.path.write_text(contenido)
    nuevo=comprobar(pedir(app,'GET','/estado'))['sha256']
    assert nuevo!=sha and not s.resultados.valores
    comprobar(pedir(app,'POST','/simulaciones',{'sha256':sha}),409)
    comprobar(pedir(app,'GET',f'/simulaciones/{r["datos"]["resultado_id"]}/replay'),404)
    cache=Cache(); inicio=Event(); fin=Event(); llamadas=[]
    def construir():
        llamadas.append(1);inicio.set(); assert fin.wait(5); return 'listo'
    resultados=[]
    def tarea(): resultados.append(cache.obtener('misma',construir))
    uno=Thread(target=tarea);dos=Thread(target=tarea)
    uno.start(); assert inicio.wait(5); dos.start();fin.set();uno.join(5);dos.join(5)
    assert llamadas==[1] and resultados==['listo','listo']


def test_post_origen_valido_y_tipo_fecha(api):
    app,s,sha=api
    r=comprobar(pedir(app,'POST','/tracking/corte',{'sha256':sha,'t':'2024-02-01T16:00:00Z'},
        headers={'origin':'http://localhost:5173'}))
    assert r['datos']['t']=='2024-02-01T12:00:00-04:00'
    comprobar(pedir(app,'POST','/simulaciones',{'sha256':sha,'hasta':'2024-03-01T00:00:00-04:00','incluir_d':'false'}),422)
    comprobar(pedir(app,'GET','/corredor?desde=1800-01-01T00:00:00-04:00'),422)

@pytest.mark.parametrize('chunks', [None, [b'x'*32000, b'x'*33537]])
def test_cuerpo_excesivo_sin_content_length(api, chunks):
    comprobar(pedir(api[0], 'POST', '/simulaciones', body=b'x'*65537, chunks=chunks,
        content_length=False, headers={'content-type':'application/json','x-logirisk-client':'local'}), 413)


def test_cabeceras_y_primer_rechazo(api):
    for url in ('/estado', '/inexistente'):
        headers = pedir(api[0], 'GET', url)[2]
        for nombre in ('x-content-type-options', 'referrer-policy'):
            assert sum(k == nombre for k,v in headers) == 1
    comprobar(pedir(api[0], 'POST', '/simulaciones', body=b'{}',
        headers={'origin':'https://otro', 'content-type':'text/plain'}), 403)


def test_esquema_nulos_y_unidades():
    from logirisk.api.serializacion import esquema, unidad
    nombres = ['residual_esperado_d','residual_p90_d','fraccion_dias_expuestos','distancia_exclusion_m']
    e = esquema(pd.DataFrame({c:[np.nan, 1.] for c in nombres}))
    assert all(e['[].'+c]['json']=='number' for c in nombres)
    assert esquema(pd.DataFrame({'x':pd.Series([None],dtype='Float64')}))['[].x']['json']=='number'
    assert esquema([{'x':1.}, {'x':None}])['[].x']['json']=='number'
    assert unidad('incluir_d')=='adimensional'


@pytest.mark.parametrize('alternativa', [None, {'error':'alternativa inválida'}])
@pytest.mark.parametrize('sin_alertas', [False, True])
def test_tracking_advierte_alternativa(api, monkeypatch, alternativa, sin_alertas):
    app,s,sha = api
    huella,cat,_ = s.catalogo()
    monkeypatch.setattr(s,'catalogo',lambda:(huella,cat,{} if alternativa is None else {'scz-cbba':alternativa}))
    r = comprobar(pedir(app,'POST','/tracking/corte',{'sha256':sha,
        't':'2023-12-01T00:00:00-04:00' if sin_alertas else '2024-02-01T12:00:00-04:00'}))
    assert ('sin alternativa en catálogo; no se sugiere desvío' if alternativa is None else alternativa['error']) in r['advertencias']
    if sin_alertas: assert not r['datos']['alertas']


def test_calculo_no_bloquea_lecturas_ni_cambio_csv(api, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    import logirisk.api.servicio as modulo
    app,s,sha = api
    previo = comprobar(pedir(app,'POST','/simulaciones',{'sha256':sha,'n_replicas':2}))['datos']['resultado_id']
    inicio,fin = Event(),Event()
    original = modulo.simular
    llamadas=[]
    def lento(*args, **kwargs):
        llamadas.append(1); inicio.set(); assert fin.wait(10)
        return original(*args, **kwargs)
    monkeypatch.setattr(modulo,'simular',lento)
    with ThreadPoolExecutor(4) as pool:
        solicitud={'sha256':sha,'n_replicas':3}
        uno=pool.submit(pedir,app,'POST','/simulaciones',solicitud)
        assert inicio.wait(5)
        dos=pool.submit(pedir,app,'POST','/simulaciones',solicitud)
        try:
            assert pool.submit(pedir,app,'GET',f'/simulaciones/{previo}/replay').result(5)[0]==200
            assert pool.submit(pedir,app,'GET','/estado').result(5)[0]==200
            s.path.write_text(s.path.read_text().replace('texto adicional','cambio'))
            assert pool.submit(pedir,app,'GET','/estado').result(5)[1]['sha256']!=sha
        finally:
            fin.set()
        assert uno.result(10)[0]==200
        assert dos.result(10)[0] in (200,409)
    assert previo not in s.resultados.valores


def test_posts_identicos_y_clave_normalizada(api, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    import logirisk.api.servicio as modulo
    app,s,sha=api
    original=modulo.simular; llamadas=[]; inicio=Event(); fin=Event()
    def lento(*a,**kw):
        llamadas.append(1); inicio.set(); assert fin.wait(5); return original(*a,**kw)
    monkeypatch.setattr(modulo,'simular',lento)
    with ThreadPoolExecutor(2) as pool:
        q={'sha256':sha,'n_replicas':2}
        uno=pool.submit(pedir,app,'POST','/simulaciones',q)
        assert inicio.wait(5)
        dos=pool.submit(pedir,app,'POST','/simulaciones',q)
        fin.set()
        r1,r2=uno.result(10),dos.result(10)
    assert llamadas==[1,1,1] and r1[0]==r2[0]==200
    r3=pedir(app,'POST','/simulaciones',{**q,'umbral':.9,'desde':'2021-01-01T04:00:00Z','hasta':'2024-03-02T00:00:00-04:00'})
    assert r3[1]['datos']['resultado_id']==r1[1]['datos']['resultado_id']
    assert len(llamadas)==3


def test_metadatos_independientes_de_snapshot(api, monkeypatch):
    def prohibido(): raise AssertionError('metadatos intentaron leer CSV')
    monkeypatch.setattr(api[1],'snapshot',prohibido)
    comprobar(pedir(api[0],'GET','/metodologia'))
    p=comprobar(pedir(api[0],'GET','/simulacion/parametros'))['datos']['parametros']
    assert {x['nombre'] for x in p if x['maximo_transporte'] is not None}=={'horizonte_dias'}


def test_ruta_verificada_sin_advertencia(api, monkeypatch):
    from logirisk.api import texto
    app,s,sha=api
    huella,cat,alt=s.catalogo()
    cat.rutas['verificada']=True
    monkeypatch.setattr(s,'catalogo',lambda:(huella,cat,alt))
    for metodo,url,datos in [('GET','/corredor/geometria',None),
        ('POST','/tracking/posiciones',{'sha256':sha,'duracion_s':30.}),
        ('POST','/tracking/corte',{'sha256':sha})]:
        r=comprobar(pedir(app,metodo,url,datos))
        assert texto.RUTA not in r['advertencias'] and texto.ROTULO not in r['advertencias']


def test_cache_invalidada_no_publica_y_recupera_error():
    from concurrent.futures import ThreadPoolExecutor
    cache=Cache(); inicio=Event(); fin=Event()
    def lento():
        inicio.set(); assert fin.wait(5); return 'viejo'
    with ThreadPoolExecutor(1) as pool:
        futuro=pool.submit(cache.obtener,'clave',lento)
        assert inicio.wait(5)
        try:
            cache.vaciar()
            assert cache.obtener('clave',lambda:'nuevo')=='nuevo'
        finally: fin.set()
        assert futuro.result(5)=='viejo'
    assert cache.obtener('clave',lambda:None)=='nuevo'
    def fallo(): raise ValueError('fallo esperado')
    with pytest.raises(ValueError): cache.obtener('error',fallo)
    assert cache.obtener('error',lambda:42)==42
