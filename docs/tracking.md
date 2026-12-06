# Tracking (simulado) — Fase 5

**SIMULADO: flota simulada, no son camiones reales; posiciones sintéticas sobre polilínea;
NO verificada en mapa; extremos aproximados.** No hay geometrías de carretera verificadas en el repo.
Sin red, dependencias nuevas, Traccar, scraping ni motor de rutas.

## Trayectoria, reloj y posiciones

`tracking/flota.py::simular_flota` recibe polilínea WGS84 [lon, lat], velocidad
km/h, muestreo en segundos, ruido GPS gaussiano en metros por eje, semilla,
número de camiones, inicio y separación de salidas. Valida coordenadas en la
caja Bolivia [-70,-57] × [-23,-9], longitud positiva y parámetros finitos.
Usa `estimate_utm_crs` como asignación geográfica: longitudes e interpolación
métricas UTM locales, aproximación geodésica, no distancias de carretera.
Mantiene velocidad constante, sin tráfico, paradas ni restricciones vehiculares.
El simulador histórico incluye muestra exacta al terminar la ventana.
La UI calcula directamente solo la última posición por camión, O(n), con
cadencia GPS y llegada exacta; edad_gps_s puede ser mayor que cero. No genera posiciones antes de la salida. Rechaza más de 500000 muestras por llamada para limitar memoria.
El ruido se agrega después de interpolar; puede sacar el GPS fuera de la línea.
`simulado=True`, ID SIM y rótulo acompañan los datos.

Tracking recorre exclusivamente la polilínea de Santa Cruz–Cochabamba en el orden
y orientación de sus tramos. Si no son contiguos, informa el fallo sin inventar conexiones.
La ruta deriva de OpenStreetMap vía Valhalla, NO verificada en mapa; extremos aproximados.
Las alertas incluyen `km_ruta_cruce` acumulado desde el origen y `tramo_afectado`
(según ese primer cruce), además de `km_al_cruce` restante y ETA. El buffer general
se muestra junto a los buffers efectivos por tramo del riesgo histórico.

La hora de referencia por defecto es fin de cobertura (`max(fecha_consulta)`),
no reloj del sistema. Fechas locales Bolivia sin zona. La UI muestra un corte:
ventana de un viaje hasta esa hora y salidas escalonadas uniformemente a lo largo
de ese viaje. Conserva última muestra por camión, fecha GPS y edad en segundos.
No es reproducción automática en vivo. Los controles de tracking no alteran la
clave ni recalculan Monte Carlo. El motor de inventario de Fase 3 sigue intacto.

## Exposición coincidente y latencias

Activo: `inicio <= t AND (abierto OR t < fin)`.
La posición GPS se proyecta sobre la línea; solo se intersecta el tramo restante
con buffers métricos de las coordenadas de episodios activos. Un buffer detrás
del camión no alerta, salvo que todavía incluya su posición proyectada o exista
un cruce posterior. Las coordenadas indican inicio de sección; no el sitio exacto
del bloqueo. En cruces/retrazados de la polilínea la proyección geométrica puede
ser ambigua: no hay map matching ni inferencia del sentido mediante historial.

Una fila por camión/episodio expuesto, con distancia al primer ingreso en km,
ETA en minutos bajo velocidad constante, ID y filas de origen. Severidad:
índice > umbral → alta; de lo contrario bajo umbral; ausente → sin índice.
El índice conserva la fórmula histórica existente. La UI une las asignaciones
con índices por tramo (máximo por episodio en caso de varios candidatos);
fuera de esa ventana/asignación informa sin índice. Un índice no es probabilidad
de bloqueo actual. No se filtran exposiciones por carecer de índice.

**GPS en segundos; datos de bloqueo con horas de retraso:** cron 2 h,
reporte→consulta ~1,1–1,25 h mediana y 7,5–9,5 h P99 según subconjunto.
`fecha_fin` es cota superior del fin real, no hora exacta.
Edad del dato = t − máxima fecha_consulta de toda la fuente, en horas; no es
antigüedad del archivo ni edad individual de cada reporte. La UI pasa esa máxima
explícitamente. Sin consulta conocida se muestra valor ausente.
Un corte retrospectivo usa el snapshot completo: no reconstruye lo que se sabía
entonces; edad negativa significa consulta posterior al corte. Después de
cobertura los abiertos persisten por supuesto y se advierte falta de confirmación.
Sin activos se declara estado vacío; no se fabrican eventos.

La alerta significa **exposición coincidente**, nunca causalidad ni bloqueo
confirmado. No evalúa si el episodio seguirá activo al llegar el camión.

## Duración residual empírica

Para episodio abierto de edad a días, tomar únicamente episodios cerrados,
no censurados, con duración D estrictamente mayor que a. Sobre D−a calcular:
media E[D−a | D>a], mediana y P90 con inversa de CDF empírica (sin interpolación).
Muestra n condicional y n total cerrado; mínimo n configurable (10 inicial).
Si n es menor, salida insuficiente y estimaciones ausentes.

Excluye abiertos y `censurado=True` si ese campo existe. **Sesgo de censura hacia
duraciones cortas**: no es Kaplan–Meier, no corrige selección, no extrapola fuera
del soporte empírico. fecha_fin añade incertidumbre de resolución. La UI usa
la historia completa de las clases seleccionadas del snapshot (nacional, sin
pooling local); no asume representatividad para la sección ni causalidad.
En cortes retrospectivos la referencia usa exclusivamente cerrados con fin < t.
Los episodios inicio <= t < fin se tratan como abiertos a t con edad t−inicio.
La duración final ya es conocida en el snapshot; el residual es el que se habría
estimado en t, sin mirar el futuro. No reconstruye disponibilidad de reportes.

## Alternativas y último punto de decisión

`tracking/desvio.py::cargar_alternativas` lee aparte JSON sin modificar
`geo/routes.py`. Catálogos antiguos funcionan sin cambios. Campo opcional:

```json
{"id": "ruta", "alternativa": {
  "geometria": {"type": "LineString", "coordinates": [[-65,-17],[-64.95,-16.98],[-64.9,-17]]},
  "verificada": false
}}
```

Ejemplo de esquema ficticio. El catálogo del corredor sí contiene una alternativa de ruteo Valhalla, no verificada en mapa.
Debe comenzar sobre la ruta (tolerancia 1 m); si comparte prefijo, el primer
segmento que sale del buffer determina divergencia (tolerancia configurable, defecto 1 m, igual al arranque).
Se proyecta ese punto sobre la principal y se compara con el avance del camión.
Si ya pasó: «la alerta ya no permite desviar». Sin alternativa: «sin alternativa
en catálogo; no se sugiere desvío». No se verifica transitabilidad, riesgo propio,
reconexión ni disponibilidad de la alternativa. Solo se muestran decisiones
geométricas para camiones con exposición; no se ordena un desvío. Si diverge después del primer ingreso en el buffer
detectado, informa que la alternativa no evita la exposición.

## Regla económica de desvío

`tracking/decision.py::recomendar_desvio` es una función pura de apoyo a decisión,
tipo `estimacion_condicional`: no es una pérdida observada ni garantía.
Primero exige alternativa en catálogo, camión antes del último punto de decisión
y geometría que diverja antes del primer cruce y no intersecte el buffer del
episodio. Un fallo devuelve motivo explícito sin recomendación de desvío.
`verificada=false` permite estimar pero rotula «alternativa NO verificada:
revisar en mapa antes de usar». No certifica transitabilidad ni ordena circular.

Con R en días, demanda en t/día, stock en t y costos en USD:

- cobertura_stock_t = stock disponible de la alerta; defecto stock inicial + seguridad original de Params.
- déficit esperado = max(0, demanda diaria × R − stock disponible).
- quiebre evitado = costo de quiebre por t × déficit esperado.
- costo del desvío = costo extra diario × R.
- costo esperado del desvío = p_ex × costo del desvío (solo se paga si existe).
- beneficio neto = p_ex × (1 − p_blq) × quiebre evitado − costo esperado del desvío.

Sugiere DESVIAR únicamente con neto estrictamente positivo y precondiciones
cumplidas. Stock que cubre la interrupción implica no desviar. Se muestran todos
los términos con unidades, media y P90, y tabla de sensibilidad para R media/P90
y p_ex en {0, valor utilizado, 1}. Se eliminan valores repetidos. Se marca
«decisión sensible a R» cuando media y P90 cambian la conclusión económica.
Con stock 0, R=1, p_ex=1 y p_blq=0 coincide con la desigualdad estricta del motor;
la política diaria de Fase 3 permanece intacta.

R procede del residual empírico con n suficiente. Si es insuficiente o el
llamador indica corte retrospectivo no aplicable (`residual_aplicable=False`),
usa R configurable (defecto 1 día) rotulado SUPUESTO de respaldo, también para
P90: no inventa un cuantil. La UI conserva la referencia retrospectiva fin < t
antes descrita; no reconstruye reportes disponibles entonces. Ambos controles
(stock disponible y R de respaldo) están en el formulario de parámetros existente;
su aplicación no recalcula Monte Carlo si sus otros determinantes no cambian.

Campos opcionales de alternativa: `p_ex` en [0,1] y `indice_riesgo` en [0,1].
Sin p_ex usa `Params.p_alternativa_disponible` (prior ≈0,12). Sin índice usa
`Params.p_bloqueo_alternativa`. El mapeo índice→p_blq es identidad, SUPUESTO sin
calibración: el índice histórico no es una probabilidad medida. La procedencia
se expone en `supuestos`; no se usa el índice de la ruta principal como riesgo
propio de la alternativa. Datos inválidos no producen una recomendación.

Demanda, stock, costos y probabilidades son SUPUESTOS. El cálculo supone ausencia
de reposiciones durante R y recuperación total del déficit si el desvío existe
y no se bloquea. No modela capacidad de la alternativa, tiempo extra del trayecto,
ni correlación entre bloqueos. R depende del sesgo de censura y de la historia
seleccionada; la alerta no prueba que el bloqueo persista hasta la llegada.
Los términos por alerta pueden compartir inventario o episodio: no se suman como
pérdidas independientes de flota. La UI presenta texto plano y tablas, sin órdenes
automáticas ni ejecución de Monte Carlo por alerta.

## Extensión futura: Traccar

Sustituir únicamente el proveedor de posiciones por un adaptador autenticado
que normalice ID, hora local, lat/lon y velocidad; `simulado=False` solo para
observaciones reales identificadas como tales. Conservar evaluación pura,
procedencia, timestamps y latencias separadas. Tratar posiciones como datos
sensibles, gestionar credenciales fuera del repo y definir retención/acceso.
Map matching, hora conocida del evento, verificación de carreteras y evaluación
de alternativas requieren trabajo adicional. Esta extensión no está implementada.

Pruebas sin red cubren cálculos manuales, semilla/ruido, ruta restante,
alternativas, estado vacío, rótulos y AppTest. No verifican apariencia en navegador,
deck.gl real, tiles, camiones ni transitabilidad.

La distancia GPS–ruta se valida con umbral configurable (100 m por defecto):
fuera de ruta no genera alerta. En destino tampoco genera alerta; se muestra
«camión en destino». La llegada sintética no recibe ruido; el resto del ruido
se recorta a la caja de Bolivia. Los índices propagan n_insuficiente: alta
(n insuficiente) o sin índice fiable. No implican fiabilidad con n < 30.

La edad del dato no incluye cron de 2 h ni retraso reporte→consulta de
1,1–9,5 h; la UI muestra un orden de magnitud ≈2–3 h típico (cron de 2 h + retraso reporte→consulta 1,1–1,25 h mediana); P99 hasta ~9,5 h.
El corte por defecto conserva segundos exactos de cobertura.
La preparación de episodios y filas se cachea por SHA256 y clase seleccionada;
alternativas por SHA256 de sus JSON. Un fallo de tracking se aísla con mensaje
genérico en texto plano para permitir Escenarios, Replay y Trazas.

### Persistencia y buffer del apoyo a decisión

SUPUESTO: el bloqueo persiste con probabilidad 1 hasta la llegada; R medido en t, no en t+ETA.
Ese es el caso por defecto. `p_persistencia` permite sensibilidad en [0,1]
(defecto 1): multiplica el beneficio esperado, sin reducir el costo del desvío.
No es una probabilidad calibrada. La UI muestra el parámetro en texto plano.

Tracking conserva el buffer general en alertas, mapa y decisión porque usa una
polilínea única; la UI muestra los buffers por tramo y avisa de la divergencia
con el riesgo histórico, que sí respeta cada buffer efectivo del catálogo.
Una alternativa inválida produce un motivo en su fila, conservando el corte.

### Alternativas por exclusión

El catálogo puede añadir `rutas[].alternativas_por_exclusion`, generado con
[`scripts/generar_alternativas_exclusion.py`](../scripts/generar_alternativas_exclusion.py)
a partir de respuestas Valhalla con `exclude_polygons` (procedimiento y límites en
[Valhalla](valhalla.md#alternativas-por-exclusión)). Se conservan exclusivamente las
geometrías del catálogo: no se crean conexiones ni desvíos nuevos durante tracking.

`elegir_alternativa` compara la coordenada del episodio con cada punto `excluye`
en UTM local del episodio (aproximación geodésica en metros). Selecciona la más
cercana a ≤2000 m; en empate gana mayor `n_episodios`, luego el orden del catálogo.
Devuelve alternativa, origen `exclusion`/`general`/`None` y distancia; la general
y la ausencia tienen distancia `None`. Sin coincidencia usa la alternativa general.
Una exclusión inválida se omite con motivo en texto plano, sin descartar las demás
ni la general. Sin el campo nuevo se mantiene el comportamiento anterior.

La selección ocurre por alerta, antes de comprobar divergencia, avance del camión
e intersección con el buffer. Coincidir con el punto caliente no basta para poder
desviar: una carretera que diverge antes del camión produce «la alerta ya no permite
desviar». El rótulo «desvío local» identifica una exclusión cuya longitud fuera de
la principal es menor a la mitad de su longitud total (clasificación descriptiva;
no certifica que evite el buffer). Las otras exclusiones se rotulan «otra carretera».
La general no se generó para evitar ese bloqueo específico y solo sirve antes de salir
en este corredor; la decisión geométrica sigue comprobándose también para catálogos antiguos.

Se muestran `extra_km_vs_principal`, `tiempo_h` del catálogo y tiempo extra calculado
como `tiempo_h − tiempo_base_h` del catálogo, sin sustituir la base por la velocidad
simulada ni por un tiempo configurado por el usuario. Sin metadatos se informa
«sin dato». Son informativos: el costo económico conserva **costo extra diario × R**.
Todo es estimación condicional con supuestos; alternativa derivada de ruteo,
NO verificada y disponibilidad real no verificada.

Límites del catálogo actual: cuadrados de semilado 0,01° (lado ~2 km), solo tres
tramos críticos (t02, t03, t10) y un único par origen/destino. Se usó un extracto
con MD5 distinto del de la principal, aunque al recalcular la principal su geometría
fue idéntica. No son rutas verificadas ni evidencia de transitabilidad. Para t10
(-17.393, -66.063) se selecciona +1,7 km, unos 18,2 km fuera de la principal;
para t02 (-17.319, -63.316), +25,6 km por la otra carretera, que diverge cerca del origen.

## Transporte por eventos: viajes programados

`simular_flota` admite `transporte=TransporteParams(...)`, `episodios`,
`alternativas`, `politica` y `buffer_m` como argumentos opcionales. Sin transporte
conserva el generador anterior. No cambia el motor diario de inventario.

El recorrido se integra hasta salidas, entradas a buffers, bifurcaciones,
inicios/finales de episodios, reevaluaciones y llegada. Un camión dentro de un
buffer activo espera con velocidad cero; el final del bloqueo es exclusivo.
Los abiertos persisten hasta el horizonte. Los camiones comparten episodios;
no hay capacidad vial ni colas entre vehículos. Se usa velocidad constante en
circulación, también sobre alternativas: el tiempo Valhalla es informativo.

Los costos de circulación USD/km y espera USD/h son obligatorios y SUPUESTOS.
La penalización USD/h y el plazo relativo desde salida son opcionales. Se evita
duplicar conductor/vehículo entre las partidas introducidas. El costo acumulado
incluye distancia efectivamente recorrida, espera y retraso acumulado. Los viajes
sin completar conservan estado y costos al cierre; sus costos no incluyen lo que
ocurrirá después del horizonte y deben compararse junto al número de pendientes.

La política `esperar` conserva la principal. `ahorro_estable` toma una alternativa
solo cuando su costo pendiente es estrictamente menor en los escenarios medio y
adverso. Se consideran todos los episodios activos que cruzan cada recorrido;
se descuenta el tiempo hasta alcanzar su zona. Para esperas múltiples se utiliza
la máxima espera residual estimada, aproximación que no modela toda la secuencia
de bloqueos. Las referencias residuales son únicamente cerrados con fin anterior
a la decisión y requieren diez observaciones; sin muestra se usan respaldos
editables. Si P90 empírico < media, el adverso se eleva a la media y se rotula;
no se modifica el cuantil observado. No es optimización probabilística ni garantía.

Las alternativas se deduplican. Se exige geometría simple, origen/destino
coincidentes y prefijo común por vértices dentro de 1 m para cambiar de recorrido
sin teletransporte. Conexiones no utilizables quedan en
`tabla.attrs['alternativas_descartadas']`; no se inventan enlaces. Se elige entre
las candidatas disponibles en la bifurcación. Un camión que la pasó no retorna.
Al esperar se reevalúa cada hora por defecto; no se generan rutas nuevas.

Las muestras añaden `estado`, `ruta_utilizada`, `distancia_recorrida_m`, `espera_h`
y `costo_acumulado_usd`. `distancia_m` es la proyección sobre la principal, no
kilometraje recorrido en una alternativa. Las posiciones lat/lon determinan el
render del modo transporte. El ruido GPS no afecta decisiones ni costos.
`attrs['viajes']` resume costos/estados y `attrs['decisiones']` registra cada
comparación. Se mantiene el límite de 500000 muestras, incluidos eventos.

### API y uso

Los endpoints existentes `/tracking/posiciones` y `/tracking/corte` aceptan el
objeto opcional `transporte` y `politica`. El corte también admite `inicio`,
`escalon_s` y `duracion_s`. Usar idéntica programación, cadencia y configuración
para consultar la misma trayectoria. El corte solo resume resultados hasta su
hora, mientras posiciones entrega resúmenes del horizonte y una comparación de
ambas políticas bajo los mismos viajes. Fechas HTTP con zona; cálculo interno
local Bolivia. Límite HTTP de horizonte explícito: 31 días.

Ejemplo de parámetros SUPUESTOS, sin calibración empresarial:

```json
{
  "transporte": {
    "costo_km_usd": 1.0,
    "costo_espera_usd_h": 10.0,
    "residual_media_h": 24.0,
    "residual_p90_h": 48.0
  },
  "politica": "ahorro_estable",
  "duracion_s": 259200,
  "intervalo_s": 120
}
```

En la web, Tracking muestra un formulario sin costos monetarios predeterminados.
Al aplicarlo reproduce viajes en la ventana anterior a la hora de referencia
seleccionada (por defecto cobertura ABC) y muestra comparación, decisiones y
costos en React. Conserva los controles de flota aplicados y los filtros del
corredor, compartidos por corte y reproducción. El tracking anterior sigue disponible
como modo secundario. La aplicación Streamlit fue retirada; este modo utiliza
exclusivamente React y la API FastAPI.

Este modo es replay retrospectivo de exposición. No reconstruye la disponibilidad
histórica de reportes; su calendario de episodios no equivale a información
operativa en tiempo real. No usa el índice como probabilidad ni calibra
transitabilidad alternativa. No incluye Monte Carlo de transporte ni ajustes KS.

El prefijo por vértices puede adelantar conservadoramente la bifurcación cuando
las geometrías compartidas tienen distinta densificación. La animación conserva
los cambios de estado, ruta y velocidad al remuestrear, incluso si los eventos
obligatorios superan el objetivo visual de 12000 muestras. Interpola lat/lon entre
muestras y puede recortar visualmente curvas; el motor integra sobre
la geometría completa. No se realizó validación visual en navegador de este modo.
