# API local de LogiRisk — fase 1

Implementa los ámbitos A, B y C de `contrato-api.md` sobre las funciones existentes.
No importa ni ejecuta Streamlit (retirado del proyecto). No modifica los módulos de dominio ni sus fórmulas.

## Ejecutar

Desde la raíz del repositorio, con las dependencias ya instaladas:

```bash
LOGIRISK_DATA_DIR=data/golden .venv/bin/uvicorn logirisk.api.main:app --host 127.0.0.1 --port 8000
```

El comando solicitado, activando antes `.venv`, es:

```bash
uvicorn logirisk.api.main:app --host 127.0.0.1 --port 8000
```

Sin configuración adicional se usa `data/snapshots/data.csv` y `config/rutas`.
`LOGIRISK_DATA_DIR` y `LOGIRISK_ROUTES_DIR` son configuración del servidor;
ningún cliente puede proporcionar archivos, directorios o URLs. Usar exclusivamente
loopback; no publicar en LAN ni usar `0.0.0.0`. La aplicación rechaza Host ajeno a
`localhost`/`127.0.0.1`, pero el bind se configura en Uvicorn.

Las rutas canónicas llevan `/api/v1`. Existen alias sin prefijo para diagnóstico,
incluidos `/estado` y `/corredor`. No hay Swagger público. `GET /estado` funciona
incluso sin CSV o con CSV ilegible/vacío; los cálculos tienen errores específicos.

```bash
curl http://127.0.0.1:8000/api/v1/estado
curl http://127.0.0.1:8000/api/v1/corredor
curl 'http://127.0.0.1:8000/api/v1/episodios?limit=200&offset=0'
curl 'http://127.0.0.1:8000/api/v1/corredor/geometria?uso=3d'
```

Para calcular escenarios, copiar el SHA actual de `/estado`:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/simulaciones \
  -H 'Content-Type: application/json' -H 'X-LogiRisk-Client: local' \
  -d '{"sha256":"REEMPLAZAR_POR_SHA_ACTUAL","n_replicas":1000,"seed":0,"params":{}}'
```

Las réplicas, replay y trazas se consultan con el `resultado_id` devuelto:

```text
GET /api/v1/simulaciones/{resultado_id}/replicas?escenario=2&limit=200&offset=0
GET /api/v1/simulaciones/{resultado_id}/replay
GET /api/v1/simulaciones/{resultado_id}/replay/diario?escenario=2&limit=200&offset=0
GET /api/v1/simulaciones/{resultado_id}/trazas?limit=200
GET /api/v1/simulaciones/{resultado_id}/trazas?id_quiebre=2:0:8&limit=200
GET /api/v1/simulaciones/{resultado_id}/trazas/origenes?limit=200
```

`POST /tracking/corte` recibe SHA, selección, Params y controles de flota/residual.
`POST /tracking/posiciones` recibe controles de un viaje fijo y pagina sus muestras:
`{"sha256":"…","duracion_s":120.0,"limit":200,"offset":0}`. Su `inicio` es salida,
no hora de corte; no evalúa alertas por frame. La alternativa estructurada se
selecciona mediante `elegir_alternativa`; su geometría se simplifica a 10 m y
publica los metadatos de longitud y puntos. Para evitar repetir polilíneas,
`alternativa_elegida.geometria_ref` apunta a `datos.alternativas[ref]`, donde están
`geometria` y `simplificacion`; el campo inline `geometria` es null. No hay terreno ni elevación.

## Seguridad y semántica

- GET no accede a la red. Actualizar requiere un POST JSON explícito a
  `/api/v1/datos/actualizar` con `{}`. El oro y los enlaces resueltos hacia `golden`
  responden 409 `SOLO_LECTURA` antes de cualquier consulta remota.
- POST requiere Origin válido o `X-LogiRisk-Client: local` si falta Origin.
  Se admiten los orígenes locales del servidor y los dos de desarrollo en puerto
  5173 del contrato. Un Origin presente inválido siempre se rechaza. No se
  habilita CORS: esta entrega es para mismo origen. El cliente local propio no
  constituye autenticación multiusuario.
- Cuerpos cerrados, tipos JSON estrictos, números finitos; máximo 64 KiB incluso
  sin Content-Length. GET recibe parámetros query y no admite cuerpo. Las fechas
  requieren zona y se convierten a Bolivia antes de llamar al dominio.
- JSON estándar: NaN/NaT/infinito se publican como null, numpy como nativos,
  fechas ISO con `-04:00`. `esquema` identifica columnas por ruta, con unidad,
  tipo epistemológico y nullabilidad. Los textos externos permanecen cadenas:
  el frontend debe usar nodos de texto, nunca HTML ni markdown externo.
- JSON máximo 5 MiB; exceso devuelve 413 completo, sin truncar silenciosamente.
  Tablas paginadas: 200 por defecto, máximo 1000. La cadena causal contiene un
  objeto de página independiente para `quiebre`, `eventos` y `filas`, con el
  mismo limit/offset: cada tabla declara su propio `hay_mas` y `total`.
- Réplicas ≤20000, horizonte ≤3660, seed ≤2³²−1, buffer 10..10000 m, mínimo n
  residual ≤100000 y presupuesto ≤8000000 celdas por escenario. Bloque/replay
  nunca exceden la historia. Flota respeta los controles UI y ≤500000 muestras.
  Estos son presupuestos de transporte donde el dominio no impone máximos.
- Cada nivel de caché LRU tiene ocho entradas. Las claves analíticas usan SHA,
  huella del catálogo y JSON canónico de los parámetros; un SHA nuevo invalida
  historia, selecciones, resultados, tracking y animación. Estado usa metadatos
  de archivo para evitar releer sin cambios; parseo e historia usan SHA. Las
  lecturas de CSV proceden de bytes inmutables. Catálogos se comprueban antes y
  después de cargarlos. Los resultados son efímeros y un resultado expulsado o
  invalidado devuelve 404 `RESULTADO_NO_EXISTE`; recalcular mediante POST.
- Una simulación activa y hasta dos en espera; exceso 429. Se deduplica el
  cálculo de claves iguales. Actualización usa mutex no bloqueante (409 si
  ocupada). Los endpoints de cálculo son `def`, ejecutados en el threadpool.
  No hay timeouts/cancelación ni presupuesto global de RAM garantizados.
- `web/dist` se sirve en `/` solo si existe y no contiene symlinks. También se
  rechazan symlinks introducidos después del arranque durante lookup. Si no es
  elegible, `/` devuelve JSON con `frontend=false`. Las rutas API tienen prioridad.

## Verificación offline

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q tests/test_api_*.py
.venv/bin/python scripts/validar_cifras.py
git diff --check
```

Las pruebas HTTP usan `tests/api_cliente.py`, ASGI crudo con anyio; no requieren
httpx, TestClient ni red. Las descargas se reemplazan por opener simulado. La
prueba de equivalencia compara contra cifras congeladas en `tests/oraculo/`
(parquet/JSON generados con `preparar`/`estimar` del antiguo `app.py`, sin sus
decoradores, antes de borrarlo; requiere `pyarrow`, extra `dev`).
Si falta el oro, esa prueba hace skip con motivo; no sustituye el snapshot.

Evidencia y desviaciones concretas de esta ejecución: `contrato-api.md` §7.

La caché deduplica construcciones por clave fuera del mutex y publica solo si
su generación sigue vigente. Cambiar el CSV invalida los resultados sin esperar
al Monte Carlo en curso. Los metadatos `/metodologia` y
`/simulacion/parametros` no leen el snapshot: su sobre devuelve `sha256: null`
y cobertura nula. El límite de 3660 días corresponde solo a `horizonte_dias`.
Las advertencias del corte incluyen alternativas ausentes o inválidas incluso
cuando no hay alertas. Las cabeceras de seguridad se emiten una sola vez.
