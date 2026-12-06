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

**Replay dispone de diario de inventario, reposiciones y faltantes.** La limitación
anterior desapareció con `GET /api/v1/simulaciones/{resultado_id}/replay/diario`.
El cliente pagina de 1000 en 1000 por escenario (por defecto, 2), sin reconstruir
el motor. Mantiene el resumen y selector visibles durante la carga o el error diario.

Tres paneles SVG comparten fechas: inventario escalonado e inicial, exposición
histórica y marcadores de faltante; arribos, pedidos liberados y pendientes;
faltantes diarios. El resumen incluye mínimo con fecha, reposiciones, toneladas,
quiebres y costos de quiebre, mantener, alternativa y total. El total proviene de
sumar el diario y corresponde a la réplica única de la tabla de trayectorias.
La tabla diaria desplegable muestra 25 filas por tramo, ampliables y reducibles.
Las notas del endpoint aparecen como texto plano con nombres legibles en
«Cómo leer esta trayectoria», sin repetir las captions de metodología.

Fecha y exposición coincidente son medición histórica, sin confirmar bloqueos.
El escenario 1 ignora los bloqueos y muestra las bandas grises; 2 y 3 las muestran
en amarillo. Todo saldo, pedido, arribo, faltante y costo es estimación condicional
con parámetros SUPUESTO: una trayectoria determinista, inventario reiniciado sin
pedidos previos, ventas perdidas sin backorder y alternativa con semilla fija 0.
No se verificó la presentación en navegador en R1; el supervisor revisa Firefox.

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

## Corrección de pantallas 2D — tarea A, 2026-12-06

Esta sección actualiza la evidencia 2D anterior. Base: main, HEAD `6e7602b`.
No se modificaron los archivos de Tracking ni sus tipos exclusivos. No hay commit.

- `App.tsx`: selección aplicada compartida, invalidación del resultado al cambiarla,
  skip-link que enfoca contenido sin navegar, hash desconocido conserva sección.
  La actualización muestra estado real y conservación del snapshot, incluido 502.
- `components/Data.tsx`: errores por `codigo`, avisos de sobres de éxito/error
  fusionados en un único «Avisos y límites» por pantalla. Los pies solo dan
  procedencia. Captions se consultan y muestran como texto plano.
- Corredor: `MapaCorredor`, `PerfilSvg`, `TablaTramos`, `FormularioSeleccion` y
  `Leyenda`. Perfil escala al máximo observado con eje y máximo rotulado; gris
  conserva n insuficiente con contorno y discontinuidad. El mapa es un grupo
  accesible con botones, leyenda gráfica sin hex en el copy, tabla con columna
  de muestra y selección sin caja. Ruta/fuente vienen del dato; ausencia de
  `verificada` falla a NO verificada. Checkbox alineado y etiqueta completa.
- Escenarios envía selección de Corredor en el POST, rotula ventana solicitada
  y recorte a cobertura; propone 1000 réplicas. Replay usa `replicas[0]` para
  costo/días/déficit pico y comparación; no usa esperado/P95/probabilidad.
  Declara alternativa con semilla 0 y avisa del escenario vacío en página parcial.
- Trazas hace una consulta por tabla causal, cada una con estado de offset propio;
  ignora las otras dos tablas del sobre para su paginación. Esto evita avanzar
  tablas cortas por el `hay_mas` de otra; implica tres consultas locales iniciales.
- Metodología incluye todos los captions deduplicados por texto. Formateo por
  unidad y notación científica para evitar cero falso; fracciones como porcentaje
  en tablas de exposición/probabilidad. SVG de gráficos tiene ancho mínimo y
  scroll en móvil; el mapa aumenta rotulación. Falta comprobarlo en capturas.

Verificación previa y refactor puro:

- Antes de editar se guardó `renderToString` de seis vistas con fixtures:
  Corredor, resumen/formulario/distribución de Escenarios, Replay y Trazas.
  Tras formatear se compararon ignorando espacios y comentarios vacíos de
  hidratación de React, que cambian al envolver JSX. La comparación pasó.
- Archivos de evidencia: `/tmp/logirisk-A-baseline.json`,
  `/tmp/logirisk-A-refactor.json` y `/tmp/logirisk-A-baseline.test.tsx`.
  SHA256 de cada array normalizado: `1b1b82efd19565ab63f718715ac20c2ce7199d3d19ee845b584756a400d1332b`.
- Alcance: esa comparación cubre las seis vistas anteriores, no efectos ni
  interacción. Metodología no tenía fixture de datos y quedó fuera de esta
  comparación previa; ahora tiene pruebas de vista vacía/captions y error.
- Se utilizó un ejecutable Prettier existente en caché, sin instalarlo ni añadir
  configuración/dependencia. Después se extrajeron componentes y aplicaron
  cambios funcionales con pruebas. Los fixtures pasan de JSON a TS para permitir
  textos concatenados de menos de 140 columnas; dos pruebas SHA verifican que
  sus valores completos siguen idénticos a los JSON originales.
- Se ajustaron tests antiguos del aviso fijo para exigir SIMULADA y eliminar
  la redundancia SIMULADO. Medianoche se comprueba con regex anclada; 10:00
  tiene caso negativo explícito. Sin jsdom ni nuevas dependencias.

Hallazgos revisados: los doce tienen sustento en el código previo. Matices:
`main.py::trazas` devuelve tres páginas con metadatos propios pero recibe un
solo offset; el fallo estaba en la navegación compartida del cliente. Replay
ya declaraba el límite de 200 filas y enlazaba a Trazas; faltaba advertir el
escenario vacío por ese límite. `serializacion.py::limpiar` conserva floats,
no impone decimales: km a tres decimales es política de presentación, no un
redondeo garantizado por el servidor.

Aceptación ejecutada sobre el árbol compartido (incluye los tests de B):

```text
cd web && npx tsc --noEmit && npx vitest run --configLoader runner
TypeScript: salida 0
Test Files  10 passed (10)
Tests       98 passed (98)
npx vite build --outDir /tmp/logirisk-build-A --emptyOutDir --configLoader runner
67 modules transformed; build correcto
JS inicial: 234,89 kB; 74,74 kB gzip según Vite (límite 120 kB)
```

Vite avisa de deprecación de `runner` y chunk Tracking >500 kB, cargado aparte.
No aparecieron errores atribuibles a B que requirieran reintento. No se escribió
`web/dist`. Tamaños gzip medidos además con Python `gzip.compress(..., mtime=0)`:

| Archivo de /tmp/logirisk-build-A | Bytes | gzip bytes |
|---|---:|---:|
| Captions-BHb3AXTs.js | 304 | 231 |
| Corredor-BGRE_hFQ.js | 8410 | 3092 |
| Escenarios-CEs0W5Re.js | 7697 | 2901 |
| Metodologia-D6MUOLtK.js | 720 | 410 |
| Replay-BO-GEbSQ.js | 4092 | 1725 |
| Tracking-CGdQilfz.js | 1015387 | 276866 |
| Tracking-DTkDpcJp.css | 2151 | 824 |
| Trazas-C_GFDAyN.js | 3654 | 1485 |
| index-BUctf7lI.css | 9424 | 2976 |
| index-u3yoLE-L.js | 234894 | 74036 |
| index.html | 464 | 316 |

Comprobación de longitud (solo archivos poseídos por A, incluidos fixtures/tests):

```python
from pathlib import Path
nombres = ['App.tsx', 'main.tsx', 'styles.css', 'presentation.ts',
           'api/client.ts', 'api/types.ts', 'api/client.test.ts']
archivos = [Path('web/src', nombre) for nombre in nombres]
for carpeta in ['components', 'screens', 'fixtures']:
    archivos += list(Path('web/src', carpeta).rglob('*'))
archivos += [Path('docs/ui/web.md')]
errores = [(str(p), i, len(linea)) for p in archivos if p.is_file()
           for i, linea in enumerate(p.read_text().splitlines(), 1) if len(linea) > 140]
print('Líneas >140:', len(errores))
```

Resultado: `Líneas >140: 0`. `git diff --check`: salida 0.
`git diff --exit-code -- web/package.json web/package-lock.json`: salida 0.

```sh
grep -REn 'dangerouslySetInnerHTML|innerHTML|eval[[:space:]]*\(|https?://' \
  web/src/{App.tsx,main.tsx,presentation.ts,styles.css,components,screens,fixtures} \
  web/src/api/{client,types}.ts
```

Sin coincidencias (salida 1 de grep). El bundle conserva URLs de diagnósticos,
metadatos y namespaces de React/Three/Fiber/GSAP, ya documentadas en Tracking;
no se afirma que el bundle carezca literalmente de URLs. Fuentes propias 2D
sin URLs externas; no se añadió descarga externa. No se ejecutó navegador,
HTTP real ni actualización remota: capturas a 360 px, foco, lector de pantalla
real y contraste visual quedan para el supervisor. SSR no certifica esas pruebas.

## Tracking 3D

Ruta `#/tracking`, cargada con React.lazy/Suspense. Implementación aislada en
`src/tracking/` y transporte propio `src/api/tracking.ts`. Sin nuevas dependencias,
sin drei, sin cambios de backend, catálogos o manifiestos.

La escena precede a los controles y a Lectura del momento. Altura 62vh limitada
entre 480 y 760 px. Una franja DOM sobre el canvas mantiene visibles SIMULADO,
ruta NO verificada y escala estilizada, sin elevación. El detalle se concentra en
«Avisos y límites», con advertencias de la API deduplicadas por minúsculas, acentos, puntuación e inclusión. Permanece
cerrado salvo mensajes que contienen crítico, error o inválido. La API entrega
strings sin nivel estructurado; esa detección es una heurística de presentación.
El Shell pertenece a otra tarea: sus propios avisos no se modifican aquí.
La leyenda de riesgo usa muestras gráficas, sin códigos hexadecimales en el copy.

Escena plana oscura, proyección equirectangular local centrada, unidad km.
Geometría solicitada a 10 m y limitada por tramo a ≤1500 puntos. Kilometraje
aproximado ajustado al inicio/fin UTM del perfil, sin navegación ni elevación.
Cinta exagerada de ancho 4,68, camión procedural escalado ×1 (ancho total 2,6) y vallas de altura 5
con franjas amarillas y negras. La cinta usa pares de vértices por segmento para
no triangular globalmente una forma sinuosa; material básico sin tone mapping: colores de leyenda sin deslavado por luces y gris
cuando n es insuficiente. Mitra limitada a dos semianchos, sin estrechar por longitud del segmento;
normales +Y, polygonOffset y separación vertical de 0,002 por tramo. Grilla tenue, plano oscuro y niebla dan referencia.
Estela corta solidaria al camión, sin inventar una trayectoria GPS.

«Seguir camión» es el modo por defecto. Cámara de persecución detrás y arriba,
orientada por rumbo, azimut inicial 0, mirando 24 unidades por delante, distancia inicial 40
y límites 36–48 unidades. El modelo puro verifica envolvente proyectada 10–14% a distancia inicial con FOV 50°.
La medición visual real queda pendiente. Arrastre/flechas ajustan azimut alrededor
del camión; rueda y +/− ajustan distancia. Botón o tecla V alternan Vista general,
que orienta el eje del corredor horizontal y ajusta su caja proyectada al 90% del canvas, considerando el aspecto.
Interpolación exponencial independiente de dt; movimiento reducido corta las
transiciones. La entrada GSAP va de general a seguimiento y aparece el camión.
Rótulos como sprites transparentes con contorno, textura SRGB y dispose explícito:
solo el camión seleccionado y exposiciones próximas (<35 km de escena). El rótulo
de alternativa también se restringe por proximidad. Textos externos como texto plano.

`useReloj` conserva useGSAP con scope/contextSafe, matchMedia, timeline de 60 s,
slider y velocidades 0,5/1/2/4×. Abre pausado. Canvas demand al pausar; always al
reproducir o durante entrada. La transición de cámara invalida hasta converger.
ErrorBoundary, pérdida de contexto y ausencia de WebGL2 conservan fallback SVG,
lectura y controles accesibles. Cámara y objetos se descomponen en Camion, Cinta,
Barreras, CamaraSeguimiento y Rotulo3D; lógica pura en camara.ts y geo.ts.

**Viaje fijo ≠ corte:** las muestras parten de una salida fija escalonada. El corte
recalcula posiciones con otro origen temporal. Sus posiciones, alertas, residual,
recomendaciones y registros completos permanecen en el bloque secundario cerrado
«Corte de la API: alertas, residual y recomendación». No se extrapolan decisiones
durante la animación. Alternativa seleccionada por camión/episodio resuelve
geometria_ref del corte; no se inventan alternativas ni cálculos económicos.

Vallas: `/episodios/activos?t=...`, todas las páginas, tras 250 ms sin cambios de
instante. Se retiran al cambiar el tiempo para no mostrar datos de otro frame.
Durante reproducción continua hay que pausar para consultarlas. Las huellas deben
coincidir; AbortController cancela al salir o recargar. El endpoint nacional no devuelve id_tramo. Se filtra por distancia perpendicular
a cada segmento de la geometría recibida, antes de limitar puntos de render: ≤1000 m
(inclusivo con tolerancia 1e-6 m, igual al default de assign.py). La barrera se proyecta
al punto más próximo; el panel distingue activos nacionales y del corredor, y aclara
que los restantes se omiten. Proyección equirectangular aproximada, no equivalencia
exacta con asignación UTM del backend ni buffers particulares del catálogo.
Se ocultan vallas a menos de 14 unidades estilizadas de cualquier camión en 3D.
Hay un camión por id: caja blanca para no seleccionados, amarilla para seleccionado,
cabina en +z local y rumbo atan2(dx,dz). La caja blanca reportada es compatible con
un remolque no seleccionado; sin captura disponible no se confirma su identidad.
Estado de consulta en role=status separado; un único detalle de avisos en esta zona,
sin los párrafos locales que repetían advertencias API. H2 informativo y sin botón
de recarga suelto; la recarga queda en Shell. Botón de cámara con fondo #14202af5,
texto #eef1ec, borde, foco y altura mínima 44 px (contraste de colores sólidos >13:1).

Verificación de la tarea B: pruebas puras sin WebGL y SSR del orden real de la
composición, franja única, detalle deduplicado, leyenda y escape. Se adapta la
prueba del Panel: ya no exige los avisos globales eliminados de ese componente;
se verifican en la franja. TypeScript, suite y build se ejecutan y sus resultados
concretos se reportan en la entrega, incluidos errores de archivos de la tarea A.
Build siempre fuera de web/dist. Sin navegador en este sandbox: el supervisor
debe comprobar capturas Firefox, picking, contraste, responsive, pérdida de
contexto, legibilidad y rendimiento real. SSR y proyección matemática no prueban
esas propiedades visuales.

Resultados B2 (comandos desde web/):

- `npx tsc --noEmit`: exit 0.
- `npx vitest run --configLoader runner`: 11 archivos, 107 tests aprobados en la
  primera ejecución (545 ms); sin errores concurrentes de A.
- `npx vite build --outDir /tmp/logirisk-build-B --emptyOutDir --configLoader runner`:
  exit 0, 339 ms. Tracking separado: 1016,38 kB / 280,66 kB gzip; CSS 2,37 / 0,87.
  JS inicial 234,89 / 74,74 kB gzip. Avisos de runner deprecado y chunk >500 kB.
- Baseline en copia temporal: Tracking de HEAD, resto del estado actual de A.
  JS inicial de igual tamaño sin comprimir y contenido idéntico normalizando hashes;
  no se añade código inicial por B2. No confundir con métricas de A en la tarea B previa.
- Pruebas añadidas: respuesta nacional paginada sin asignación y buffer dentro/fuera/borde;
  proyección a cinta; ocultación de vallas; mitra a 150°, triángulos sin inversión y
  normales +Y; convención frente +z/cabina y tangente real a km 1/100/200/317/400;
  deduplicación normalizada. La respuesta es un caso construido con la forma del
  endpoint inspeccionado en Python, no una nueva consulta HTTP real.
- Sin URLs externas ni dangerouslySetInnerHTML en archivos propios, líneas ≤140,
  diff --check limpio y manifiestos intactos. No se tocó .git ni se hizo commit.
- No se sostuvo ExtrudeGeometry en el estado recibido: ya había BufferGeometry,
  pero faltaba límite de mitra. El estado de consulta ya estaba fuera de Avisos en
  este árbol; se conserva separado y se agrega el conteo honesto del corredor.
- Sin navegador: quedan pendientes capturas, contraste renderizado, identificación
  visual de la caja y validación visual del km 317. Las pruebas no reemplazan esa revisión.

Resultados B3:

- Causa de la cinta fina: el límite de mitra por longitud vecina reducía el ancho en
  segmentos cortos (unidad km). Eliminado ese límite; ratio cinta/camión 4,68/2,6 = 1,8.
  Bordes claros y eje tenue conservan el relleno de riesgo. Vista general: mínimo 6 px.
- Camión ×1, ruedas apoyadas en la carretera (origen Y=0,95). Persecución inicial
  alineada detrás del rumbo, Y=28, distancia horizontal 40; envolvente proyectada
  12,91% y espacio delantero 71,13%. Prueba numérica de centrado y espacio delantero ≥60%. Suavizado conservado.
- Caja proyectada del corredor real: ancho 90% para aspectos 1, 970/600 y 2;
  ambos ejes caben al 90%. En formatos extremos manda el eje limitante.
- Con foco en la escena: V alterna; izquierda/derecha giran, arriba/abajo y +/−
  ajustan zoom; Escape restablece seguimiento, azimut 0 y distancia 40.
  Ayuda visible actualizada. No se probaron eventos reales de teclado en navegador.
- Canvas recibe texto alternativo neutro, probado con renderToString. Fallback SVG
  reservado para ausencia WebGL2, contexto perdido o ErrorBoundary.
- Estado de activos continúa fuera de Avisos; espacio reservado y conteo invisible
  conservando altura cuando el instante no coincide. No se reproduce el ítem observado
  dentro de Avisos en el árbol recibido; no se eliminan advertencias API legítimas.
- `npx tsc --noEmit`: exit 0. `npx vitest run --configLoader runner`: exit 0,
  13 archivos, 115 tests aprobados. Sin fallos A2.
- Build solicitado: exit 0, 290 ms. Tracking separado 1017,61 kB / 281,12 gzip;
  CSS tracking 2,40 / 0,87. JS inicial 236,89 / 75,44 kB gzip.
  Baseline temporal con tracking de HEAD y resto actual: JS inicial 236,89 / 75,44;
  contenido idéntico tras normalizar hashes de chunks. Ningún crecimiento de código inicial por B3.
- Avisos de build: loader runner deprecado y chunk >500 kB. Sin dependencias nuevas,
  manifiestos intactos, diff --check limpio, archivos propios sin líneas >140,
  URLs externas ni dangerouslySetInnerHTML. Sin commit ni escritura en .git.
- Sin navegador: pendientes capturas de persecución km 237/t06/4×, tamaño visual real,
  curvas y barreras próximas, interacción de teclado, contraste y WebGL/fallback real.
  La altura proyectada usa la caja completa del camión; las pruebas no sustituyen capturas.

## A2 · correcciones 2D

- Procedencia histórica única por pantalla: captions y parámetros no imprimen cobertura vacía.
- Parámetros con etiquetas humanas y unidad única; SUPUESTO en la cabecera del grupo.
- Perfil e histograma con hasta seis marcas equidistantes y tres cifras significativas.
  Mapa discontinuo solo para muestra insuficiente; extremos desplazados con halo.
- Distribución sobre todas las réplicas: páginas de hasta 1000, señal de cancelación y progreso.
  Se mantiene la tabla alternativa. Resultados reciben foco, desplazamiento y anuncio al terminar.
- Replay: resumen de réplica única arriba, déficit diario con fechas y hasta seis marcas;
  no se inventan inventario, reposiciones ni bloqueos diarios.
- Replay y Trazas agrupan atribuciones por quiebre y muestran 25 quiebres por página local.
  Trazas reúne todas las páginas antes de agrupar; cadena y origen se consultan al expandir.
  El costo se cuenta una vez por quiebre y la tarifa constante se indica en cabecera.
- Estimación de altura, con detalles cerrados: 25 filas × 48 px = 1200 px de cuerpo;
  Replay añade aproximadamente 900 px (resumen, gráfico, textos y controles): unos 2100 px.
  Trazas añade aproximadamente 500 px: unos 1700 px. No es una medición en Firefox;
  el ajuste de texto, avisos y expansión puede aumentar esas alturas.
- Verificación A2: TypeScript y 111 tests verdes, incluido el test adicional de paginación.
  Build inicial: 75,45 kB gzip; tracking diferido 280,66 kB gzip.
  Se actualizó una expectativa de texto antiguo a «Riesgo residual» por el requisito de etiquetas humanas.
  Pendiente validación visual nueva en Firefox y foco/desplazamiento con interacción real.

- Aceptación final A2: `npx tsc --noEmit` exit 0; `npx vitest run --configLoader runner`
  exit 0, 12 archivos y 111 tests (607 ms); build a `/tmp/logirisk-build-A` exit 0 (274 ms).
  Gzip: inicial 75,45 kB; Corredor 3,15; Escenarios 3,07; Replay 1,90; Trazas 1,93;
  Metodología 0,42; captions 0,23; CSS inicial 3,04 kB. Avisos: runner deprecado y tracking >500 kB.
  `git diff --check` limpio, cero líneas >140 en archivos propios, búsqueda HTML/eval sin coincidencias,
  `git diff --exit-code` de package*.json exit 0. No hubo errores de tracking que requirieran reintento.
- Alcance de pruebas: HTML SSR con fixtures y paginación del cliente simulada; no nueva consulta de
  aceptación a la API real ni captura. Los fixtures y sus pruebas de paridad permanecen intactos.
  La tarifa de Trazas se obtiene como costo/déficit de una fila positiva; el endpoint no entrega params.

## Accesibilidad y movimiento

Tarea P2, 2026-12-06. Evidencia recibida del supervisor: Firefox headless real,
seis pantallas a 1280 y 360 px; sin desbordamiento horizontal de página, idioma
español, landmarks y nombres de controles/SVG correctos, textos ≥12 px. Esas
mediciones son del supervisor antes de P2; no son capturas nuevas de esta tarea.

Correcciones P2:

- Extremos del mapa con posición y anclaje según mitad horizontal/vertical;
  halo de papel #EEF1EC. Test geométrico conservador: hasta 16 px por carácter,
  límites del viewBox y margen vertical. No mide glifos renderizados.
- `details > summary` tiene altura mínima 44 px y centrado vertical; se mantiene
  la altura de las filas de tablas. Regiones desplazables 2D enfocables, con
  nombre descriptivo y `role="region"`.
- Muestra de línea CSS decorativa en Replay, color #1B2A33 sobre #EEF1EC:
  contraste calculado de colores sólidos 12,93:1. Gris reservado para muestra
  insuficiente; exposición no aplicada usa tinta. No es un barrido de contraste.
- Quiebre sin evento atribuible: «Sin episodio activo atribuible ese día;
  no se inventa una causa previa.», dentro del detalle de cada quiebre.
- Contadores desde el costo anterior durante 0,6 s; valor final accesible es-BO
  independiente del span animado oculto a lectores, sin anuncios por tic,
  cifras tabulares y ancho mínimo. Escenarios conserva el resultado anterior
  durante el cálculo para comparar valores; Replay conserva el diario montado,
  oculto durante carga, y verifica el escenario de la respuesta antes de usarla.
- Solo tras cambios: destello de celdas modificadas (amarillo al 20 %, 0,8 s),
  línea escalonada y barras del Replay (0,5 s). Sin animación inicial, de scroll
  ni de entrada de sección. Módulo diferido con useGSAP, scope/contextSafe,
  import dinámico de GSAP, matchMedia y cancelación/limpieza; reduce conserva
  contenido final inmediato, incluso al cambiar la preferencia durante un tween.

Pruebas P2: límites de etiquetas, regla global de foco y prohibición de anular
outline sin sustituto en la misma regla, altura de summary, contenido accesible,
ausencia de efectos iniciales en SSR, reduce y ticks mediante GSAP simulado,
y ausencia de imports estáticos de GSAP fuera de Tracking/módulo diferido.
Vitest omite CSS incluso con ?raw en esta configuración: el test conserva la
importación ?raw mediante un mock que lee el archivo CSS real con Node, sin
cambiar configuración ni dependencias. No se simuló un lector de pantalla real.

Aceptación ejecutada:

```text
cd web && npx tsc --noEmit && npx vitest run --configLoader runner
TypeScript: exit 0
Test Files  16 passed (16)
Tests       133 passed (133)
npx vite build --outDir /tmp/logirisk-build-P --emptyOutDir --configLoader runner
exit 0, 72 módulos transformados
```

Build medido: JS inicial 237,50 kB / 75,60 kB gzip (+0,04 frente a los 75,56
medidos por el supervisor, dentro del límite +2). GSAP compartido `src-*.js`:
71,21 / 27,95 kB gzip. Tracking: 946,52 / 253,59 kB gzip. El chunk compartido
contiene GreenSock y es referenciado por Tracking y MovimientoEfecto; el JS
inicial no contiene implementación GreenSock/matchMediaRefresh/gsap-core y
el HTML no precarga ese chunk. Las listas de rutas para imports dinámicos
sí pueden aparecer en el índice; no implican cargar el motor al inicio.
Avisos del build: runner deprecado y Tracking mayor de 500 kB.

Sin navegador, red ni sockets durante P2. Pendiente revisión del supervisor:
rotulación renderizada en ambas anchuras, desplazamiento real por teclado,
foco visual, lector de pantalla real, contraste automático completo y aspecto
final/tiempos reales de animaciones. Las pruebas SSR y mocks no verifican eso.

Desviación observada: al inicio git status solo mostraba `.agents/`; durante
P2 aparecieron modificaciones ajenas en Tracking y archivos nuevos de exportación.
No las produjo P2 ni se revirtieron. Los comandos de aceptación validan el árbol
presente al ejecutarse; los tamaños pueden cambiar si continúa esa edición.
Archivos propios: Corredor, Escenarios, Replay, Trazas, replay/Diario y su test,
styles.css, components/Movimiento, MovimientoEfecto y p2.test, y este documento.
Sin commit ni cambios propios en Tracking, Python, API o package*.json.

Última ejecución P2 (09:45:19, sustituye la aceptación verde anterior):

```text
npx tsc --noEmit: exit 0
npx vitest run --configLoader runner: exit 1
Test Files  1 failed | 17 passed (18)
Tests       1 failed | 157 passed (158)
npx vite build --outDir /tmp/logirisk-build-P --emptyOutDir --configLoader runner: exit 0
```

Fallo ajeno persistente: `src/tracking/panel.test.tsx:91`, prueba «panel SSR
conserva procedencia, términos, sensibilidad y escape», exige `p_persistencia`;
el Panel modificado durante P2 imprime «Probabilidad de persistencia».
No se tocó Tracking para hacer pasar la prueba. La aceptación global NO está
verde. Los seis tests de p2.test pasan. Las nuevas pruebas ajenas explican que
el total haya subido de 133 a 158 durante el trabajo.

Último build: JS inicial 237,50 / 75,60 kB gzip, GSAP compartido 71,21 / 27,95,
Tracking 953,37 / 256,07. Logs completos guardados en `/tmp/logirisk-P2-tests.log`
y `/tmp/logirisk-P2-build.log`. Verificaciones propias: cero líneas >140,
sin URLs externas ni dangerouslySetInnerHTML; diff --check exit 0 y comparación
de todos los package*.json con HEAD exit 0. No se afirma que los archivos ajenos
cumplan la longitud máxima. No hubo escrituras propias en .git.

### Paridad C1 con Streamlit

Corredor cubre ahora rutas («Corredor»), pooling con n<30, alertas de rutas y
tramos, viaje de referencia por tramo y estacionalidad mensual mediante dos
gráficos de barras (fracción de días expuestos y episodios). La tabla mensual
es la alternativa textual. El tramo crítico lleva texto y símbolo en perfil
y tabla. Las mediciones siguen sin implicar bloqueo confirmado.

Escenarios mantiene un borrador local: editar no recalcula. «Aplicar parámetros»
guarda los supuestos sin llamar a simulación; «Simular» aplica y calcula.
App conserva los aplicados durante la navegación y entrega selección y parámetros
a Tracking. Cada campo indica valor efectivo y procedencia (API o empresa).
La persistencia dura la sesión de App; no se guarda al recargar el navegador.

El shell expone SHA256, tamaño en bytes, modificación en Bolivia, legibilidad
y referencia declarada de desvío en «Estado de los datos». La referencia se
muestra sin modificar automáticamente ningún prior.

Corredor, comparación y réplicas de Escenarios, diario y trayectorias de Replay,
quiebres y tablas de cadena causal en Trazas ofrecen CSV con nombre accesible
y nota de medición o SUPUESTO. Se exportan las filas cargadas, sin aplicar el
recorte visual de 25 filas. Réplicas, diario y quiebres reutilizan sus cargas
completas existentes. La cadena causal exporta la página cargada de su tabla
independiente, explicitada en el nombre del botón; no descarga páginas no
consultadas. Trazas separa medición (evento, tramo, día histórico, duración)
de faltante y costo condicionales, con nombres legibles en español.

No se porta el mapa base: requiere red y una fuente externa; se conserva el
esquema local y su aviso de geometría no verificada. No se porta el tiempo
base editable: se muestra el valor y procedencia entregados por la API;
no hay en el contrato un control para cambiar ese cálculo. No se modificó Python.

Revisión por lectura: ambos gráficos nuevos tienen role img, nombre accesible,
title y tabla equivalente; texto de 14 px a escala 1:1, tinta #1b2a33 sobre
#eef1ec y desplazamiento interno con teclado. Esto conserva el ancho de página
a 360 px por estructura; no sustituye la comprobación visual del supervisor.
No se usaron navegador, red ni sockets.

Aceptación C1 local (2026-12-06):

- tsc --noEmit: exit 0.
- vitest run --configLoader runner: exit 0; 19 archivos, 168 tests verdes
  (159 existentes y nueve nuevos de C1; mocks de hooks/handlers, fixtures y SSR).
- vite build --outDir /tmp/logirisk-build-C --emptyOutDir --configLoader runner:
  exit 0; 77 módulos, 422 ms. JS inicial 238,24 kB / 75,79 kB gzip.
  Tracking separado 953,58 / 256,06 kB gzip; motor GSAP separado
  71,21 / 27,95 kB gzip y MovimientoEfecto 1,81 / 0,88 kB gzip.
  CSS inicial 11,12 / 3,45 kB gzip.
- Avisos: configLoader runner deprecado y chunk Tracking superior a 500 kB.
- git diff --check: exit 0. package*.json sin diferencias con HEAD.
  Cero líneas propias >140; sin URLs externas ni inserción de HTML.
  Contraste calculado de tinta/barras nuevas frente al fondo: 12,93:1.
- Sin commit. No se editaron Tracking, Python ni archivos de T1.
  El build y suite validan el árbol compartido presente durante la ejecución.
- Pendiente: capturas reales a 360 px, foco y desplazamiento en navegador,
  lector de pantalla y prueba integrada con API en ejecución (sin sockets).
  La nota de Trazas usa nombres españoles legibles en lugar de claves snake_case.

### Columnas de las tablas 2D (C2)

`presentation.ts` centraliza las etiquetas con acentos y el formato de columnas.
Las tablas genéricas resuelven la unidad por la ruta exacta de `Sobre.esquema`.
Las fracciones de exposición y probabilidad se muestran en porcentaje es-BO con
uno o dos decimales; el índice permanece adimensional. Los conteos no llevan decimales.
Los CSV conservan las claves y valores originales de la API.
Pooling conserva cada tramo y explica en el caption por qué se repiten las métricas de ruta.
