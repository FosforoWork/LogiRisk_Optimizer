# Simulación y replay (Fase 3)

## Medición histórica

`serie_diaria(episodios, asignaciones, catalogo, ruta_id, desde, hasta)` devuelve
un DataFrame con índice diario local de Bolivia sin zona y columnas booleanas
por tramo. Ventana `[desde, hasta)`, igual que `risk.metrics`: un día está
bloqueado si lo toca un intervalo de duración positiva. El fin a medianoche
excluye ese día. Se conservan todos los candidatos geográficos y se deduplican
los pares episodio/tramo; la ambigüedad sigue siendo exposición posible.
La ruta es una serie: `serie.any(axis=1)`.

La unión de intervalos evita contar dos veces un día. Los episodios abiertos
conservan el fin provisional del ETL; no se estima su duración restante.
`serie.attrs` conserva `episodios_activos` (día → IDs), `eventos_por_tramo`
(día → tramo → IDs), `duraciones_h` ((día, episodio) → horas de intersección)
y `ruta_id`. Al guardar/recargar la serie hay que conservar estos metadatos.
Si hay días bloqueados, replay exige `episodios_activos` y `eventos_por_tramo`
completos. También simular al solicitar trazas o usar disponibilidad alternativa
en escenario 3; si faltan, lanza ValueError. Sin trazas ni desvíos se permite
una serie sintética sin attrs.

## Estimación condicional

Los costos y quiebres son resultados de una empresa sintética, nunca pérdidas
observadas. TODOS los valores empresariales por defecto de `Params` son
**SUPUESTOS editables**: demanda 1 t/día, stock inicial 7 t, seguridad original
0 t y mitigada 7 t, L=7 días, horizonte 365 días, quiebre 100 USD/t,
mantenimiento 0.5 USD/(t·día), alternativa 10 USD/día, alternativa deshabilitada.
No se calibraron estos valores con una empresa.

Disponibilidad alternativa 0.12: **SUPUESTO**, prior derivado de la proporción de episodios que declaran desvío (308/2617 ~ 11,8 % en los datos de la ABC; apreciación declarativa, no verificada).
Riesgo propio 0: **SUPUESTO**, alternativa declarada libre de bloqueos.
No representa una ruta alternativa real ni una geometría verificada.

### Política diaria

Día cero: inventario inicial más seguridad. Despachos de demanda_diaria × L
toneladas en días 0, L, 2L… con llegada programada L días después.
No hay pedidos en tránsito anteriores al día cero. Al comienzo de cada día:

1. Se añaden los pedidos que deberían llegar a la cola retenida.
2. Si la ruta está libre llegan todos los pedidos vencidos acumulados.
3. En escenario mitigado, con alternativa habilitada, ruta bloqueada y pedidos
   pendientes, se intenta desviar si la alternativa está disponible y
   `costo_extra_alternativa < costo_quiebre * demanda_diaria`.
4. Un intento disponible paga el extra diario una sola vez por todos los
   pedidos, incluso si el riesgo propio bloquea la alternativa. Si está libre,
   llegan todos los pedidos retenidos. Sin disponibilidad no se cobra. Se paga cada día bloqueado con pedido
   pendiente aunque el stock alcance (regla literal del spec); la duración
   residual esperada aún no está implementada.
5. Se atiende demanda hasta agotar stock. Faltante se pierde sin backorder.
   Se cobra quiebre por toneladas faltantes y mantenimiento por saldo al cierre.

La seguridad sólo añade inventario inicial: no cambia el tamaño de reposición.
Al final del horizonte no se valoran inventario terminal ni pedidos pendientes.
Mayor seguridad puede aumentar mantenimiento; la mitigación no garantiza ahorro.

### Bootstrap y escenarios

`simular(params, serie, escenario, n_replicas=1000, longitud_bloque=14, seed=0,
q=.95, max_replicas_traza=50)` devuelve `(resultados, trazas)`.
Los escenarios son 1 base sin cortes con seguridad original, 2 histórico con
seguridad original sin desvíos, 3 histórico con seguridad mitigada y desvíos
si se habilitan. Para compararlos llamar con la misma serie, semilla, longitud,
número de réplicas y horizonte: los índices históricos serán idénticos.

Bootstrap de bloques CIRCULAR conjunto: inicios uniformes entre todos los días
históricos, para darles el mismo peso; todas las columnas viajan juntas. Se concatenan
bloques y se trunca el último al horizonte. La longitud no puede superar la
historia (longitud máxima = historia). El envolvente une el último día con
el primero: introduce una discontinuidad del calendario. Preserva persistencia dentro del bloque
y simultaneidad entre tramos, pero puede cortar episodios en las uniones.
Los resultados dependen de la ventana histórica y longitud elegidas.

Se usa `numpy.random.default_rng(seed)`. Después de muestrear bloques se generan
un uniforme por (réplica, episodio histórico) para disponibilidad. Un día
bloqueado permite desvío sólo si TODOS los episodios activos de la ruta
tienen u < p; u == p no permite desvío. Se mantiene entre días del mismo
episodio, incluso si reaparece en otro bloque. Los escenarios 2 y 3 comparten
uniformes con el mismo seed y argumentos. La fracción disponible de cortes
largos sigue siendo aproximadamente p, sin crecer por intentos diarios.
El riesgo propio de la alternativa sigue siendo diario (réplica/día histórico). Distintas
réplicas tienen realizaciones independientes. El motor itera días, vectoriza
réplicas con NumPy y no itera réplicas para calcular inventario.

Resultados: costo esperado y P95 en USD, probabilidad de al menos un quiebre,
días de quiebre P50/P95, stock recomendado en toneladas y tabla `replicas`. Incluye `supuestos` (dict de los Params usados) y
`tipo="estimacion_condicional"`. Los costos de mantener y la seguridad son
supuestos; `ahorro_mitigacion_usd >= 0` NO es un resultado garantizado.
Déficit pico de cada réplica:

`max(0, max_d(demanda acumulada hasta d - arribos acumulados hasta d - stock inicial))`.

Los arribos siguen el escenario, pero el cálculo excluye cualquier seguridad
configurada. Es la seguridad TOTAL adicional mínima para evitar todas las
ventas perdidas dentro del horizonte, no sólo el peor faltante diario.
La recomendación es cuantil empírico superior (`interpolation='higher'`), con
cobertura MUESTRAL de al menos q de réplicas sin venta perdida en todo el
horizonte, no nivel de servicio por día. En escenario 3 corresponde a
`stock_seguridad_mitigado_t`. Crece con el horizonte; con q=1 es el máximo
muestral. No es una garantía fuera de la muestra. Días de quiebre y
probabilidad usan faltantes > 1e-9 t para evitar ruido flotante.

`comparar(base, historico, mitigado)` resta costos esperados: interrupción=2−1,
ahorro=2−3, riesgo residual=3−1. Este último es diferencia monetaria, no
probabilidad. La base puede tener quiebres por stock insuficiente.

### Trazabilidad y límites de atribución

`trazas['quiebres']` contiene exactamente:
`id_quiebre, escenario, id_replica, dia, id_evento, tramo, duracion_h,
unidades_faltantes, costo, atribucion_multiple, dia_historico`.
`dia` es un entero de día simulado 0..h-1, tanto en bootstrap como en replay.
`dia_historico` es la fecha real del día histórico muestreado en ambos modos.
`trazas['dias_historicos']` mapea réplica y posición de día simulado a día fuente.
Se guardan ambas tablas sólo para las primeras `max_replicas_traza` réplicas;
las métricas usan todas las réplicas.

Se emite una fila por par episodio/tramo activo del día histórico, con
`id_evento=id_episodio`. `duracion_h` son horas de intersección del episodio con
ese día histórico recortado a la ventana de exposición, no duración del quiebre. Si hay varios pares,
`atribucion_multiple=True`: las unidades y costo de quiebre se REPITEN y deben
deduplicarse por `id_quiebre` para sumar. El costo de la fila sólo incluye la
venta perdida; el costo total del resultado incluye mantenimiento y desvíos.
No se puede separar la contribución causal de episodios simultáneos. La
exposición del día tampoco demuestra que haya causado el quiebre: éste puede
provenir de inventario inicial insuficiente o persistir después del corte.
Sin episodios activos se conserva una fila con evento/tramo nulos; no se
inventa un evento anterior como causa. No sumar las filas como costos causales.

### Replay

`replay(params, serie, episodios, vinculos, ventana_dias=90)` devuelve
`(resultados, trazas)` para los tres escenarios sobre días históricos reales,
sin bootstrap. Elige la ventana de exactamente `ventana_dias` consecutivos con
más días bloqueados de la ruta; en empate elige la más reciente. Rechaza
historias más cortas. El horizonte de Params no reemplaza esta longitud.

`resultados['ventana']` incluye desde inclusivo, hasta exclusivo y días
bloqueados, rotulada `tipo="medicion_historica"`; `escenarios` contiene los tres resúmenes y `comparacion` sus restas.
Reinicia inventario y despachos al inicio de la ventana. Alternativas usan
uniformes con semilla fija 0: es un replay determinista de supuestos, no
medición de disponibilidad. Usa el mismo criterio por episodio sobre la
historia completa. Las trazas tienen `id_replica=None`, día simulado entero
y `dia_historico` real. Tanto el resultado como los escenarios incluyen
`supuestos` y `tipo="estimacion_condicional"`. El resultado añade `nota`:
"peor ventana de exposición con inventario reiniciado al inicio (sin pipeline previo); sesgo: optimista en los primeros L días, peor caso por selección".
`trazas['origenes']` une los quiebres con todas las filas de `vinculos` usando
id_evento/id_episodio y conserva las columnas de origen. Esta unión también
multiplica filas: deduplicar por id_quiebre para sumar pérdidas. La tabla
`episodios` suministrada permite recuperar además intervalo y demás atributos.

Incluye UI y tracking simulado con duración residual; no incluye rutas alternativas reales ni GPS real. La actualización de datos requiere red explícita.
