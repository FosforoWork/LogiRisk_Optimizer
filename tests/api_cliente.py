"""Cliente ASGI mínimo: sin httpx, TestClient ni sockets."""
import json
from urllib.parse import urlsplit
import anyio


def pedir(app, metodo, url, datos=None, headers=None, body=None, content_length=True, chunks=None):
    async def ejecutar():
        u = urlsplit(url)
        h = {'host':'127.0.0.1:8000', **(headers or {})}
        if datos is not None:
            contenido = json.dumps(datos).encode()
            h.setdefault('content-type','application/json')
            h.setdefault('x-logirisk-client','local')
        else:
            contenido = body or b''
        if content_length:
            h.setdefault('content-length',str(len(contenido)))
        partes = iter(chunks if chunks is not None else [contenido])
        partes = list(partes) or [b'']
        indice = 0
        scope = dict(type='http', asgi={'version':'3.0','spec_version':'2.4'}, http_version='1.1', method=metodo,
            scheme='http', path=u.path, raw_path=u.path.encode(), query_string=u.query.encode(), root_path='',
            headers=[(k.encode(),v.encode()) for k,v in h.items()], client=('127.0.0.1',1234), server=('127.0.0.1',8000))
        mensajes = []
        async def recibir():
            nonlocal indice
            if indice < len(partes):
                cuerpo = partes[indice]
                indice += 1
                return dict(type='http.request', body=cuerpo, more_body=indice < len(partes))
            await anyio.sleep_forever()
        async def enviar(mensaje):
            mensajes.append(mensaje)
        async def pulso():
            # Mantiene activo el selector en entornos con wakeups de threads restringidos.
            while True:
                await anyio.sleep(.01)
        async with anyio.create_task_group() as grupo:
            grupo.start_soon(pulso)
            with anyio.fail_after(30):
                try:
                    await app(scope,recibir,enviar)
                except Exception:
                    if not any(m['type']=='http.response.start' for m in mensajes):
                        raise
            grupo.cancel_scope.cancel()
        inicio = next(x for x in mensajes if x['type']=='http.response.start')
        data = b''.join(x.get('body',b'') for x in mensajes if x['type']=='http.response.body')
        cabeceras = [(k.decode(),v.decode()) for k,v in inicio['headers']]
        return inicio['status'], json.loads(data) if 'application/json' in dict(cabeceras).get('content-type','') else data, cabeceras
    return anyio.run(ejecutar)
