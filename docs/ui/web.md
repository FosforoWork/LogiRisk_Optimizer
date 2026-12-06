# Frontend local — fase 3

React + TypeScript + Vite, fuentes locales Barlow, papel de salar y SVG propio.
Sin nuevas dependencias, GSAP, mapas base ni HTML interpretado. Tracking sigue
como marcador para la fase 4. Metodología muestra las secciones del endpoint
como texto plano. No hay commit.

## Pantallas y decisiones

- Corredor: selección aplicada por formulario (desde/hasta exclusivo con zona
  Bolivia, incluir d, buffer 10..10000 m, umbral 0..1), ventana efectiva y avisos
  de recorte del servidor. Geometría `uso=mapa` con huella de catálogo esperada;
  proyección local equirectangular memoizada, no cartografía para navegación.
  Diez tramos seleccionables por clic/Enter/espacio, extremos aproximados,
  perfil por km, tabla histórica, doce meses, tiempo/longitud y procedencia,
  alertas. Gris `#9AA7A0` prevalece sobre cualquier índice cuando falta n.
- Escenarios: metadatos reales del formulario, mínimos/máximos/enteros/booleanos
  y validación de finitud. Controles de transporte para réplicas, bloque, replay
  y semilla. Solo el botón Simular hace POST; obtiene antes el SHA vigente.
  Resultados de los tres escenarios, comparación pareada y stock de seguridad
  TOTAL. Réplicas paginadas de 200 en 200; el histograma declara expresamente
  que representa la página, con n de página y total, y tabla alternativa.
  Los errores 409/413/422/429 explican cómo volver a intentar. Cada nuevo intento
  obtiene estado actual. El servidor decide historia suficiente y presupuesto.
- Replay: selector de escenario, ventana histórica, resúmenes, n=1 y déficit
  disponible en las primeras 200 filas de trazas, deduplicado solo para dibujar
  puntos por id_quiebre. Tabla alternativa conserva atribuciones originales.
  Enlace a todas las páginas de Trazas. No se agregan costos repetidos.
- Trazas: listado paginado, orden numérico de los componentes de id_quiebre
  dentro de la página; abrir un quiebre consulta cadena causal con sus tres
  páginas independientes (quiebre/eventos/filas de origen). La navegación del
  detalle avanza el offset compartido; cada sección informa su total y n.
  Texto externo escapado por React; unidades/tipos proceden del esquema.

Cada consulta cancela al desmontar o cambiar sus dependencias; el POST también
cancela al abandonar Escenarios. El estado global se conserva al navegar; un
cambio de SHA o actualización invalida el ID de resultado. Actualizar datos es
acción explícita, deshabilitada para snapshot de referencia. Se quitó StrictMode
del punto de entrada para no duplicar efectos de consulta en desarrollo.
Pantallas con React.lazy, sin enrutador añadido. SVG con viewBox, role img,
aria-label y title; tablas con caption y th scope. Contenedores de tablas con
scroll horizontal y controles que se apilan a 360 px; foco visible y ninguna
animación decorativa. Reserva mínima de carga; estabilidad visual no medida.
Números con Intl es-BO, fechas con America/La_Paz y reloj de 24 horas.

## Autoridad del código y limitación que impide paridad completa

Se contrastó `api/{esquemas,servicio,main}.py` con el cliente y respuestas ASGI.
Los tipos existentes ya reflejaban las formas reales; no fue necesario cambiar
campos. `types.ts` añade comentarios sobre límites y la ausencia de series.
El contrato narrativo antiguo no prevalece: buffer máximo 10000, horizonte
máximo 3660 y presupuesto 8 millones de celdas por escenario son límites reales.

**Replay no expone inventario, reposiciones ni bloqueos diarios.** Solo devuelve
resúmenes y una réplica agregada por escenario. Implementar esas tres series
exige ampliar el backend, fuera del alcance autorizado. El cliente no reproduce
el motor. Se declara la ausencia en pantalla y se presenta únicamente déficit
obtenido de trazas, con advertencia de truncamiento. La fase 3 no satisface esa
parte de la pantalla solicitada; no se declara paridad completa.

No se verifica carretera, extremos ni disponibilidad de alternativas. Exposición
coincidente ≠ bloqueo confirmado. Los resultados empresariales son estimaciones
condicionales bajo SUPUESTO, nunca pérdidas observadas. Advertencias, cobertura
y SHA abreviado se muestran junto a cada respuesta; parámetros/metodología
llevan SHA y cobertura nulos por diseño del servidor.

## Fixtures y comprobación sin sockets

Script de scratch `/tmp/logirisk-fixtures.py`, ejecutado con `.venv/bin/python`,
usa `tests/api_cliente.py`, `crear_app` y `Servicio` con `data/golden`.
GET estado/corredor/geometría/parámetros y POST simulación de 200 réplicas, más
GET replay/trazas/réplicas: todos devolvieron HTTP ASGI 200. Sin red ni sockets.
SHA del oro: `30a82498ee722932aaf2efdfeea410348fe8f6b2d0df9e3e35e9a1c78ec4c0d3`.
Dos fixtures JSON reales, sin inventar valores ni truncar respuestas:
`src/fixtures/corredor.json` (corredor+geometría) y
`src/fixtures/simulacion.json` (parámetros+simulación+replay+réplicas+trazas).
Cada archivo pesa menos de 150 KiB. No se incluye tracking: no se implementó
su pantalla ni se requiere para estas pruebas.

## Ejecutar

Con dependencias instaladas: `cd web && npm run dev`. Proxy `/api` al servidor
local en 127.0.0.1:8000. Producción: `npm run build`; el servidor monta `web/dist`
si existe y no contiene enlaces simbólicos. No se instalaron paquetes.

## Evidencia de aceptación de esta sesión

`cd web && npx tsc --noEmit && npx vitest run && npm run build`:
TypeScript salida 0; Vitest **3 archivos, 26 pruebas pasadas** (13 existentes y
13 nuevas); Vite 8.4.1 build correcto. Pruebas Node/renderToString sin jsdom,
red ni Testing Library: honestidad, escape, SVG/tablas accesibles, gris,
proyección, formato local, orden numérico, validación e histograma y errores
409/413/422/429. Una primera prueba de fecha asumía formato de 24 horas; se
explicitó hourCycle h23 y se volvió a correr la cadena completa.

Tamaños medidos con Python gzip, mtime=0, bytes por archivo (pueden diferir
levemente del gzip informado por Vite):

| Archivo | Bytes | Gzip bytes |
|---|---:|---:|
| Corredor-eFbJ36cq.js | 6335 | 2407 |
| Data-cut6FovV.js | 1999 | 1023 |
| Escenarios-CKGVKzrn.js | 6974 | 2529 |
| Metodologia-Ctp5TGQj.js | 434 | 289 |
| Replay-xL8Y7KEv.js | 2676 | 1278 |
| Trazas-Cn-YBfNA.js | 3694 | 1485 |
| barlow-condensed-latin-600-normal-BFJEwTuo.woff | 18892 | 18904 |
| barlow-condensed-latin-600-normal-DepVgxBB.woff2 | 22308 | 22336 |
| barlow-latin-400-normal-fsAxiSwU.woff | 19584 | 19551 |
| barlow-latin-400-normal-qiz4-Cze.woff2 | 22196 | 22224 |
| barlow-latin-600-normal-CNwfPWQD.woff | 19884 | 19884 |
| barlow-latin-600-normal-DILqtrty.woff2 | 22772 | 22800 |
| index-CNgLdrKR.css | 8756 | 2788 |
| index-DRHGfPLq.js | 229622 | 72119 |
| index.html | 464 | 318 |

Bundle JS inicial <120 KB gzip; CSS adicional 2788 bytes. Las fuentes se reportan
por separado: el total de recursos iniciales incluyendo tres woff2 supera
120 KB, por lo que ese umbral se cumple para el bundle de código, no para la
transferencia inicial completa con tipografía.

Búsqueda de URLs en dist: solo en el JS inicial, `https://react.dev/errors/`
y namespaces `http://www.w3.org/2000/svg`, `http://www.w3.org/1998/Math/MathML`,
`http://www.w3.org/1999/xlink`, `http://www.w3.org/XML/1998/namespace`.
Sin URL externa ejecutable añadida. `git diff --check`: salida 0.
`git diff --exit-code -- web/package.json web/package-lock.json`: salida 0,
ambos intactos. Solo se editaron web/ y este documento; .agents/ ya era ajeno.

**No hay navegador: nada se ha visto renderizado.** Sin validación visual a
360 px, foco real, contraste medido, lectores de pantalla ni layout shift.
No se abrieron sockets ni se verificó HTTP TCP/proxy. ASGI y renderToString no
sustituyen esas comprobaciones. No se ejecutó suite Python completa, auditoría
npm ni instalación, que no formaban parte de esta aceptación.

La última orden detiene por puerto únicamente el servidor propio iniciado para
la comprobación. No usar `pkill -f`. Estas órdenes son una receta pendiente,
no evidencia de que el build o HTTP hayan pasado en esta sesión.

## Cliente y marcadores

`src/api/types.ts` define respuestas, unidades/esquema, páginas, Params,
geometría, episodios, escenarios/réplicas/replay/trazas y tracking. El CSV
admite columnas adicionales como valores JSON; los demás modelos tienen
campos explícitos. `client.ts` cubre todos los endpoints, pagina mediante
limit/offset, codifica IDs/query y admite AbortSignal. POST envía JSON y
`X-LogiRisk-Client: local`. ErrorLogiRisk conserva código, mensaje, HTTP y
sobre; fallos de conexión se presentan sin detalles internos. La comprobación
runtime valida el sobre básico; no es un validador exhaustivo del dominio.

Al navegar se cancela la petición anterior mediante AbortController. Corredor,
Tracking y Metodología consultan su endpoint; Escenarios carga metadatos antes
de calcular. Replay/Trazas sin resultado muestran una acción de cálculo
explícita; con resultado consultan su endpoint. No se simula por navegación.
El resultado vive solo en memoria y se invalida al cambiar SHA o actualizar.
La acción de cálculo utiliza defaults del servidor, sin formulario final.
Actualizar datos requiere un clic y se deshabilita con snapshot de solo lectura;
el navegador llama al servidor local, que puede consultar la fuente remota.

Las pruebas Vitest usan entorno Node y renderToString, sin navegador, jsdom ni
Testing Library. Verifican honestidad en las seis secciones, escape de texto,
ausencia de inserción HTML, sobre de error, cabecera POST, GET y cancelación.

## Diferencias concretas: manda el código

- `/api/v1` es canónico; alias en raíz adicionales para diagnóstico.
- `total` existe en todas las páginas aunque algunos ejemplos lo omiten.
- `ruta.tramos` contiene IDs del catálogo.
- `procedencia_longitud` pertenece a **viaje**, no al nivel raíz de corredor.
- Replay también devuelve `supuestos` y `tipo` al nivel raíz.
- Cadena causal: `quiebre`, `eventos` y `filas` son páginas independientes;
  el listado de trazas usa `quiebres`.
- Orígenes de trazas son un join con columnas de quiebre; la fila fuente puede
  ser completamente nula. No se tipan como una fila original obligatoria.
- Tracking agrega `alternativas`, `t` y `ventana_efectiva`.
  `alternativa_elegida.geometria` es null y `geometria_ref` apunta a
  `datos.alternativas[ref]`, con línea y simplificación a 10 m.
- En retornos tempranos `terminos` conserva `{}`; no se fuerza a null.
  Algunos campos de punto de decisión son opcionales. `residual` de decisión
  solo conserva estado/esperado_d/p90_d/n/n_cerrados desde el adaptador.
- Posiciones paginadas agregan `inicio` y `significado_inicio`.
- Los errores reales también incluyen códigos como ORIGEN_INVALIDO,
  HOST_INVALIDO, RESULTADO_NO_EXISTE y CATALOGO_CAMBIO; código es string abierto.

## Evidencia de esta sesión y pendientes

**La fase no está validada ni completa.**

- Se intentó una sola generación inicial del lockfile con la orden indicada;
  no completó por falta de acceso DNS/red a registry.npmjs.org. `curl -I
  --connect-timeout 5 https://registry.npmjs.org/react` devolvió
  `curl: (6) Could not resolve host: registry.npmjs.org`. Se interrumpió el
  proceso pendiente (salida 130), sin generar package-lock.json. No se inventó
  el lockfile ni se cambió el registro. Por ello no se verificaron `resolved`.
- El bucle exacto solicitado se intentó: `npm ci` falló con **EUSAGE**, por
  falta de lockfile. Los pasos encadenados no corrieron.
- Intentos individuales: `npm audit` → **ENOLOCK**; `npm run build` →
  `vite: command not found`. `npx tsc --noEmit` y `npx vitest run`, con
  `npm_config_offline=true` para evitar más intentos de descarga bloqueados,
  devolvieron **ENOTCACHED**. No hay resultado de typecheck ni de pruebas.
- `npm ls --depth=0` → **ELSPROBLEMS**, las 17 dependencias declaradas figuran
  como UNMET DEPENDENCY. No hay versiones instaladas que reportar.
- No existe `web/dist`: grep devuelve directorio inexistente; no hay lista
  de namespaces XML ni tamaños gzip verificables. La búsqueda en fuentes e
  index no encontró URLs externas; eso no certifica el bundle.
- Uvicorn cargó la aplicación y completó startup, pero falló al abrir
  `127.0.0.1:8000`: `could not bind on any address`. Completó shutdown;
  no quedó servidor escuchando ni hubo que detenerlo por puerto.
  `fuser -n tcp 8000` también indicó `Cannot open a network socket`.
  GET / y API desde el build quedan pendientes.
- Como comprobación adicional sin sockets, se ejecutaron directamente
  Servicio.snapshot/corredor/tracking/simular sobre data/golden; devolvieron
  las formas esperadas. Simulación reducida: 1 réplica, horizonte 30 días;
  no sustituye HTTP, compilación ni tests del cliente.
- `git diff --check` pasó. Sin commit; cambios previos ajenos preservados.
- No se vio renderizado en navegador; responsive, foco y contraste necesitan
  comprobación visual real cuando se puedan instalar las dependencias.

## Tracking 3D

Ruta `#/tracking`, cargada con React.lazy/Suspense; el shell acepta un contenido
opcional y evita su antigua consulta duplicada de tracking. El resto del shell
conserva sus pruebas. Implementación aislada en `src/tracking/` y tipos propios
en `src/api/tracking.ts`, sin modificar tipos compartidos, API Python, catálogos,
manifest/lockfile ni enlaces de dependencias.

Escena plana #14202A, proyección equirectangular local con cos(latitud), centrada;
cinta extruida solo para grosor visual, sin terreno elevado. Geometría pedida a
10 m y limitada por tramo a un total ≤1500 puntos. El kilometraje de la cinta
se ajusta al inicio/fin UTM de cada tramo del perfil; es aproximado, no navegación.
Rampa lineal verde #2BB5A0 → amarillo #F2B705 → rojo #D64933, gris #9AA7A0
si n insuficiente o índice ausente. El mapa 2D no está implementado en esta
base: la equivalencia aquí es con la rampa declarada en diseno.md; no se verificó
la futura implementación de Fase 3.

Camiones procedurales con cajas/cilindros, estela estática sutil, rótulos de canvas
como texto plano, selección por escena y select accesible. Cámara por arrastre,
rueda, flechas y +/−; sin drei. Una entrada orquestada acerca la cámara al inicio
y hace aparecer camiones. useGSAP con scope/contextSafe, timeline de progreso
0..1, slider bidireccional y velocidades 0,5/1/2/4×. matchMedia omite la entrada
con movimiento reducido. No hay reproducción automática, tampoco sin esa
preferencia. Canvas dpr [1,2], demand al pausar, un useFrame de cámara; limpieza
automática de recursos declarativos y dispose explícito de geometrías/texturas
memoizadas. ErrorBoundary/contextlost/WebGL2 ausente llevan al SVG y conservan
panel/controles. La detección de contexto y recuperación visual no se probaron
con navegador.

Datos y diferencias respecto del contrato conceptual:

- Se consumen estado, corredor/perfil, geometría simplificada, corte y todas las
  páginas de posiciones; las huellas snapshot/catálogo deben coincidir. POST
  conserva X-LogiRisk-Client: local, AbortController cancela al salir/recargar.
  Se muestran acciones concretas para 409/413/422/503, vacíos y carga.
- **Viaje fijo ≠ corte:** `/tracking/posiciones` da muestras desde una salida
  fija con escalonamiento. `/tracking/corte` recalcula posiciones con otro origen
  temporal; no evalúa esas muestras. Por eso el panel distingue ambos tiempos y
  conserva las posiciones, edades GPS, alertas, km/tramo del primer cruce, ETA,
  residual y recomendaciones originales del corte. No se presentan como alertas
  del camión animado. No se implementó evaluación de alertas por frame: requeriría
  ampliar el adaptador Python, prohibido en esta fase.
- Vallas desde `/episodios/activos?t=...`, todas las páginas, tras 250 ms sin
  cambios del tiempo. Se retiran inmediatamente al cambiar el instante, por lo
  que durante reproducción continua no aparecen vallas de una hora anterior.
  Si se necesita visualizarlas, pausar o usar el slider. Abiertos posteriores a
  cobertura son persistidos por SUPUESTO. Las advertencias de todas las respuestas
  se muestran como texto plano.
- Alternativa del corte por camión/episodio: `geometria_ref` resuelta en
  `datos.alternativas`, origen general/exclusión y selección visibles. No se
  inventa geometría cuando falta; no se recalcula el apoyo económico en React.
  Se conserva completo el registro de cada recomendación: términos media/P90,
  sensibilidad, supuestos, fuente_R, errores, residual y punto de decisión.
  Las cifras auditables preservan hasta 17 dígitos significativos, con formato
  es-BO y unidades en términos económicos; las cifras de lectura usan un decimal.
- Controles sintéticos de viaje fijos: 3 camiones, 60 km/h, ruido 0 m, intervalo
  120 s, seed 0, escalonamiento 60 s; parámetros económicos por defecto del
  servidor, explícitamente SUPUESTO. Esta pantalla no incorpora un editor de
  Params/flota. La tabla de recomendación muestra los términos efectivos.

Validación offline ejecutada en este worktree:

- `npx tsc --noEmit`: salida 0, sin errores.
- `npx vitest run`: falla antes de ejecutar con EROFS al escribir configuración
  en el node_modules enlazado. `npx vitest run --configLoader runner`: **38 tests
  passed, 5 archivos**, incluidos los 13 previos; sin jsdom, WebGL ni sockets.
  Pruebas de proyección, extremos/mitad/fuera de rango, degeneradas, longitud,
  lookup, rampa, límites, formato, interpolación y errores/cabecera/señal; SSR de
  panel/controles/fallback. El test de ErrorBoundary aplica su transición real
  getDerivedStateFromError y verifica render: SSR no captura errores de hijos.
- `npm run build`: mismo EROFS en node_modules/.vite-temp. Sin tocar el enlace,
  `npm run build -- --configLoader runner` pasa: 49 módulos, 258 ms en la última
  ejecución. Vite advierte chunk >500 kB y deprecación de runner para Vite 9.
- Tamaños siguientes medidos con Python gzip, mtime=0, bytes. No confundir con
  el compresor de Vite (reportó inicial 72,60 kB y Tracking 279,47 kB gzip).
  Baseline anterior al cambio: JS inicial **70762 bytes gzip**; final **71986**,
  delta **+1224 bytes**, menor a 2 KB. Three/Fiber/GSAP están en el chunk Tracking,
  no en el inicial (import dinámico).

| Archivo dist | Bytes | gzip bytes |
|---|---:|---:|
| index.html | 464 | 315 |
| assets/index-CCcgnalS.js | 230188 | 71986 |
| assets/index-BOlrmxY-.css | 7319 | 2386 |
| assets/Tracking-BVt12Qo-.js | 1013054 | 276028 |
| assets/Tracking-Lsq25MN-.css | 1332 | 619 |
| assets/barlow-condensed-latin-600-normal-BFJEwTuo.woff | 18892 | 18904 |
| assets/barlow-condensed-latin-600-normal-DepVgxBB.woff2 | 22308 | 22336 |
| assets/barlow-latin-400-normal-fsAxiSwU.woff | 19584 | 19551 |
| assets/barlow-latin-400-normal-qiz4-Cze.woff2 | 22196 | 22224 |
| assets/barlow-latin-600-normal-CNwfPWQD.woff | 19884 | 19884 |
| assets/barlow-latin-600-normal-DILqtrty.woff2 | 22772 | 22800 |

`grep -REno 'https?://…|//[[:alpha:]]…' dist/` ejecutado y revisado. No devuelve
URLs en HTML/CSS/fuentes. En index-CCcgnalS.js: namespaces inertes
http://www.w3.org/1998/Math/MathML, http://www.w3.org/2000/svg,
http://www.w3.org/1999/xlink, http://www.w3.org/XML/1998/namespace y diagnóstico
https://react.dev/errors/. En Tracking-BVt12Qo-.js: namespaces
http://www.w3.org/1999/xhtml y http://www.w3.org/2000/svg; diagnóstico GSAP
https://gsap.com; React https://react.dev/errors/; errores Fiber
https://docs.pmnd.rs/react-three-fiber/api/objects#using-3rd-party-objects-declaratively
y https://github.com/react-spring/react-use-measure/#resize-observer-polyfills.
Metadatos de Fiber incluyen https://github.com/pmndrs/react-three-fiber/issues,
https://github.com/pmndrs/react-three-fiber#readme,
https://github.com/pmndrs/react-three-fiber.git,
https://opencollective.com/react-three-fiber y autores
https://github.com/codyjasonbennett, https://github.com/krispya,
https://github.com/drcmda, https://github.com/joshuaellis.
También hay dos falsos positivos en expresiones regulares de Three para resolver
rutas. Estos diagnósticos/metadatos exceden la antigua expectativa de «solo
namespaces», pero no son URLs ejecutadas como descargas: se inspeccionaron sus
usos en errores/metadata. No se descargan assets, fuentes, mapas ni modelos.

Nada se ha visto renderizado: sin navegador ni sockets, WebGL sin probar.
Quedan sin verificar cámara, picking, legibilidad de rótulos, pérdida de contexto,
rendimiento real, responsive, contraste y foco visual. Las pruebas SSR no
certifican esas propiedades. No se modificó el backend ni se probó HTTP real.

`git diff --check` pasó; manifiestos/lockfile sin cambios.
