# Contrato de API para el frontend React

Contrato del transporte local implementado en `src/logirisk/api/`; véase §7 para su alcance. Prefijo `/api/v1`; único corredor del producto: `scz-cbba`. La migración conserva las seis pestañas y sus límites científicos.

## 1. Principios y procedencia

La API delgada solo valida, coordina llamadas existentes, serializa y cachea. No recalcula fórmulas en React ni añade lógica de riesgo, inventario, residual o decisión. Las funciones hoy bajo `ui/` son adaptadores puros reutilizables: no requieren reescribir sus cálculos. El motor de inventario y el apoyo económico del tracking siguen separados.

**Convención NUEVO: identifica las propuestas originales de transporte; §7 documenta su implementación.** Las marcas NUEVO conservan la procedencia del diseño de endpoints, sobres, esquemas, paginación, códigos HTTP y límites de transporte. No son columnas que ya devuelvan los módulos de dominio. Se identifican además las ampliaciones que requerirían tocar un adaptador existente. El estado vigente se detalla en §7.

Cada respuesta, incluidos vacíos y errores, lleva `sha256` (hexadecimal sin prefijo, o null si no existe snapshot; también null en `/metodologia` y `/simulacion/parametros`, que no leen el CSV), `cobertura: {desde,hasta}` de min/max `fecha_consulta` y `advertencias: string[]`. La cobertura no se confunde con la ventana efectiva de cálculo ni con la fecha de modificación del archivo. Para resultados dependientes del catálogo se añade `sha256_catalogo`, huella determinista de los nombres y hashes de todos sus JSON, NUEVO en transporte.

Todo número de datos tiene unidad y `tipo` en un esquema por columna; no se envuelven individualmente coordenadas GeoJSON, IDs o cada celda. `esquema` describe también esos números: unidades `identificador`, `conteo`, `grado`, `índice de día`, `byte`, `adimensional`, `día`, `h`, `s`, `min`, `m`, `km`, `km/h`, `t`, `t/día`, `USD`, `USD/t`, `USD/(t·día)`, `USD/día`, `episodios/año`. `tipo` solo admite `medicion_historica | estimacion_condicional | simulado`. Identificadores y metadatos heredan el tipo del registro; no se presentan como magnitudes científicas. Los valores de configuración son estimación condicional con rótulo SUPUESTO. La geometría derivada de ruteo se rotula estimación condicional, nunca carretera medida/verificada. La posición sintética es simulado; el costo del tracking es estimacion_condicional; la exposición y su índice son medicion_historica. Un mismo objeto puede tener columnas de distintos tipos.

Advertencias obligatorias según contexto:

- `SUPUESTO: todos los parámetros de empresa son sintéticos. Las pérdidas simuladas no son pérdidas observadas.`
- `SIMULADO: flota simulada, no son camiones reales; posiciones sintéticas sobre polilínea`.
- `ruta NO verificada en mapa; extremos aproximados` cuando `verificada=false`.
- `exposición coincidente, no bloqueo confirmado`; coordenada = inicio de sección, no ubicación exacta del bloqueo.
- `fecha_fin es cota superior; abiertos usan fin provisional; resolución aproximada 2 h; subregistro desconocido`.
- Ventana recortada, n insuficiente, sesgo del residual, corte retrospectivo/posterior a cobertura y ausencia de alternativas, cuando correspondan.

Ejemplo de sobre (ilustrativo, no resultado calculado; el hash de ceros es un marcador válido de formato):

```json
{
  "sha256": "0000000000000000000000000000000000000000000000000000000000000000",
  "cobertura": {"desde": "2021-01-01T00:00:00-04:00", "hasta": "2026-12-05T12:00:00-04:00"},
  "advertencias": ["exposición coincidente, no bloqueo confirmado"],
  "esquema": {"n_episodios": {"json": "integer", "unidad": "conteo", "tipo": "medicion_historica"}},
  "datos": {"n_episodios": 0}
}
```

En los ejemplos siguientes se muestra `datos`; siempre se aplica ese sobre y los esquemas de esta sección y las tablas posteriores. Los ejemplos numéricos son ilustrativos salvo metadatos expresamente atribuidos al catálogo leído. `json` es el tipo JSON, distinto del `tipo` epistemológico. Cadenas y booleanos también se documentan; los null conservan el esquema de su columna.

## 2. Endpoints

### Reglas comunes, selección y errores

GET no recibe cuerpo. POST recibe exclusivamente `application/json`, campos declarados y tipos estrictos: no convertir strings a números, ni bool a entero; números finitos. Las solicitudes analíticas incluyen `sha256` esperado; si cambió el snapshot, responder 409 y refrescar estado. NUEVO: control de consistencia de transporte; una respuesta no mezcla versiones.

Selección `S`: `ruta_id: string = "scz-cbba"` (cualquier otra, 404), `desde: datetime = "2021-01-01T00:00:00-04:00"`, `hasta: datetime` (defecto siguiente medianoche local a cobertura), `incluir_d: boolean = false`, `buffer_m: number = 1000, mínimo 10`, `umbral: number = 0.3, [0,1]`. Para GET son query parameters. Se reproduce `app.py`: inicio efectivo = máximo del solicitado y primera consulta normalizada; fin efectivo = mínimo del solicitado y última consulta. Intervalo `[desde,hasta)`; si no tiene longitud positiva, 422. Se devuelven solicitud y `ventana_efectiva`, NUEVO de transporte. El recorte del inicio a medianoche es el comportamiento actual, no una afirmación de observación desde esa hora. El aviso por recorte conserva la condición de la app (diferencia de al menos un día, excepto el fin predeterminado).

Errores comunes, con sobre y `error: {codigo:string,mensaje:string}` NUEVO de transporte:

| HTTP | Código | Cuándo |
|---|---|---|
| 404 | `SNAPSHOT_AUSENTE`, `RUTA_NO_EXISTE`, `EPISODIO_NO_EXISTE`, `QUIEBRE_NO_EXISTE` | Recurso inexistente; un listado vacío devuelve 200 |
| 409 | `SNAPSHOT_CAMBIO`, `SOLO_LECTURA`, `ACTUALIZACION_EN_CURSO` | Inconsistencia o operación no permitida |
| 413 | `ENTRADA_EXCESIVA`, `RESPUESTA_EXCESIVA` | Presupuesto de transporte excedido |
| 422 | `PARAMETROS_INVALIDOS`, `VENTANA_INVALIDA`, `HISTORIA_INSUFICIENTE` | Tipos/rangos, bloque o replay mayor que historia |
| 429 | `COMPUTO_OCUPADO` | Cola de cómputo llena |
| 502 | `ACTUALIZACION_FALLIDA` | Red/integridad/esquema remoto; snapshot anterior conservado |
| 503 | `SNAPSHOT_INVALIDO`, `CATALOGO_INVALIDO`, `CALCULO_NO_DISPONIBLE` | Fallo local genérico, aislando tracking de simulación |

Ejemplo de error: `{"error":{"codigo":"PARAMETROS_INVALIDOS","mensaje":"No se pudo procesar la selección."}}` más sobre, sin texto externo ni rutas. No propagar `str(exc)`; tampoco las respuestas de validación por defecto con el cuerpo original sin sanitizar. Los HTTP son decisiones nuevas, no errores ya implementados.

### Estado, cobertura y actualización

| Método y ruta | Parámetros / cuerpo | Funciones y respuesta |
|---|---|---|
| `GET /estado` | Ninguno | `directorios`, `estado_snapshot`, `snapshot_referencia`, `cargar_snapshot`; disponibilidad y cobertura, incluso sin CSV o con CSV vacío |
| `POST /datos/actualizar` | `{}` | Primero `snapshot_referencia`, luego `source.hash_remoto`, `comparar_hash`; si cambia, `source.actualizar`; vuelve a calcular estado |

`estado_snapshot` produce `ruta, sha256, bytes, modificacion`: **no exponer `ruta`**. Cobertura viene del CSV, no de esa función. Propuesta de datos de estado:

```json
{"disponible":true,"legible":true,"solo_lectura":false,"bytes":123456,"modificacion":"2026-12-05T12:01:00-04:00","referencia_desvio":0.117692,"fuente":"ABC vía transitabilidad-bolivia","estado":"disponible"}
```

`disponible, legible, solo_lectura, estado, fuente, referencia_desvio` son NUEVO de transporte: mapean existencia/lectura, `snapshot_referencia` y `fraccion_desvio(df,e,v)` sobre historia completa **solo e**, no una estimación de disponibilidad real. `bytes`: integer/byte/medicion_historica; `referencia_desvio`: number/adimensional/medicion_historica. `modificacion`: string datetime del sistema de archivos, no fecha ABC. Las banderas son boolean; `estado, fuente`: string. Sin snapshot: sha y cobertura null, bytes/modificación null; estado 200 para permitir recuperar desde la pantalla. CSV vacío: legible true, cobertura null y aviso.

Actualización, ejemplo de éxito:

```json
{"estado":"al día","hash_remoto":"sha256:0000000000000000000000000000000000000000000000000000000000000000","descargado":false,"snapshot_conservado":true,"solo_lectura":false}
```

`estado` usa `comparar_hash`: `al día | hay cambios | sin red`; tras reemplazo se comunica `actualizado` (NUEVO). Hash remoto string nullable; banderas boolean, nuevas en transporte. Igualdad normaliza prefijo y mayúsculas; no descarga CSV si coincide. `actualizar` vuelve a consultar datapackage, valida tamaño declarado, SHA-256 y `leer(temp)` antes de `os.replace`; un fallo conserva bytes anteriores, no promete un archivo de backup adicional. Fallo 502 devuelve estado local y `snapshot_conservado=true` solo si había uno; remoto null si no pudo obtenerse. Recurso bajo componente `golden` absoluto o resuelto: 409 SOLO_LECTURA **antes de red**, incluida la llamada directa al endpoint. La protección actual vive en la UI, no en `source.actualizar`: trasladarla es obligatorio. Ningún GET consulta red. La operación remota solo existe tras acción explícita del usuario; no se ejecutó al redactar este documento.

### Corredor, métricas y geometría

`GET /corredor` recibe S. Coordina `cargar_corredor`, `episodios_ventana`, `filas_origen`, `asignar_episodios`, `calcular_metricas`, `serie_diaria`, `perfil_longitudinal`, `estacionalidad`, `tiempo_viaje`, `alertas`. Respuesta: `ruta`, `perfil`, `tramos`, `rutas`, `pooling`, `estacionalidad`, `viaje`, `alertas_tramos`, `alertas_rutas`, `asignaciones`. Nombres de contenedores NUEVO de transporte; columnas conservadas.

```json
{
  "ruta":{"id":"scz-cbba","nombre":"Santa Cruz – Cochabamba","verificada":false,"fuente_geometria":"OpenStreetMap vía ruteo Valhalla"},
  "perfil":[{"id_tramo":"scz-cbba-t01","km_inicio":0.0,"km_fin":50.0,"critico":false,"n_episodios":0,"frecuencia_anual":0.0,"duracion_media_dias":0.0,"p90_dias":0.0,"dias_bloqueados":0,"fraccion_dias_bloqueados":0.0,"n_abiertos":0,"n_insuficiente":true,"indice":0.0}],
  "tramos":[],"rutas":[],"pooling":[],"asignaciones":[],"alertas_tramos":[],"alertas_rutas":[],
  "estacionalidad":[{"mes":1,"n":0,"dias_bloqueados":0,"dias_observados":31,"n_anios_observados":1,"fraccion_dias_expuestos":0.0}],
  "viaje":{"horas_base":6.070236944444444,"fuente":"Valhalla, camión supuesto","error":null,"longitud_km":473.7,"probabilidad":0.0,"por_tramo":[]}
}
```

Ejemplo abreviado de formas, no respuesta completa: en ejecución los diez tramos y doce meses están presentes. El esquema de métricas es:

| Columnas reales | JSON / unidad / tipo |
|---|---|
| `id_tramo`, `id_ruta` | string / identificador / medicion_historica |
| `n_episodios`, `n_abiertos`, `dias_bloqueados`, `n_tramo` | integer / conteo (días en `dias_bloqueados`) / medicion_historica |
| `frecuencia_anual` | number / episodios/año / medicion_historica |
| `duracion_media_dias`, `p90_dias` | number / día / medicion_historica |
| `fraccion_dias_bloqueados`, `indice` | number / adimensional / medicion_historica |
| `n_insuficiente`, `critico` | boolean; crítico = primer máximo positivo del perfil |
| `km_inicio`, `km_fin` | number / km / estimacion_condicional, procedencia polilínea UTM local |
| `mes`, `n`, `dias_observados`, `n_anios_observados` | integer / mes del año, conteo, día, conteo respectivamente / medicion_historica |
| `fraccion_dias_expuestos` | number nullable / adimensional / medicion_historica |

`metricas_tabla` solo renombra `n_episodios` a `n` para presentación. La API mantiene `n_episodios`; React muestra etiqueta **n**, sin inventar una segunda medida. `pooling` añade `n_tramo` y `id_ruta` a las mismas métricas; ofrece todas las rutas de un tramo con n < 30. Índice = fracción de días × min(1,P90/7 días). Frecuencia anual usa 365.25 días; duraciones recortadas a la ventana, P90 interpolado por pandas. Sin episodios hay ceros y n insuficiente, no garantía de seguridad. Todos los candidatos cuentan como exposición posible, sin sumar días de tramos para obtener ruta.

Asignación: `id_episodio` integer/identificador; `id_tramo` string; `distancia_m` number/m; `n_candidatos` integer/conteo; `ambiguo` boolean; medicion_historica bajo supuesto de buffer. Orden episodio, distancia, ID. Buffer de catálogo prevalece; catálogo actual no declara buffers por tramo. Alertas: índice **estrictamente >** umbral; no eliminar n_insuficiente.

Viaje: `horas_base` number/h/estimacion_condicional; fuente string, error string nullable; `longitud_km` number nullable/km/estimacion_condicional, procedencia Valhalla `trip.summary.length`, distinta de longitud UTM del perfil. `probabilidad` number/adimensional/medicion_historica es fracción de días calendario, **no probabilidad de interrupción de un viaje**. `por_tramo` contiene `id_tramo,n_episodios,fraccion_dias_bloqueados`. Tiempo: catálogo → defecto 6.07 h si falta; entorno `LOGIRISK_TIEMPO_BASE_H` válido prevalece. El control local de horas (mínimo 0.01) puede cambiar la presentación sin recalcular riesgo ni velocidad de tracking; React identifica fuente usuario. No cambiar probabilidades por ese control. NUEVO en transporte: `procedencia_longitud` textual para distinguir ambas longitudes; el adaptador ya entrega `fuente` para horas.

`GET /corredor/geometria` recibe `uso: mapa | 3d = mapa`, `tolerancia_m: number = 10 para mapa, 2 para 3d`, [0,50], `sha256_catalogo` opcional esperado. Devuelve FeatureCollection GeoJSON de tramos y metadatos de simplificación; 404 ruta, 422 tolerancia, 503 catálogo, 413 exceso. No recibe geometría ni rutas de archivo del cliente.

```json
{"geojson":{"type":"FeatureCollection","features":[{"type":"Feature","id":"scz-cbba-t01","properties":{"id_tramo":"scz-cbba-t01","nombre":"Ejemplo de forma","verificada":false},"geometry":{"type":"LineString","coordinates":[[-63.18,-17.78],[-63.181,-17.781]]}}]},"uso":"mapa","tolerancia_m":10.0,"puntos_originales":6688,"puntos_simplificados":null,"longitud_original_km":null,"longitud_simplificada_km":null,"delta_longitud_km":null}
```

Coordenadas ficticias para mostrar el tipo, no sustituyen el catálogo. GeoJSON y metadatos son **NUEVO: requiere cambio en el futuro módulo de transporte geográfico**; no los producen `construir_mapa` ni `mapa_tracking` (devuelven Deck). Coordenadas number/grado/estimacion_condicional, conteos integer/conteo, longitudes number/km y tolerancia number/m del mismo tipo; null aquí significa no medido en esta redacción. En ejecución esos metadatos son obligatorios y numéricos. No hay elevaciones en el código ni catálogo: 3D solo puede representar esta línea 2D en una escena; altura de terreno **NUEVO: requiere cambio en geo y fuente de elevación** si se desea.

### Episodios y filas originales

- `GET /episodios`: S, `limit: integer = 200 (1..1000)`, `offset: integer = 0 (>=0)`; selecciona intersecciones `fin > desde AND inicio < hasta` tras fusión completa. No recorta los intervalos de la tabla de episodios.
- `GET /episodios/activos`: `t: datetime` requerido, `incluir_d=false`, paginación anterior; `episodios_activos` sobre historia completa, independiente de ventana de métricas. Activo: inicio <= t y (abierto o t < fin). Después de cobertura, abiertos persistidos por supuesto.
- `GET /episodios/{id_episodio}/origenes`: `sha256` requerido, `incluir_d=false`, paginación; `filas_origen` tras vínculos de `episodios_ventana`. 404 si ID no pertenece a esa versión/clase.

Respuesta de listado:

```json
{"filas":[{"id_episodio":1,"latitud":-17.319,"longitud":-63.316,"inicio":"2024-08-01T10:00:00-04:00","fin":"2024-08-02T12:00:00-04:00","abierto":false,"n_filas":2,"duracion_d":1.083333333333,"clase":"e"}],"limit":200,"offset":0,"hay_mas":false}
```

`filas, limit, offset, hay_mas` NUEVO de transporte. IDs integer; lat/long number/grado; duración number/día; n_filas integer/conteo; todos medicion_historica. inicio/fin string datetime; abierto boolean; clase string e/d. Cero coordenadas se excluye, longitud se corrige a `-abs`, fin se eleva al reporte si era anterior, abiertos usan máxima consulta. Fusión por coordenada y separaciones <=24 h, clases separadas. No filtrar por inicio antes de fusionar.

Origen, ejemplo mínimo de columnas conocidas (se conservan todas las originales del CSV leído):

```json
{"filas":[{"id_episodio":1,"fecha_reporte":"2024-08-01T10:00:00-04:00","fecha_consulta":"2024-08-01T12:00:00-04:00","fecha_fin":null,"latitud":-17.319,"longitud":-63.316,"estado":"e - ejemplo","sección":"Texto externo","evento":"Texto externo","alternativa_de_circulación_o_desvios":"Texto externo"}],"limit":200,"offset":0,"hay_mas":false}
```

Claves naturales del join: fecha_reporte, latitud, longitud original; no se pierde el signo original de fuente. `fecha_fin` nullable; textos string nullable; todas las columnas adicionales llevan esquema según CSV, sin inventar nombres. El join puede multiplicar filas, no asumir un ID de fila inexistente. Errores comunes 404/409/422/503; vacío 200.

### Parámetros de empresa y simulación

`GET /simulacion/parametros`, sin cuerpo: metadatos extraídos de `Params` y controles actuales, NUEVO de transporte. Ejemplo `{"parametros":[{"nombre":"demanda_diaria_t","default":1.0,"json":"number","unidad":"t/día","tipo":"estimacion_condicional","rotulo":"SUPUESTO","minimo":0.0,"maximo":null}]}`. La respuesta real contiene **todos**:

| Campo real de Params | Default | JSON | Unidad | Rango válido actual |
|---|---:|---|---|---|
| demanda_diaria_t | 1.0 | number | t/día | finito >=0 |
| stock_inicial_t | 7.0 | number | t | finito >=0 |
| stock_seguridad_t | 0.0 | number | t | finito >=0 |
| lead_time_dias | 7 | integer | día | >=1 |
| horizonte_dias | 365 | integer | día | >=1 |
| costo_quiebre_usd_por_t | 100.0 | number | USD/t | finito >=0 |
| costo_mantener_usd_por_t_dia | 0.5 | number | USD/(t·día) | finito >=0 |
| costo_extra_alternativa_usd_por_dia | 10.0 | number | USD/día | finito >=0 |
| p_alternativa_disponible | 0.12 | number | adimensional | [0,1] |
| p_bloqueo_alternativa | 0.0 | number | adimensional | [0,1] |
| stock_seguridad_mitigado_t | 7.0 | number | t | finito >=0 |
| usar_alternativa | false | boolean | no aplica | true/false estrictos |

Todos: tipo estimacion_condicional y SUPUESTO. Máximo null significa **sin máximo en app/Params**, no capacidad ilimitada del servicio. Prior 0.12 no se sustituye por referencia textual; bloqueo alternativo 0 no es observación de camino libre.

`POST /simulaciones`: cuerpo con S, `sha256`, `params` (objeto anterior; omitidos usan defaults), `n_replicas: integer=1000 [1,20000]`, `longitud_bloque: integer=14 >=1 y <= días de serie`, `seed: integer=0 >=0`, `dias_replay: integer=90 >=1 y <= días de serie`. `q=.95`, `max_replicas_traza=0` son fijos para paridad; no exponer el default 50 de `simular` como si la app lo usara. Cuerpo ilustrativo:

```json
{"sha256":"0000000000000000000000000000000000000000000000000000000000000000","ruta_id":"scz-cbba","desde":"2021-01-01T00:00:00-04:00","hasta":"2026-12-06T00:00:00-04:00","incluir_d":false,"buffer_m":1000.0,"umbral":0.3,"params":{},"n_replicas":1000,"longitud_bloque":14,"seed":0,"dias_replay":90}
```

Coordina `simular(params,serie,i,n_replicas,longitud_bloque,seed,max_replicas_traza=0)` para i=1,2,3, luego `comparar` y `replay(params,serie,e,origenes,dias_replay)`, como `estimar` en app.py. Misma semilla y argumentos para bloques pareados. Respuesta 200:

```json
{"resultado_id":"opaco","estado":"calculado","escenarios":{"1":{"costo_esperado_usd":100.0,"costo_p95_usd":100.0,"probabilidad_quiebre":0.0,"dias_quiebre_p50":0.0,"dias_quiebre_p95":0.0,"stock_seguridad_recomendado_t":0.0,"q_stock":0.95,"tipo":"estimacion_condicional","supuestos":{}}},"comparacion":{"costo_interrupcion_usd":20.0,"ahorro_mitigacion_usd":5.0,"riesgo_residual_usd":15.0}}
```

Se muestran una clave y supuestos vacíos solo por brevedad: respuesta real contiene `1,2,3` y Params completos. `resultado_id` y estado NUEVO de transporte, identifican caché por argumentos canónicos y versión de cálculo, no trabajo persistente. Nombres visibles: Base sin interrupciones / Histórico sin mitigación / Histórico con mitigación. Escenario 3 cambia seguridad e intenta alternativa solo si habilitada; la base también puede quebrar por insuficiencia inicial.

Esquema resumen: costos number/USD; probabilidades y q number/adimensional; días P50/P95 number/día; stock number/t; tipo estimacion_condicional. Comparación number/USD: interrupción=2−1; ahorro=2−3; residual=3−1, puede ser negativo, no probabilidad. Stock recomendado = cuantil superior 95% del déficit pico, **seguridad TOTAL adicional al stock inicial**, no incremento sobre la seguridad configurada ni garantía futura.

Sin días bloqueados, 200 `{"resultado_id":null,"estado":"sin_dias_bloqueados","escenarios":{},"comparacion":null}` con aviso; no ejecutar simulación ni replay, como app. Otras fallas: comunes, especialmente 422 historia insuficiente y 429 ocupado.

`GET /simulaciones/{resultado_id}/replicas`: `escenario: integer (1|2|3)` requerido y paginación. `replicas` del resumen tiene `costo_usd` number/USD, `dias_quiebre` integer/día, `unidades_faltantes` number/t, `deficit_pico_t` number/t, todo estimacion_condicional. Ejemplo `{"filas":[{"costo_usd":100.0,"dias_quiebre":1,"unidades_faltantes":1.0,"deficit_pico_t":2.0}],"limit":200,"offset":0,"hay_mas":false}`. No inventar columna id_replica en esa tabla: el índice de fila ordenado es la réplica, NUEVO de transporte si se decide exponerlo. 404 resultado inexistente/expirado, 409 snapshot incompatible.

`GET /simulaciones/{resultado_id}/replay`, sin cuerpo: conserva `replay` y trazas cacheados. Ejemplo de datos:

```json
{"ventana":{"tipo":"medicion_historica","desde":"2024-08-01T00:00:00-04:00","hasta":"2024-10-30T00:00:00-04:00","dias_bloqueados":15},"escenarios":{"1":{"costo_esperado_usd":100.0,"replicas":[{"costo_usd":100.0,"dias_quiebre":0,"unidades_faltantes":0.0,"deficit_pico_t":0.0}]}},"comparacion":{"costo_interrupcion_usd":20.0,"ahorro_mitigacion_usd":5.0,"riesgo_residual_usd":15.0},"nota":"peor ventana de exposición con inventario reiniciado al inicio (sin pipeline previo); sesgo: optimista en los primeros L días, peor caso por selección"}
```

Forma abreviada: devuelve resúmenes completos de los tres escenarios, supuestos y tipo del resultado. Exactamente una réplica por escenario; React usa `costo_usd,dias_quiebre,deficit_pico_t` de esa fila, como `replay_tabla`. No presentar costo_esperado del replay como esperanza: trayectoria única determinista, mayor número de días bloqueados, empate ventana más reciente; reinicia inventario y despachos sin pipeline previo. Longitud exacta dias_replay, independiente del horizonte Params. Alternativa sorteada con semilla fija 0, no observada.

`GET /simulaciones/{resultado_id}/replay/diario`: `escenario: integer (1|2|3)` requerido, `limit` 1..1000 (200 por defecto) y `offset`. Trayectoria diaria única del replay del escenario pedido, ordenada por `dia`; 404 resultado desconocido, 422 `escenario` ausente o fuera de rango. Es un endpoint nuevo sobre `trazas['diario']`: no cambia `/replay` ni ninguna cifra, y el motor solo añadió el arreglo booleano `desvios`. Datos: `escenario`, `inventario_inicial_t` (number/t: stock inicial más seguridad, la mitigada solo en el escenario 3), `notas` (lista de límites de lectura en español), `total`, `limit`, `offset`, `hay_mas` y `diario`, con las filas:

| Campo | Tipo/unidad | Rótulo |
|---|---|---|
| `escenario`, `dia` | integer, identificador / índice de día | estimacion_condicional |
| `dia_historico` | fecha Bolivia | medicion_historica |
| `bloqueado_historico` | boolean | medicion_historica (exposición coincidente, no bloqueo confirmado) |
| `bloqueo_aplicado` | boolean; falso en el escenario 1, que ignora los bloqueos | estimacion_condicional |
| `uso_alternativa` | boolean: día en que el escenario 3 paga el desvío | estimacion_condicional |
| `pedido_liberado_t` | number/t: demanda × lead time en días `d>0` con `d%L==0` | estimacion_condicional |
| `arribo_t` | number/t: llega el primer día libre y acumula pedidos retenidos | estimacion_condicional |
| `pendiente_t` | number/t: pedidos liberados sin llegar al cierre del día | estimacion_condicional |
| `inventario_t` | number/t: saldo al cierre del día | estimacion_condicional |
| `faltante_t` | number/t: venta perdida, sin backorder | estimacion_condicional |
| `costo_quiebre_usd`, `costo_mantener_usd`, `costo_alternativa_usd`, `costo_usd` | number/USD (el total es el del motor) | estimacion_condicional |

Invariantes verificadas por tests: la suma de `costo_usd` y de `faltante_t` es la de la única réplica del resumen del replay; los días con `faltante_t>0` son los `dia` de `trazas.quiebres`; el saldo cierra cada día (`inventario[d] = inventario[d-1] + arribo - demanda + faltante`). La clave de caché de la simulación pasó a `api-v1.1` porque el resultado cacheado ahora incluye `diario`.

`GET /simulaciones/{resultado_id}/trazas`: paginación, `id_quiebre: string` opcional. Sin filtro devuelve `quiebres`; con filtro entrega la cadena de `cadena_causal(q,id,e,origenes)`: `quiebre,eventos,filas,limites`. También `GET /simulaciones/{resultado_id}/trazas/origenes` pagina la tabla real `trazas['origenes']` que produce el join de replay. Son endpoints nuevos sobre salidas existentes, 404 resultado/quiebre desconocido. Ejemplo de fila:

```json
{"quiebres":[{"id_quiebre":"2:0:8","escenario":2,"id_replica":null,"dia":8,"id_evento":1,"tramo":"scz-cbba-t02","duracion_h":2.0,"unidades_faltantes":1.0,"costo":100.0,"atribucion_multiple":false,"dia_historico":"2024-08-09T00:00:00-04:00"}],"origenes":[],"limites":"Exposición coincidente, no causalidad demostrada."}
```

Columnas exactas de `COLUMNAS_QUIEBRES`: las once del ejemplo. IDs/escenario/día son identificadores/índice de día; id_evento integer nullable = id_episodio; tramo string nullable; dia_historico fecha real, duracion_h number nullable/h de intersección histórica; estos campos de procedencia son medicion_historica. unidades_faltantes number/t, costo number/USD de venta perdida, día y escenario del modelo estimacion_condicional; id_replica null en replay. atribucion_multiple boolean. No sumar por fila: deduplicar **id_quiebre**, costos y faltantes se repiten por cada par evento/tramo. La cadena contiene episodios y filas originales, no demuestra causalidad ni separa eventos simultáneos. Sin evento activo conserva nulls; no inventa causa previa. `LIMITES` completo debe acompañar la cadena. Las trazas Monte Carlo y `dias_historicos` existen en simular pero no se generan para paridad actual.

### Tracking simulado, corte y animación

`POST /tracking/corte` recibe S para índices históricos y `sha256`, `params`, más:

| Campo API → argumento real | Default UI | Tipo, unidad, rango actual |
|---|---|---|
| `t` → t | fin exacto de cobertura | datetime con zona, no reloj vivo |
| `n_camiones` | 3 | integer/conteo [1,50] |
| `velocidad_kmh` | 60.0 | number/km/h [1,150] |
| `ruido_m` | 10.0 | number/m [0,1000], gaussiano por eje UTM |
| `intervalo_s` | 30 | integer/s [1,3600] |
| `seed` | 0 | integer/semilla >=0 |
| `minimo_n` | 10 | integer/conteo >=1 |
| `stock_disponible_t` | stock_inicial_t + stock_seguridad_t | number/t >=0, SUPUESTO |
| `r_respaldo_d` | 1.0 | number/día >=0, SUPUESTO |
| `p_persistencia` | 1.0 | number/adimensional [0,1], SUPUESTO |

Parámetros cinemáticos tipo simulado; apoyo económico estimacion_condicional. No confundir defaults UI de ruido 10 con default 0 de `corte_tracking`. Índices se unen desde asignaciones de S con `t[['id_tramo','indice','n_insuficiente']]`; `evaluar_alerta` toma máximo por episodio, no exige superar umbral para mostrar exposición. Historia activa y residual se prepara completa, no recortada a S.

Cuerpo ejemplo: `{"sha256":"0000000000000000000000000000000000000000000000000000000000000000","t":"2024-08-01T12:00:00-04:00","params":{},"n_camiones":3,"velocidad_kmh":60.0,"ruido_m":10.0,"intervalo_s":30,"seed":0,"minimo_n":10,"stock_disponible_t":7.0,"r_respaldo_d":1.0,"p_persistencia":1.0}`; S omitido usa defaults.

Coordina `trayectoria_catalogo`, `corte_tracking`, `cargar_alternativas`, `recomendacion_tracking`. Ejemplo abreviado:

```json
{"posiciones":[{"id_camion":"SIM-002","t":"2024-08-01T11:59:50-04:00","distancia_m":1000.0,"velocidad_kmh":60.0,"simulado":true,"rotulo":"SIMULADO","lon":-63.2,"lat":-17.7,"estado":"en ruta","edad_gps_s":10.0}],"activos":[],"alertas":[{"id_camion":"SIM-002","id_episodio":1,"severidad":"sin índice fiable","n_insuficiente":true,"indice":0.2,"km_al_cruce":2.0,"km_ruta_cruce":3.0,"eta_min":2.0,"edad_dato_h":-1.0,"fecha_consulta_max":"2024-08-01T13:00:00-04:00","filas_origen":[],"tipo":"simulado","simulado":true,"rotulo":"SIMULADO","edad_dato_declarada":"t − fecha_consulta máxima de la fuente (horas)","residual_estado":"insuficiente","residual_esperado_d":null,"residual_mediana_d":null,"residual_p90_d":null,"residual_n":2,"residual_n_cerrados":10,"tramo_primer_cruce":"scz-cbba-t01"}],"recomendaciones":[]}
```

`activos` usa esquema de episodios; en una respuesta real debe incluir los episodios de las alertas. Posiciones: distancia_m number/m, velocidad number/km/h, lon/lat number/grado, edad_gps_s number/s, todo simulado; id_camion string estable SIM-001 etc.; t datetime última muestra, no necesariamente hora del corte; estado string en ruta/fuera de ruta/camión en destino. Alertas conservan todas las columnas reales de `evaluar_alerta` y las agregadas por `corte_tracking`. km number/km, eta number/min de tipo simulado; índice medicion_historica nullable; edad_dato_h number nullable/h y consulta string nullable medicion_historica. Residuales number nullable/día/estimacion_condicional y conteos integer/conteo/medicion_historica (el DataFrame puede promoverlos a float; serializar como int si íntegros). `tramo_primer_cruce` string: puede contener dos IDs separados por coma en límite, no cambiar a ID único arbitrario.

**NUEVO: requiere cambio en el transporte de tracking**: el dominio usa `tipo='exposición coincidente'`, incompatible con enum global; al serializar se normaliza a simulado para el registro de alerta y se conserva esa semántica en advertencias. No modificar silenciosamente el dominio. El esquema por columna distingue la medición histórica del encuentro sintético.

Distancia al primer ingreso en el buffer restante; `km_ruta_cruce` desde origen. `tramo_primer_cruce` puede diferir del asignado por proximidad. El tracking usa buffer general en alertas, mapa y decisión; riesgo histórico respeta buffers de tramo. No usar geometría simplificada para estos cálculos. Fuera de ruta >100 m o en destino no alerta. El primer camión llega exactamente sin ruido; los demás tienen cadencia GPS y ruido recortado a la caja Bolivia.

Edad del dato = t − máxima consulta de **toda la fuente**, no edad de cada reporte ni del archivo; puede ser negativa en retrospectiva. No incluye cron 2 h ni reporte→consulta (1.1–1.25 h mediana, P99 hasta aproximadamente 9.5 h según documentación). Conservar aviso de latencia de la UI sin convertirlo en garantía. Después de cobertura persistir abiertos solo con aviso; retrospectiva no reconstruye disponibilidad de reportes. Referencia residual solo cerrados con fin < t, historia nacional de las clases seleccionadas; sobrevivientes D > edad. Media, mediana y P90 empíricos inversos de CDF; insuficiente si n < minimo_n. No Kaplan–Meier, sesgo hacia duraciones cortas, no extrapola.

`recomendaciones` es NUEVO contenedor por `id_camion,id_episodio` con la salida de `recomendar_desvio`. Conserva **todos** sus campos posibles: `recomendacion,motivo,terminos,terminos_p90,supuestos,tipo,advertencia,sensibilidad,origen_alternativa,distancia_exclusion_m,errores_exclusion,detalle_alternativa,datos_alternativa,punto_decision,residual,fuente_R,decision_sensible_a_R`. Los campos que la función no emite por retorno temprano se normalizan a null (objetos) o array vacío, con esquema documentado; no inventar términos si una precondición falla.

Ejemplo de términos completos, producido conceptualmente con R=1, stock=0 y p_ex=1 (ilustrativo):

```json
{"p_persistencia":1.0,"R_d":1.0,"p_ex":1.0,"p_blq":0.0,"demanda_diaria_t":1.0,"demanda_acumulada_t":1.0,"cobertura_stock_t":0.0,"deficit_esperado_t":1.0,"costo_quiebre_usd_por_t":100.0,"costo_extra_alternativa_usd_por_dia":10.0,"quiebre_evitado_usd":100.0,"costo_desvio_usd":10.0,"quiebre_evitado_esperado_usd":100.0,"costo_desvio_esperado_usd":10.0,"beneficio_neto_usd":90.0,"desviar":true}
```

Todos numéricos number/estimacion_condicional: probabilidades adimensional, R día, demanda_diaria_t **t/día pese al nombre**, demanda/stock/déficit t, costos según sufijos; desviar boolean. `terminos_p90` y cada fila de sensibilidad tienen exactamente el mismo esquema. Sensibilidad R media/P90 × p_ex {0,usado,1}, sin duplicados. Beneficio = p_ex × (1−p_blq) × quiebre × p_persistencia; costo esperado = p_ex × costo extra diario × R; recomendar solo neto >0 con precondiciones cumplidas. No sumar recomendaciones de flota: comparten inventario/episodios. El flag Params.usar_alternativa no actúa como interruptor de esta función económica; controla el motor diario.

Alternativa elegida: `elegir_alternativa` devuelve objeto, origen exclusion/general/null y distancia nullable/m. Proximidad <=2000 m; empate mayor excluye.n_episodios y después orden de catálogo. Comprueba divergencia, avance y buffer; no confirma disponibilidad. `punto_decision` real contiene estado string, punto [lon,lat] number/grado, km_decision number/km, verificada boolean, regla string, y error boolean opcional. `datos_alternativa`: extra_km_vs_principal number nullable/km, tiempo_h y tiempo_extra_h number nullable/h; diferencia contra tiempo_base_h del catálogo, sin mezclar control de horas de UI. Tiempo y km informativos, no cambian costo diario × R.

**NUEVO: requiere cambio en `src/logirisk/ui/tracking.py` o en el futuro transporte de tracking** para adjuntar `alternativa_elegida` estructurada: `recomendar_desvio` hoy no devuelve el objeto completo elegido. Reutilizar `elegir_alternativa`, no duplicar selección. Exponer solo sus claves reales `nombre,verificada,fuente_geometria,geometria` y opcionales `tramo,excluye,longitud_km,tiempo_h,extra_km_vs_principal,fuera_de_ruta_km,p_ex,indice_riesgo`; ausentes null. `excluye` conserva lat/lon/semilado_grados/n_episodios/nota del catálogo con unidades grado/conteo. Ejemplo `{"origen_alternativa":"general","distancia_exclusion_m":null,"alternativa_elegida":{"nombre":"Santa Cruz – Cochabamba · alternativa 2 (ruteo)","verificada":false,"tiempo_h":null}}` abreviado; geometría se sirve simplificada por las reglas de §3. La general actual no tiene longitud ni tiempo; no inventarlos. Exclusiones actuales son seis, t02/t03/t10, todas no verificadas. p_ex cae a Params, p_blq a indice_riesgo por identidad SUPUESTO sin calibrar, o Params si ausente. Sin residual suficiente usa R respaldo, no fabrica cuantil.

`POST /tracking/posiciones`: animación sobre **viaje fijo**, no reconsultar corte a cada frame. Cuerpo: `sha256,ruta_id` y parámetros de `simular_flota(polilinea,velocidad_kmh=60,intervalo_s=30,ruido_m=0,n_camiones=3,seed=0,inicio='2026-01-01',escalon_s=60,duracion_s=None)`. Defaults de transporte alineados a UI: ruido_m=10; inicio por defecto cobertura (como instante de salida, rotulado expresamente distinto del corte), resto defaults de esa firma. `escalon_s` number/s >=0; duracion_s number nullable/s >=0. Resto rangos de flota de la tabla. Devuelve `filas` paginables con las columnas de simular_flota: id_camion,t,simulado,velocidad_kmh,distancia_m,rotulo,lat,lon; ejemplo misma fila de posiciones **sin estado ni edad_gps_s**. La llegada exacta está incluida. No prometer correspondencia muestra a muestra con `ultimas_posiciones`: tiene otra ventana/escalonamiento y consumo de RNG.

**NUEVO: requiere cambio en el futuro transporte de tracking** para este endpoint y su paginación; las muestras ya las produce `simular_flota`. Si se requieren alertas sobre esos frames persistentes, **NUEVO: requiere cambio en `src/logirisk/ui/tracking.py`**: hoy corte_tracking genera sus propias posiciones; hace falta un adaptador que coordine evaluar_alerta sobre muestras sin regenerar flota ni cambiar fórmulas. Esa capacidad no está implementada. Errores de tracking: 422 parámetros/muestras inválidas, 413 presupuesto, 503 fallo genérico aislado; vacío 200, sin inventar alertas.

### Metodología y límites

`GET /metodologia`, sin cuerpo. Sirve texto plano en JSON centralizado, no HTML/markdown externo. Propuesta `{"secciones":[{"id":"atribucion","titulo":"Límites de atribución","texto":"Exposición coincidente, no causalidad demostrada."}],"banner_tracking":"SIMULADO","regla_desvio":"texto de REGLA","sesgo_residual":"texto de SESGO"}` (ejemplo abreviado).

**NUEVO: requiere cambio en un futuro módulo de presentación compartida** para extraer el bloque literal de metodología hoy incrustado en app.py y captions, sin duplicarlos en React. Reutilizar completos `ui.resultados.LIMITES`, `ui.tracking.BANNER`, `tracking.flota.ROTULO`, `tracking.residual.SESGO`, `tracking.desvio.REGLA`; el bloque actual explica e/d, fusión 24 h, locales Bolivia, resolución/cota superior, empresa sintética, bootstrap circular y exclusiones del motor. Servir además advertencias/captions de la tabla §6 como textos identificados. No afirmar que exista hoy un catálogo central de textos. Error 503 si no se puede cargar configuración; estado independiente del cálculo.

## 3. Serialización y tamaño

NUEVO: reglas a implementar en transporte, no cambios científicos:

- NaN/NaT/pd.NA e infinitos no representables → null; jamás JSON no estándar NaN. Rechazar infinitos de entrada. Enteros numpy → int, floats numpy → number, boolean numpy → boolean. No transformar IDs nulos a cero. Esquema incluye nullabilidad, unidades y tipo incluso para tablas vacías.
- Fechas públicas ISO-8601 con `-04:00`, zona declarada `America/La_Paz` (GMT-4). Internamente los módulos exigen timestamps locales **sin zona**: convertir entrada a esa zona y retirar tz; al salir localizar, no tratar valores naive como UTC. Rechazar entrada sin zona. `modificacion` usa datetime.fromtimestamp en zona del proceso: transporte debe obtener instante de mtime y convertir expresamente; no suponer que el servidor usa Bolivia. Día histórico serializado a medianoche local. No modificar semántica de fin exclusivo.
- `id_episodio` es determinista para mismo snapshot e historia completa, no ID global entre snapshots: clave pública compuesta `(sha256,clase,id_episodio)`; d usa offset sobre máximo e completo. Una actualización puede renumerar o fusionar episodios. `id_tramo` es ID global de catálogo, no índice de fila/nombre de sección. `id_quiebre` solo único dentro de resultado; clave `(resultado_id,id_quiebre)`. La estabilidad entre snapshots requeriría NUEVO cambio en ETL y política de identidad; no se promete.
- Orden: ruta.tramos para perfil/geometría; meses 1..12; métricas ID; episodios id_episodio; asignaciones episodio/distancia/ID; escenarios 1/2/3; tracking t/id_camion para animación, camión/km_al_cruce/id_episodio para alertas; trazas escenario/día/id_quiebre/id_evento/tramo. Orígenes: id_episodio/fecha_reporte/latitud/longitud y desempate canónico de columnas restantes; conservar duplicados reales. Paginación sobre ese orden y snapshot fijo, nunca sobre orden incidental de un join.
- No redondear cálculos ni comparar umbrales sobre valores redondeados. JSON conserva precisión de float64. React: USD 2 decimales, t 3, km 3 (longitud informativa 1), horas 2, porcentajes 2; coordenadas hasta 6 decimales solo para etiquetas. No redondear geometría antes de cálculos o simplificación; IDs/conteos enteros sin decimales. Los días P50/P95 pueden ser fraccionarios, no truncarlos.
- Propuesta nueva de límites: cuerpo <=64 KiB; respuesta JSON sin comprimir <=5 MiB; tablas paginadas default 200, máximo 1000 filas; pedir siguientes páginas cuando haya más, nunca truncar silenciosamente. `hay_mas` y offsets son metadatos nuevos con esquema integer/conteo/medicion_historica (o tipo de tabla). Si una fila individual supera presupuesto, 413 sin devolver fragmento de texto. Geometría separada de tablas, no repetir alternativas completas por alerta: referencia de transporte al catálogo elegido y recuperación paginada/separada si supera tamaño. Preservar todos los orígenes mediante páginas.
- La principal tiene **6 688 puntos concatenados sin repetir uniones**; los diez tramos suman 6 697 contando sus extremos compartidos. Simplificación propuesta Douglas–Peucker por tramo en UTM local, tolerancia en **metros**; conservar ambos extremos y orientación, después volver a WGS84. No simplificar en grados. Mapa default 10 m, 3D 2 m, rango [0,50], 0 entrega original. Alternativas aplican mismas reglas; la general tiene 13 923 puntos. No incrementar tolerancia automáticamente para caber: 413 y pedir tolerancia mayor explícita.
- Exponer puntos originales/simplificados, longitud UTM original/simplificada y delta en km (`simplificada - original`) por tramo y total. No confundir 473.7 km de Valhalla con suma UTM. La tolerancia limita desplazamiento geométrico, **no garantiza error relativo de longitud**: longitud suele disminuir y no se fija un porcentaje ficticio. Perfil, km de alertas, ETA, asignación y divergencia se calculan siempre en original; render simplificado no debe recalcularlos. La aproximación UTM (~0.1% según UI) es distinta del error de simplificación. No se midieron aquí deltas por tolerancia.

## 4. Rendimiento y concurrencia

Fusión completa de episodios e/d con DuckDB, recuperación de filas originales, asignación geográfica, métricas/serie y Monte Carlo son trabajo costoso. `serie_diaria` además valida mediante calcular_metricas. Monte Carlo vectoriza réplicas, itera días; la referencia solicitada de ~0.3 s no es un SLA ni un benchmark verificado aquí. Depende de réplicas, horizonte, historia, memoria y máquina. No ejecutar Monte Carlo por alerta ni por frame de animación.

Replicar el patrón de app.py sin depender de Streamlit: cachés acotadas inicialmente a ocho entradas por nivel, más presupuesto de memoria por definir. Estado rápido usa archivo configurado + mtime_ns + tamaño; hash para identidad y parseo, no solo mtime. Lectura CSV por sha256; historia por sha256 + incluir_d; origenes por esos mismos determinantes; catálogo y alternativas por nombres de JSON ordenados + sus SHA-256. Selección por sha256 + huella catálogo + ruta_id + ventana efectiva + incluir_d + buffer. Umbral afecta solo filtros/alertas; puede agregarse a clave de representación sin recalcular riesgo. Perfil/estacionalidad dependen de selección.

Simulación/replay: sha256 + huella catálogo + ruta + ventana efectiva + incluir_d + buffer + Params completos + n_replicas + longitud_bloque + seed + dias_replay + q fijo + política de trazas + versión del cálculo. Claves JSON canónicas, no repr de objetos grandes. Geometría: huella catálogo + uso + tolerancia + versión serializador. Tracking: sha256 + huella catálogo + clases + selección usada para índices + t + todos los controles de flota/residual/economía + Params; stock/R no invalidan Monte Carlo. Animación incorpora inicio/escalon/duración y semilla. Metodología por versión de textos. Resultado opaco expira con caché: 404 explícito, recalcular mediante POST; no prometer persistencia ni trabajos asíncronos ya existentes.

NUEVO de transporte: cómputo síncrono de pandas/DuckDB/GeoPandas/NumPy y descarga urllib fuera del bucle de eventos (worker/thread o proceso acotado). No crear un número ilimitado de tareas con cada solicitud. Propuesta inicial: una simulación activa, cola máxima dos; exceso 429. Estado y metodología siguen respondiendo; tracking puede fallar aislado. Un mutex serializa actualización; peticiones analíticas leen bytes/versiones inmutables durante el cálculo, aun con reemplazo atómico. Deduplícar solicitudes de misma clave. Publicar nueva caché solo después de validación completa.

Límites reales actuales: réplicas 1..20000; bloque/replay >=1 y no mayor que historia; seed >=0; fechas de control desde entre 1900-01-01 y 2100-01-01 (la app no impone ese rango al control hasta); buffer >=10 sin máximo; horas >=0.01; Params según tabla; flota según tabla; simular_flota rechaza estimación de >500000 muestras. `ultimas_posiciones` es O(n_camiones); no genera esas 500000 muestras para un corte.

No atribuir máximos inexistentes al código: horizonte, bloque, replay, seed, demanda/costos y buffers carecen de ciertos topes absolutos en app. **NUEVO: requiere cambio en transporte** para endurecer recursos: propuesta horizonte <=3660 días, buffer <=10000 m, seed <=2^32−1, mínimo_n <=100000 y presupuesto n_replicas × horizonte <=8000000 celdas por escenario; 422 para rangos y 413 para presupuesto. Bloque/replay siempre <=historia. Animación <=500000 muestras calculadas y paginadas, respetando tamaño por respuesta. Estos topes nuevos requieren revisión con memoria/benchmark antes de producción; no son hallazgos del código. No publicar soporte irrestricto de 20000 × 3660. Límites de espera y memoria de workers quedan abiertos en §7.

## 5. Seguridad

Servicio exclusivamente en `127.0.0.1`; no `0.0.0.0`, red LAN ni exposición pública. CORS allowlist de orígenes exactos de React configurados por servidor, sin comodín, métodos GET/POST/OPTIONS y headers mínimos (Content-Type); sin credenciales por defecto. Validar Origin también en operaciones mutantes: CORS por sí solo no autentica clientes locales. POST JSON estricto; no aceptar formularios ni URLs de descarga arbitrarias. Despliegue multiusuario/autenticación está fuera de este contrato local.

Directorios de datos/catálogos solo por configuración del servidor `LOGIRISK_DATA_DIR`/`LOGIRISK_ROUTES_DIR`. Ningún endpoint acepta path, filename, URL, glob, patrón SQL LIKE, coordenadas de ruta suministradas por cliente ni parámetros de opener. e/d son opciones cerradas, SQL del ETL ya usa parámetros. `ruta_id`/`resultado_id` se resuelven en catálogos/caché, nunca concatenados como rutas. Fuente remota fija en source.py. La detección de snapshot de referencia considera resolve para enlaces; no depende de una bandera del cliente.

Validar campos extra prohibidos, finitud, longitudes de IDs y límites anteriores. Errores genéricos sin rutas absolutas, stacktrace, contenido de CSV/catálogo ni texto remoto. `estado_snapshot.ruta` se descarta. Los logs internos no forman parte de respuestas. No revelar configuración de entorno.

Texto de fuente (`sección`, evento, estado, nombres, desvíos, fuente_geometria) se entrega como **texto plano** dentro de JSON; React usa nodos de texto, jamás innerHTML/dangerouslySetInnerHTML ni renderer HTML/markdown. También aplica a tooltips, selectores, tablas, advertencias derivadas de catálogo y filas de origen. JSON escapado no autoriza interpretarlo como HTML. Textos propios de metodología también se sirven como texto, sin necesidad de renderizar markdown.

## 6. Paridad Streamlit → React

Tabla de elementos visibles en `app.py`; grupos de tablas/captions comparten fila cuando usan la misma fuente. Los textos centralizados citados son NUEVO de presentación (§2). No borrar Streamlit hasta comprobar cada fila con estados normal, vacío y error; esta redacción no certifica esa comprobación.

| Elemento actual | Pantalla/control React | Endpoint/campo o regla |
|---|---|---|
| Título LogiRisk Optimizer; aviso global empresa sintética | Cabecera persistente | /metodologia + advertencias de todo resultado |
| Fuente ABC, cadencia 2 h, fecha_fin cota superior | Estado lateral | /estado.fuente; /metodologia |
| snapshot de referencia solo lectura; botón Actualizar | Estado y acción deshabilitada | /estado.solo_lectura; POST /datos/actualizar |
| al día, actualizado, snapshot anterior conservado | Resultado de actualización | estado/hash_remoto/descargado/snapshot_conservado y error 502 |
| Sin snapshot, CSV ilegible, sin filas/cobertura | Estados de arranque | /estado disponible/legible/cobertura/advertencias |
| Error catálogo con instrucción de generar archivo | Estado de corredor | /corredor 503 CATALOGO_INVALIDO + texto propio /metodologia, sin ruta absoluta |
| Ruta y fuente geometría; ruta no verificada; datos hasta | Cabecera corredor | /corredor.ruta; sobre cobertura y advertencias |
| Diccionario estado: SHA, bytes, modificación, desde/hasta | Panel de procedencia | /estado + sobre; nunca ruta interna |
| Buffer general y caption prevalencia por tramo | Formulario aplicado | S.buffer_m; perfil/geometría; /metodologia |
| Desde, hasta exclusivo, d, umbral | Formulario aplicado | S; ventana_efectiva; incluir_d; umbral |
| Mostrar mapa base (requiere internet) | Toggle visual local, apagado | Sin endpoint de dominio; tiles solo opt-in del frontend |
| Parámetros de empresa, cada label SUPUESTO | Formulario empresa | /simulacion/parametros; POST /simulaciones.params |
| Referencia declarada de desvío, prior no actualizado | Caption empresa | /estado.referencia_desvio + /metodologia |
| Stock tracking, R respaldo | Controles apoyo | POST /tracking/corte.stock_disponible_t,r_respaldo_d |
| Semilla, réplicas, bloque, replay; Aplicar parámetros | Formulario y submit | POST /simulaciones; conservar borrador hasta Aplicar, no cálculo por tecla |
| Ventana inválida/recortada, cobertura efectiva | Avisos selección | 422 o ventana_efectiva y advertencias |
| Pestaña Riesgo histórico (medición), subtítulo exposición posible | Pantalla histórica | /corredor y /metodologia |
| Perfil longitudinal, tabla resaltada y gráfico índice | Perfil | /corredor.perfil: km_inicio/km_fin/critico/indice y métricas |
| Caption km UTM ~0.1% | Perfil | /metodologia, procedencia_longitud |
| Estacionalidad tabla y barras fracción y n | Estacionalidad | /corredor.estacionalidad; n único activo mensual no aditivo |
| Tiempo base y exposición; control horas, fuente, error | Viaje | /corredor.viaje; override de presentación local |
| Longitud catálogo Valhalla; fracción de días y tabla por tramo | Viaje | viaje.longitud_km/probabilidad/por_tramo |
| Caption episodio 2h cuenta día entero; no persistencia/demora/probabilidad de viaje | Viaje | /metodologia; no multiplicar por horas |
| Sin episodios en ventana | Histórico vacío | /episodios y asignaciones vacías |
| Mapa puntos reales inicio de sección; líneas por índice, n insuficiente, discontinuas | Mapa histórico | /episodios + /corredor.asignaciones/métricas + /corredor/geometria |
| Caption fecha_fin, abiertos provisionales, cobertura | Mapa histórico | sobre y /metodologia |
| Caption puntos, verde→rojo, buffer no dibujado | Leyenda mapa | índice/n_insuficiente/verificada + /metodologia |
| Tablas Tramos, Corredor, Pooling a ruta n<30 | Tablas riesgo | /corredor.tramos/rutas/pooling; mostrar n desde n_episodios |
| Alertas tramos/rutas con conteo y suma n insuficiente; tablas | Alertas índice | /corredor.alertas_tramos/alertas_rutas; conteos de arrays, no nueva métrica |
| Caption fórmula índice y cero no garantiza seguridad | Histórico | /metodologia |
| Pestaña Escenarios, warning USD/t/SUPUESTO | Escenarios | POST /simulaciones + advertencias |
| Tres filas de escenarios, comparación | Escenarios | escenarios 1/2/3 y comparacion |
| Caption 2−1/2−3/3−1, ahorro no garantizado y stock TOTAL | Escenarios | /metodologia; esquema y unidades |
| Spinner Calculando; fallo preparación/estimación | Estado de solicitud | pending local; errores 422/503, sin stacktrace |
| Serie sin días bloqueados; bloque/replay excede historia | Escenarios/Replay/Trazas vacío o inválido | estado sin_dias_bloqueados; 422 HISTORIA_INSUFICIENTE |
| Pestaña Replay; ventana medida, criterio mayor exposición/empate | Replay | /simulaciones/{id}/replay.ventana y /metodologia |
| Warning empresa supuesta, trayectoria única; tabla propia | Replay | escenarios[i].replicas[0] costo_usd/dias_quiebre/deficit_pico_t |
| Comparación, nota reinicio/sesgo, caption alternativa semilla 0 | Replay | comparacion/nota; /metodologia |
| Pestaña Trazas; caption evento→tramo→déficit→costo | Trazabilidad | /simulaciones/{id}/trazas; /metodologia |
| Sin quiebres; selector Quiebre del replay | Trazabilidad | quiebres vacío / id_quiebre únicos |
| Warning LIMITES; tabla medición id_evento/tramo/dia_historico | Cadena causal | trazas filtro id_quiebre → limites/quiebre |
| Tabla déficit/costo SUPUESTO, unidades y costo renombrados | Cadena causal | quiebre.unidades_faltantes/costo y restantes columnas |
| Tablas eventos reales y filas de origen | Cadena causal | eventos/filas; endpoint origenes para join completo |
| Sin episodio activo atribuible, no causa previa inventada | Cadena vacía | eventos=[] + /metodologia |
| Pestaña Metodología y limitaciones, bloque markdown propio y LIMITES | Metodología texto | GET /metodologia, todo el bloque actual y constantes |
| Pestaña Tracking (simulado), banner permanente | Tracking | /metodologia.banner_tracking + advertencias |
| Caption hora Bolivia, ahora=fin cobertura, corte independiente | Tracking | /estado.cobertura.hasta como default t; /metodologia |
| Camiones, velocidad, ruido, intervalo, semilla, fecha/hora, mínimo n | Controles tracking | POST /tracking/corte, tabla de defaults/rangos |
| Caption latencias; p_persistencia, textos persistencia y factor | Apoyo tracking | p_persistencia y supuestos; /metodologia |
| Buffer general y lista de buffers efectivos por tramo | Tracking | S.buffer_m; catálogo buffer_m o general; /metodologia |
| Tiempo base independiente de velocidad; km/tramo cruce y UTM | Tracking | /metodologia; alertas.km_ruta_cruce/tramo_primer_cruce |
| Captions SESGO y REGLA; rótulo fuente polilínea/verificada | Tracking | /metodologia.sesgo_residual/regla_desvio; /corredor.ruta |
| Aviso posterior a cobertura y retrospectivo con residuales | Tracking | t vs cobertura; alertas.residual_*; advertencias |
| Caption viaje único, salidas escalonadas, última posición, edad GPS/ETA | Corte tracking | /metodologia; posiciones.edad_gps_s y alertas.eta_min |
| Mapa tracking sin base, tabla posiciones | Tracking | /corredor/geometria + posiciones/activos; animación separada /tracking/posiciones |
| Sin activos / sin exposición restante / alertas SIMULADO | Estados tracking | activos=[] / alertas=[] / alertas y advertencias |
| Tabla alertas sin filas_origen; tabla trazabilidad original | Tracking | alertas excepto filas_origen; filas_origen u orígenes de episodios expuestos |
| Sin alternativa en catálogo o inválida | Tracking | recomendacion.motivo, errores_exclusion, detalle_alternativa |
| Apoyo no automático, camión/episodio, recomendación/motivo/detalle/errores | Decisiones | recomendaciones por par, campos homónimos |
| Advertencia, supuestos, términos media/P90, sensibilidad | Decisiones | advertencia/supuestos/terminos/terminos_p90/sensibilidad |
| Tabla divergencia de alternativa y avance por alerta | Decisiones | id_camion/id_episodio/origen_alternativa/punto_decision |
| Error genérico Tracking no disponible | Tracking aislado | 503 CALCULO_NO_DISPONIBLE; otras pantallas siguen disponibles |

## 7. Preguntas abiertas y no verificado

### Evidencia de implementación — fase 1, 2026-12-05

Esta subsección actualiza el estado de implementación; las notas anteriores de
«propuesto/NUEVO» y las preguntas originales que siguen describen la redacción
previa, no la evidencia de esta entrega. Instrucciones operativas: `api.md`.

- Implementados A/B/C en `src/logirisk/api/`: estado/actualización, corredor,
  geometría, episodios/orígenes, metodología, metadatos Params, escenarios,
  réplicas, replay, trazas/cadena causal, corte tracking y muestras de viaje fijo.
  Sin modificar app.py ni módulos de dominio. Sin dependencias nuevas.
- (app.py ya retirado: esa paridad quedó congelada en `tests/oraculo/`.)
- Paridad ejecutada contra `preparar` y `estimar` extraídos de app.py sin sus
  decoradores: oro SHA `30a82498ee722932aaf2efdfeea410348fe8f6b2d0df9e3e35e9a1c78ec4c0d3`,
  254 episodios asignados, 420 días bloqueados, costos escenarios 2/3
  3121.88 / 2783.17 USD, tres escenarios, 1000 réplicas, semilla 0. También se
  comparan DataFrames de preparación, trazas y ventana replay.
- Suite completa: 220 passed, 0 skipped (182 previas + 38 nuevas); suite API
  específica: 38 passed. `git diff --check` y revisión equivalente de whitespace
  de los archivos nuevos sin staging: limpios.
- `scripts/validar_cifras.py`: 24 OK con el oro real. No se hizo actualización
  remota: las pruebas usan un opener simulado, incluida conservación tras fallo.
- Uvicorn completó startup pero terminó con código 3: «could not bind on any
  address out of [('127.0.0.1', 8000)]». El entorno impide comprobar HTTP TCP.
  Una comprobación adicional de socket AF_INET falla en su creación con
  PermissionError (EPERM), confirmando la restricción del entorno.
  Cliente ASGI con oro: `/estado` 200 fría 1.0108 s / caliente 0.0212 s;
  `/corredor` 200 primera selección 1.2358 s / caliente 0.3898 s. Son observaciones
  de una ejecución, incluyen transporte/serialización y no son SLA. El cliente
  de pruebas mantiene un pulso de 10 ms para que el selector avance bajo las
  restricciones de wakeup de threads de este entorno.
- Simplificación medida por tramo en UTM, original concatenado 6688 puntos y
  472.9300739864622 km: a 2 m, 2995 puntos y delta −0.074477825078764 km;
  a 10 m, 1258 puntos y delta −0.660294621840105 km; a 50 m, 482 puntos y
  delta −2.985318811404039 km. La respuesta publica además longitud simplificada
  y detalle por tramo. No se verificó visualmente legibilidad ni carretera.

Precisiones y extensiones del transporte respecto de las formas propuestas:

- Canónico `/api/v1`; alias sin prefijo para los comandos `/estado` y `/corredor`
  solicitados y demás rutas. CORS permanece deshabilitado (mismo origen).
- Cada tabla de la cadena causal filtrada es un objeto paginado independiente,
  con `filas/limit/offset/hay_mas/total`, para conservar todos los orígenes sin
  desbordar el límite. No son arrays sin paginación como el ejemplo conceptual.
- Se añade `RESULTADO_NO_EXISTE` (404) para resultado desconocido/expirado y
  `CATALOGO_CAMBIO` (409) para la huella esperada incompatible, ausentes de la
  tabla inicial de errores. Cambio de SHA invalida resultados: su ID anterior
  pasa a 404; SHA esperado incompatible en una solicitud nueva sigue siendo 409.
- Alternativas estructuradas conservan metadatos reales y selección del dominio.
  Para no repetir polilíneas por alerta, `alternativa_elegida.geometria` es null
  y `geometria_ref` referencia `datos.alternativas[ref]`, que contiene geometría
  simplificada a 10 m y sus metadatos métricos. Esta referencia y el contenedor
  son nuevos campos de transporte; no son propiedades científicas del catálogo.
- Metadatos de Params conservan máximos reales null; `maximo_transporte` informa
  el tope del horizonte. Los textos reutilizan constantes completas del dominio,
  el bloque literal de metodología y captions/avisos propios extraídos de app.py.
  No se ejecuta ni importa ese archivo para servir metodología.
- Esquemas por ruta de columna (`tramos[].indice`, etc.) con nullabilidad; no se
  envuelven celdas. Las páginas añaden total. Errores incluyen sobre y esquema
  vacío cuando no hay datos. Estáticos HTML/JS/CSS son la excepción al sobre JSON.
- LRU de ocho entradas por nivel, mutex de actualización, simulación activa una
  y cola dos. Falta medir RAM máxima, cancelación, timeouts y carga prolongada.
  No se afirma paridad visual React/Streamlit ni pruebas de navegador. No hay
  frontend nuevo, elevación, GPS real, alertas por frame fijo ni verificación
  de disponibilidad de alternativas. Esos trabajos quedan fuera de esta API.


- La API local y sus pruebas HTTP están implementadas; la evidencia vigente figura en §7. React y las pruebas de navegador quedan pendientes. No se descargó ni actualizó el snapshot.
- Falta medir el ~0.3 s sugerido, memoria por combinación de parámetros, cola, timeouts, cancelación y presupuesto de caché en la máquina objetivo. Los topes nuevos de recursos y transporte son propuestas explícitas. ¿Qué memoria/latencia se acepta?
- Falta medir delta de longitud/puntos simplificados para 2/10/50 m y revisar legibilidad 2D/3D. No se verificó carretera, transitabilidad, extremos, elevaciones ni alternativas; todas las geometrías actuales tienen verificada=false. ¿3D significa solo escena con línea o requiere terreno con fuente nueva?
- Animación de viaje fijo no equivale a avanzar el corte actual: ultimas_posiciones mueve el origen temporal del viaje en cada corte. ¿Se desea solo animar muestras sintéticas o también evaluar alertas en cada frame? Lo segundo requiere el adaptador nuevo indicado, sin cambiar cálculos de dominio.
- Falta acordar orígenes CORS, puerto del frontend y política de protección adicional para clientes locales; no se diseñó despliegue público, autenticación, Traccar ni GPS real.
- IDs de episodios no sobreviven necesariamente a actualizaciones. ¿Alcanza la identidad por snapshot o se requiere un catálogo persistente de episodios (cambio de ETL fuera de esta migración delgada)?
- `docs/rutas.md` dice «NO se incluye ninguna geometría real», pero el catálogo y docs/valhalla.md sí describen geometría derivada de ruteo, no verificada. Este contrato sigue el archivo y distingue derivada de ruteo de verificada; no corrigió otros documentos.
- `REGLA` y parte de la documentación mencionan duración residual/persistencia con formulaciones históricas; autoridad operativa: decision.py incluye p_persistencia y residual para apoyo, engine.py conserva política diaria independiente. No transportar una descripción antigua como fórmula distinta.
- No se verificaron columnas adicionales ni tamaños efectivos del CSV de ejecución. `source.REQUIRED` y filas_origen garantizan los nombres mínimos citados; el contrato exige conservar y tipar los extras al leer el snapshot, sin inventarlos. Duplicados de join no tienen ID de fila estable propio.
- No se inspeccionaron ni modificaron plan.md, Problematica.md o PROMPT_ONE_SHOT.md. Las referencias a esos documentos provienen de textos existentes leídos, no de verificación independiente.

### Inventario de lectura y ampliaciones

Leídos: app.py; ui/corredor.py, datos.py, desvio.py, mapa.py, resultados.py, tracking.py; todos los archivos de tracking/, simulation/ y geo/ (incluidos __init__.py); risk/metrics.py; etl/source.py y episodes.py para integridad/columnas; estructura y metadatos de config/rutas/scz_cbba.json sin reproducir geometrías; docs/demo.md, interfaz.md, pitch.md, rutas.md, simulacion.md, tracking.md y valhalla.md. Se consultó la skill local de Streamlit por el mapeo de interfaz; no se cambió ni arrancó esa aplicación.

Resumen NUEVO, pendiente de implementación: endpoints/sobres/esquemas por columna; sanitización y fechas con zona; control SHA esperado/identidad resultado; estados/paginación/presupuestos/caché y concurrencia del transporte; GeoJSON simplificado y metadatos de pérdida de longitud; procedencia explícita de longitud; normalización de tipo en alertas; objeto estructurado de alternativa elegida; proveedor de muestras para animación; extracción central de metodología/captions. Alertas sobre frames de un viaje fijo y elevación para 3D requieren ampliaciones de adaptadores/fuente señaladas arriba. Ninguna de estas propuestas altera aquí los módulos existentes ni acredita una capacidad ya implementada.
