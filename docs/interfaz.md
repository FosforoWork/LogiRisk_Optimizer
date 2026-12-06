# Interfaz (Fase 4)

> **Streamlit fue retirado.** La interfaz es la web React de `web/` (ver
> [ui/web.md](ui/web.md)), servida por la API FastAPI. Este documento conserva
> el contrato de controles y la política de honestidad de la Fase 4; donde dice
> «barra lateral», «pestaña» o «mapa base» léase el control/pantalla equivalente
> de la web. El mapa es offline: no se consultan tiles de red.

Ejecutar desde la raíz: `npm --prefix web run build` (una vez) y
`.venv/bin/uvicorn logirisk.api.main:app --host 127.0.0.1 --port 8000`. No se
consulta la red al arrancar. La descarga se solicita únicamente mediante la
acción de actualizar datos.

## Datos y configuración

- `LOGIRISK_DATA_DIR`: directorio que contiene `data.csv`; defecto `data/snapshots`.
- `LOGIRISK_ROUTES_DIR`: directorio de JSON de catálogo; defecto `config/rutas`.

El estado muestra SHA-256, bytes y cobertura min/max de
`fecha_consulta` y modificación local (no fecha de publicación de ABC).
Actualizar consulta primero el hash remoto: si coincide, informa «al día» sin
bajar el CSV; si difiere, usa la ingesta existente que verifica bytes, SHA y
esquema antes del reemplazo atómico. Un fallo conserva el snapshot anterior.
Sin snapshot o con CSV corrupto, el botón sigue disponible. El SHA se obtiene de bytes sin parsear. Los errores locales se distinguen de fallos de actualización; no se muestran rutas internas. Un CSV con solo cabecera avisa que no hay cobertura.

## Corredor único y geometría

La app abre directamente `scz-cbba` desde `scz_cbba.json` en LOGIRISK_ROUTES_DIR.
Si falta o es inválido, se detiene con la instrucción de generarlo mediante
`scripts/generar_catalogo_valhalla.py`; no ofrece otra selección geográfica.
Advertencia permanente: ruta derivada de OpenStreetMap vía ruteo,
**NO verificada en mapa; extremos aproximados**. El catálogo conserva su bandera.
El mapa colorea cada tramo por índice y muestra n_insuficiente en tooltips;
la línea discontinua indica geometría no verificada. Buffer por tramo prevalece
sobre el general; el mapa no dibuja el buffer de asignación.

## Controles y pestañas

La barra lateral contiene estado de datos y un formulario con
buffer, ventana desde 2021-01-01 (fin exclusivo limitado a cobertura),
segunda amenaza d, umbral del índice, mapa base, todos los campos de `Params`
marcados **SUPUESTO**, semilla, réplicas (1000 iniciales, máximo 20000), bloque y días de replay.
El formulario aplica los cambios al enviarse; no recalcula por cada tecla.
La referencia de desvíos se calcula por moda textual de cada episodio e en toda
la historia (`desde=None`), solo como referencia del prior 0,12. En el oro es
308/2617. No actualiza el parámetro automáticamente ni verifica desvíos reales.

1. **Riesgo histórico (medición)**: mapa, tablas de tramos y corredor, n,
   `n_insuficiente` y alternativas de pooling a ruta; alertas por índice
   estrictamente mayor al umbral. Fórmula explícita con referencia de 7 días.
2. **Escenarios (estimación condicional)**: tres escenarios pareados con costos
   USD, probabilidad de quiebre, días P50/P95, seguridad total recomendada en t,
   interrupción (2−1), ahorro (2−3) y riesgo residual monetario (3−1).
   Ahorro no negativo no está garantizado. Stock: cuantil muestral superior
   95% del déficit pico adicional al stock inicial, no garantía futura.
3. **Replay**: exposición histórica de la ventana de mayor número de días
   bloqueados de la selección, empate más reciente; comparación empresarial
   condicional separada. Tabla propia de costo_usd, dias_quiebre y deficit_pico_t: trayectoria única determinista, no una esperanza. Muestra reinicio y sesgo; la alternativa del escenario 3 usa sorteos con semilla fija 0, no disponibilidad observada. El ahorro depende de ese sorteo.
4. **Trazas**: selector de quiebre del replay, pares evento/tramo, déficit y
   costo supuestos, episodios con fechas y todas las columnas de origen.
   Sin evento activo se informa la ausencia, sin atribuir uno anterior.
5. **Metodología y limitaciones**: definición, resolución y límites de cada capa.

Los costos y unidades se repiten en atribución múltiple: para sumar, deduplicar
por `id_quiebre`. Exposición coincidente no prueba causalidad ni permite separar
contribuciones simultáneas. El costo de la traza es venta perdida; los resultados
agregados también incluyen mantenimiento/desvíos.

## Ventana, amenazas, caché y límites

La fusión de episodios usa toda la historia antes de seleccionar intersecciones
con la ventana; evita perder cortes iniciados antes del límite. e y d se fusionan
por separado; IDs d se desplazan sobre el máximo e para evitar colisiones.
Los vínculos conservan las coordenadas originales, incluso longitudes positivas
corregidas por el ETL. Las fechas son locales de Bolivia sin conversión UTC.

La ventana efectiva recorta inicio a la primera fecha de consulta normalizada y
fin a la última consulta; se informa la cobertura usada y cualquier recorte.
La caché de estado usa ruta, mtime_ns y tamaño; calcula SHA sin parsear.
Las cachés tienen máximo 8 entradas. CSV y episodios de historia completa se comparten mediante cachés por SHA-256,
incluida la referencia textual de desvíos y tracking. La clave explícita de estimación
incluye SHA, inicio/fin efectivos, amenaza d, catálogo, ruta, buffer,
Params, réplicas, bloque, semilla y ventana del replay. Los argumentos grandes
se excluyen del hash; todos sus determinantes están en esa clave. Monte Carlo
se ejecuta sin trazas (max_replicas_traza=0); las trazas visibles son del replay.
Texto externo se presenta plano o escapado, también en selectores.

Sin episodios se avisa; sin días bloqueados no se simula ni se ejecuta replay.
Bloque/replay más largos que la historia requieren ajustar el formulario.
Los banners separan siempre datos ABC hasta su cobertura de empresa sintética.
Una fila no es un episodio. `fecha_fin` es cota superior con resolución ~2 h;
abiertos tienen fin provisional; el residual empírico se muestra aparte en Tracking. La coordenada
es el inicio de sección, y el subregistro es desconocido.

El motor de inventario no modela GPS real, rutas alternativas reales, capacidades viales,
duración residual ni combustible; tampoco incluye pedidos previos al día cero, backorders ni
valor terminal del inventario. El bootstrap circular puede cortar episodios
y unir extremos del calendario. Ninguna pérdida simulada es observada.

Las pruebas Python (adaptadores, API, oráculo congelado en `tests/oraculo/`) y
las de Vitest en `web/` no verifican apariencia ni interacción gráfica real;
estas requieren revisión visual separada. Las pruebas no acceden a red.

## Fase 5: Tracking (simulado)

Sexta pestaña **Tracking (simulado)**, independiente del Monte Carlo, disponible
aun sin días bloqueados en la ventana histórica. Banner permanente SIMULADO:
«flota simulada, no son camiones reales; posiciones sintéticas sobre polilínea; NO verificada en mapa».
GPS en segundos vs. bloqueo en horas (cron 2 h; mediana 1,1–1,25 h y P99
7,5–9,5 h reporte→consulta); fecha_fin es cota superior.

Controles propios: n camiones, velocidad, ruido gaussiano por eje, intervalo,
semilla, fecha/hora de referencia (ahora = fin de cobertura), mínimo n residual. Mapa sin base y tablas de posiciones,
alertas de exposición coincidente, ETA, edad del dato, residual con n y filas
originales. Sin activos se muestra estado vacío. Texto externo plano, incluido
el catálogo y la trazabilidad. Alternativas solo si están declaradas en JSON;
se informa si ya pasó el punto de decisión. No se recomienda transitabilidad.

Tracking/residual aquí son un corte separado: las exclusiones de GPS y residual
arriba siguen aplicando al motor de inventario y sus estimaciones. No hay GPS
real ni modificación de la política de Fases 1–3. Diseño, convenciones, sesgo de
censura y extensión futura Traccar en [tracking.md](tracking.md).

Tracking simulado: corte con segundos de cobertura, última muestra GPS por camión,
residual retrospectivo sin fines futuros en la referencia y alertas con
n_insuficiente. Piso de latencia de datos ≈1–2 h, separado de edad_dato_h.
Incluye apoyo económico por alerta como estimación condicional SUPUESTO, con stock disponible, R de respaldo, términos auditables y sensibilidad media/P90. No es una pérdida observada ni garantía; no es una orden automática. Fórmula y límites en [tracking.md](tracking.md).

## Logística del corredor

Perfil longitudinal: orden del catálogo, km acumulados por longitud de los segmentos
de la polilínea proyectada a UTM local; n, frecuencia anual, P90, días bloqueados,
índice y n_insuficiente. Se resalta el primer máximo del índice como tramo crítico.
Estacionalidad: meses 1–12, n de episodios únicos con intersección en cada mes y
días calendario de la unión de bloqueos sobre toda la ventana. Un episodio que
cruza meses cuenta en ambos; n mensual no es aditivo y puede ser pequeño.
Tiempo base: `rutas[].tiempo_base_h` opcional; defecto 6,07 h documentado para
Valhalla, camión supuesto. `LOGIRISK_TIEMPO_BASE_H` permite configurarlo.
La exposición histórica por salida es la fracción de días con al menos un episodio
sobre el corredor; tabla por tramo, no aditiva. No estima demora total ni persistencia
hasta llegada; no es una predicción. El tiempo base es estimación; la fracción es medición.
Alertas de tracking incluyen km del primer cruce desde el origen y tramo en ese km,
además de distancia restante al cruce y ETA con velocidad supuesta.
