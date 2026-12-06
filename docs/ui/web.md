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
