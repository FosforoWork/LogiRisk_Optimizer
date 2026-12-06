"""API local. Ejecutar uvicorn logirisk.api.main:app --host 127.0.0.1 --port 8000."""
from dataclasses import fields
import re
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Depends, Query, Request, Path as PathParam
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from pydantic import ValidationError

from logirisk.simulation import Params
from logirisk.tracking.alerta import episodios_activos
from logirisk.ui.datos import filas_origen
from logirisk.ui.resultados import cadena_causal, LIMITES
from .esquemas import Seleccion, Simulacion, Corte, Posiciones, Vacio, Fecha, Hash
from .serializacion import codificar, esquema, unidad
from .servicio import Servicio, ErrorAPI, local, pagina
from . import texto

MAX_BODY = 65536
MAX_RESPONSE = 5*1024*1024
ORIGENES = {'http://127.0.0.1:5173', 'http://localhost:5173', 'http://127.0.0.1:8000', 'http://localhost:8000'}


def crear_app(servicio=None, dist=None):
    servicio = servicio or Servicio()
    app = FastAPI(title='LogiRisk local', docs_url=None, redoc_url=None, openapi_url=None)
    app.state.servicio = servicio

    def emitir(s, datos, status=200):
        contenido = codificar(datos)
        if len(contenido) > MAX_RESPONSE:
            contenido = codificar(error(s, 'RESPUESTA_EXCESIVA'))
            status = 413
        return Response(contenido, status_code=status, media_type='application/json', headers={
            'X-Content-Type-Options':'nosniff', 'Referrer-Policy':'no-referrer', 'Cache-Control':'no-store',
            'Content-Security-Policy':"default-src 'self'; object-src 'none'; frame-ancestors 'none'"})

    def seguro_snapshot():
        try:
            return servicio.snapshot()
        except Exception:
            from .servicio import Snapshot
            return Snapshot(None, None, dict(desde=None,hasta=None), {}, [])

    def error(s, codigo, datos=None):
        r = servicio.sobre(s, datos)
        r['error'] = dict(codigo=codigo, mensaje='No se pudo procesar la solicitud.')
        r.setdefault('esquema', {})
        return r

    @app.exception_handler(ErrorAPI)
    def error_api(request, exc):
        s = getattr(request.state, 'snapshot', None) or seguro_snapshot()
        return emitir(s, error(s, exc.codigo, exc.datos), exc.status)

    @app.exception_handler(RequestValidationError)
    @app.exception_handler(ValidationError)
    def validacion(request, exc):
        s = getattr(request.state, 'snapshot', None) or seguro_snapshot()
        return emitir(s, error(s, 'PARAMETROS_INVALIDOS'), 422)

    @app.exception_handler(HTTPException)
    def http_error(request, exc):
        s = seguro_snapshot()
        return emitir(s, error(s, 'RECURSO_NO_EXISTE' if exc.status_code == 404 else 'SOLICITUD_INVALIDA'), exc.status_code)

    @app.exception_handler(Exception)
    def inesperado(request, exc):
        s = getattr(request.state, 'snapshot', None) or seguro_snapshot()
        return emitir(s, error(s, 'CALCULO_NO_DISPONIBLE'), 503)

    # ASGI puro: límite sobre bytes reales incluso sin Content-Length. Las
    # llamadas de cálculo y lectura se ejecutan en workers, nunca en este loop.
    class Seguridad:
        def __init__(self, app):
            self.app = app
        async def __call__(self, scope, receive, send):
            if scope['type'] != 'http':
                return await self.app(scope, receive, send)
            from starlette.concurrency import run_in_threadpool
            h = {k.decode('latin1').lower():v.decode('latin1') for k,v in scope['headers']}
            host = h.get('host', '')
            valido = bool(re.fullmatch(r'(?:127\.0\.0\.1|localhost)(?::[0-9]{1,5})?', host))
            if valido and ':' in host:
                valido = 1 <= int(host.rsplit(':', 1)[1]) <= 65535
            codigo, status = None, 400
            if not valido:
                codigo = 'HOST_INVALIDO'
            longitud = h.get('content-length')
            if codigo is None and longitud is not None:
                try:
                    n = int(longitud)
                    if n < 0:
                        raise ValueError
                    if n > MAX_BODY:
                        codigo, status = 'ENTRADA_EXCESIVA', 413
                except ValueError:
                    codigo, status = 'PARAMETROS_INVALIDOS', 422
            metodo = scope['method']
            if codigo is None and metodo == 'POST':
                origen = h.get('origin')
                permitido = origen in ORIGENES or origen == 'http://'+host
                if (origen is not None and not permitido) or (origen is None and h.get('x-logirisk-client') != 'local'):
                    codigo, status = 'ORIGEN_INVALIDO', 403
                if codigo is None and h.get('content-type', '').split(';')[0].strip().lower() != 'application/json':
                    codigo, status = 'PARAMETROS_INVALIDOS', 422
            body = bytearray()
            if not codigo:
                while True:
                    msg = await receive()
                    if msg['type'] == 'http.disconnect':
                        return
                    body.extend(msg.get('body', b''))
                    if len(body) > MAX_BODY:
                        codigo, status = 'ENTRADA_EXCESIVA', 413
                        break
                    if not msg.get('more_body', False):
                        break
                if metodo == 'GET' and body:
                    codigo, status = 'PARAMETROS_INVALIDOS', 422
            if codigo:
                s = await run_in_threadpool(seguro_snapshot)
                r = emitir(s, error(s, codigo), status)
                r.headers['X-Content-Type-Options'] = 'nosniff'
                r.headers['Referrer-Policy'] = 'no-referrer'
                return await r(scope, receive, send)
            entregado = False
            async def recibir():
                nonlocal entregado
                if not entregado:
                    entregado = True
                    return dict(type='http.request', body=bytes(body), more_body=False)
                return await receive()
            async def enviar(msg):
                if msg['type'] == 'http.response.start':
                    msg['headers'] = [(k,v) for k,v in msg['headers'] if k.lower() not in (b'x-content-type-options', b'referrer-policy')]+[(b'x-content-type-options',b'nosniff'), (b'referrer-policy',b'no-referrer')]
                await send(msg)
            return await self.app(scope, recibir, enviar)

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1','localhost'])
    app.add_middleware(Seguridad)

    def snapshot(request: Request):
        s = servicio.snapshot()
        request.state.snapshot = s
        return s

    def seleccion(request: Request):
        permitidos = set(Seleccion.model_fields)
        extras = set(request.query_params)-permitidos-{'limit','offset'}
        if extras or len(request.query_params.multi_items()) != len(request.query_params):
            raise ErrorAPI(422, 'PARAMETROS_INVALIDOS')
        return Seleccion.model_validate({k:v for k,v in request.query_params.items() if k in permitidos})

    S = Depends(snapshot)
    SEL = Depends(seleccion)
    Lim = Annotated[int, Query(ge=1, le=1000)]
    Off = Annotated[int, Query(ge=0)]

    def respuesta(s, datos, avisos=(), cat=None):
        return emitir(s, servicio.sobre(s, datos, avisos, cat))

    def estado(s=S):
        return respuesta(s, s.datos)

    def actualizar(cuerpo: Vacio):
        r = servicio.actualizar()
        return emitir(None, r)

    def corredor(q=SEL, s=S):
        return emitir(s, servicio.corredor(s, q))

    def geometria(uso: Literal['mapa','3d']='mapa', tolerancia_m: Annotated[float | None, Query(ge=0,le=50,allow_inf_nan=False)]=None,
                  sha256_catalogo: Hash | None=None, ruta_id: Annotated[str, Query(max_length=64)]='scz-cbba', s=S):
        return emitir(s, servicio.geometria(s, uso, tolerancia_m if tolerancia_m is not None else (2 if uso=='3d' else 10), sha256_catalogo, ruta_id))

    def episodios(q=SEL, limit: Lim=200, offset: Off=0, s=S):
        _, sha, _, p, ventana, avisos = servicio.preparar(s, q)
        return respuesta(s, dict(**pagina(p[0],limit,offset), ventana_efectiva=ventana, solicitud=q.model_dump()), avisos, sha)

    def activos(t: Fecha, incluir_d: bool=False, sha256: Hash | None=None, limit: Lim=200, offset: Off=0, s=S):
        servicio.exigir(s, sha256)
        e, _ = servicio.historia(s.sha, s.df, incluir_d)
        avisos = [texto.EXPOSICION]
        if local(t) > s.cobertura['hasta']:
            avisos.append('Corte posterior a cobertura: abiertos persistidos por SUPUESTO.')
        return respuesta(s, pagina(episodios_activos(e, local(t)),limit,offset), avisos)

    def origenes(id_episodio: int, sha256: Hash, incluir_d: bool=False, limit: Lim=200, offset: Off=0, s=S):
        servicio.exigir(s, sha256)
        e, v = servicio.historia(s.sha, s.df, incluir_d)
        if id_episodio not in set(e.id_episodio):
            raise ErrorAPI(404, 'EPISODIO_NO_EXISTE')
        return respuesta(s, pagina(filas_origen(s.df, v[v.id_episodio==id_episodio]),limit,offset), [texto.EXPOSICION])

    def metodologia():
        from .servicio import Snapshot
        s = Snapshot(None, None, dict(desde=None, hasta=None), {}, [])
        return respuesta(s, texto.metodologia())

    def parametros():
        from .servicio import Snapshot
        s = Snapshot(None, None, dict(desde=None, hasta=None), {}, [])
        filas = []
        for campo in fields(Params):
            valor = getattr(Params(),campo.name)
            filas.append(dict(nombre=campo.name, default=valor, json='boolean' if isinstance(valor,bool) else 'integer' if isinstance(valor,int) else 'number',
                unidad=unidad(campo.name), tipo='estimacion_condicional', rotulo='SUPUESTO',
                minimo=None if isinstance(valor,bool) else 1 if isinstance(valor,int) else 0,
                maximo=1 if campo.name.startswith('p_') else None,
                maximo_transporte=3660 if campo.name == 'horizonte_dias' else None))
        return respuesta(s, dict(parametros=filas))

    def simulacion(cuerpo: Simulacion, s=S):
        return emitir(s, servicio.simular(s,cuerpo))

    def replicas(resultado_id: Annotated[str, PathParam(max_length=64)],
                 escenario: Annotated[int, Query(ge=1,le=3)], limit: Lim=200, offset: Off=0, s=S):
        r = servicio.resultado(s,resultado_id)
        return respuesta(s,pagina(r['escenarios'][escenario]['replicas'],limit,offset),r['avisos'],r['catalogo'])

    def rep(resultado_id: Annotated[str, PathParam(max_length=64)], s=S):
        r = servicio.resultado(s,resultado_id)
        return respuesta(s,r['replay'],r['avisos'],r['catalogo'])

    def rep_diario(resultado_id: Annotated[str, PathParam(max_length=64)],
                   escenario: Annotated[int, Query(ge=1,le=3)], limit: Lim=200, offset: Off=0, s=S):
        r = servicio.resultado(s,resultado_id)
        d = r['trazas']['diario']
        datos = dict(**pagina(d[d.escenario == escenario],limit,offset,'diario'), escenario=escenario,
                     inventario_inicial_t=r['trazas']['inventario_inicial_t'][escenario], notas=texto.DIARIO)
        return respuesta(s,datos,r['avisos'],r['catalogo'])

    def trazas(resultado_id: Annotated[str, PathParam(max_length=64)], id_quiebre: Annotated[str | None,Query(max_length=64)]=None, limit: Lim=200, offset: Off=0, s=S):
        r = servicio.resultado(s,resultado_id)
        q = r['trazas']['quiebres']
        if id_quiebre is None:
            datos = dict(**pagina(q,limit,offset,'quiebres'), limites=LIMITES)
        else:
            if id_quiebre not in set(q.id_quiebre):
                raise ErrorAPI(404,'QUIEBRE_NO_EXISTE')
            cadena = cadena_causal(q,id_quiebre,r['episodios'],r['origenes'])
            datos = dict(limites=LIMITES)
            for nombre in ('quiebre','eventos','filas'):
                datos[nombre] = pagina(cadena[nombre],limit,offset)
        return respuesta(s,datos,r['avisos'],r['catalogo'])

    def trazas_origenes(resultado_id: Annotated[str, PathParam(max_length=64)], limit: Lim=200, offset: Off=0, s=S):
        r = servicio.resultado(s,resultado_id)
        return respuesta(s,pagina(r['trazas']['origenes'],limit,offset),r['avisos'],r['catalogo'])

    def tracking(cuerpo: Corte, s=S):
        return emitir(s, servicio.tracking(s,cuerpo))

    def posiciones(cuerpo: Posiciones, s=S):
        return emitir(s, servicio.posiciones(s,cuerpo))

    rutas = [('/estado',estado,['GET']),('/datos/actualizar',actualizar,['POST']),
        ('/corredor',corredor,['GET']),('/corredor/geometria',geometria,['GET']),
        ('/episodios',episodios,['GET']),('/episodios/activos',activos,['GET']),('/episodios/{id_episodio}/origenes',origenes,['GET']),
        ('/metodologia',metodologia,['GET']),('/simulacion/parametros',parametros,['GET']),('/simulaciones',simulacion,['POST']),
        ('/simulaciones/{resultado_id}/replicas',replicas,['GET']),('/simulaciones/{resultado_id}/replay',rep,['GET']),
        ('/simulaciones/{resultado_id}/replay/diario',rep_diario,['GET']),
        ('/simulaciones/{resultado_id}/trazas',trazas,['GET']),('/simulaciones/{resultado_id}/trazas/origenes',trazas_origenes,['GET']),
        ('/tracking/corte',tracking,['POST']),('/tracking/posiciones',posiciones,['POST'])]
    for ruta, endpoint, metodos in rutas:
        app.add_api_route('/api/v1'+ruta, endpoint, methods=metodos)
        # Alias explícitos para los comandos de diagnóstico pedidos en la tarea.
        app.add_api_route(ruta, endpoint, methods=metodos, include_in_schema=False)
    class EstaticosSeguros(StaticFiles):
        def lookup_path(self, path):
            root = Path(self.directory).absolute()
            candidato = root/path
            if any(p.is_symlink() for p in (candidato, *candidato.parents)):
                return '', None
            return super().lookup_path(path)

    directorio = Path(dist) if dist is not None else Path('web/dist')
    if directorio.is_dir() and not any(p.is_symlink() for p in (directorio.absolute(), *directorio.absolute().parents)) and not any(p.is_symlink() for p in directorio.rglob('*')):
        app.mount('/', EstaticosSeguros(directory=directorio, html=True, follow_symlink=False), name='web')
    else:
        @app.get('/')
        def raiz(s=S):
            return respuesta(s,dict(servicio='LogiRisk', api='/api/v1', frontend=False))
    return app


app = crear_app()
