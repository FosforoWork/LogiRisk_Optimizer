# LogiRisk Optimizer — Plan técnico

**Estado:** borrador técnico para decisión del equipo. Complementa `Problematica.md` (producto) y `PROMPT_ONE_SHOT.md` (desarrollo).
**Fecha del análisis:** 2026-12-05. Las cifras de datos se calcularon sobre `data.csv` con sha256 `30a82498ee722932aaf2efdfeea410348fe8f6b2d0df9e3e35e9a1c78ec4c0d3` (43 110 filas, 16 550 446 bytes), idéntico al hash del datapackage de la fuente.

**Convención de verificación**
- ✔ = verificado en esta sesión contra la fuente primaria (datos, docs oficiales, API de GitHub, archivo LICENSE).
- ⚠ = de memoria o no verificado. Comprobar antes de citarlo en el pitch.

---

## 1. Resumen ejecutivo

1. La arquitectura Python + Streamlit + Monte Carlo con block bootstrap es correcta para 16 h. No se cambia.
2. El borrador tiene 9 puntos que el dato real contradice o completa (§3). Se corrigen antes de escribir código.
3. El eje del reto "Logística y trazabilidad" se describe oficialmente como: *"RFID, GPS, inventario en tiempo real, rutas optimizadas y cadena de suministro visible"* ✔ (endpoint público `/api/challenges/`). El borrador cubre rutas e inventario, pero no GPS ni cadena visible. Los pares evaluadores recomendaron cuantificación del riesgo y tracking de camiones (latencia media).
4. Los **pesos de los criterios de evaluación no están publicados** en ese endpoint (solo las 6 temáticas). Hay que pedirlos a la organización.
5. El GPS entra como un **corte acotado con flota simulada**. El producto se presenta como *alerta de riesgo con datos de bloqueo de horas de antigüedad*, no como reruteo instantáneo.
6. Lenguaje: **solo Python**. Sin Go (§9).

---

## 2. Fuente de datos

Repositorio: https://github.com/mauforonda/transitabilidad-bolivia ✔

| Aspecto | Hecho verificado |
|---|---|
| Contenido del repo | `data.csv`, `datapackage.json`, `readme.md`, `actualizar.py`, `requirements.txt`. **No existen** `conflictos_coordenadas.csv` ni `activos_diarios.csv` |
| Origen | API pública de la ABC (https://transitabilidad.abc.gob.bo), consultada por GitHub Action cada 2 h |
| Cobertura | 2020-08-15 a 2026-12-05 |
| Esquema | 15 columnas: `fecha_consulta, fecha_reporte, fecha_fin, latitud, longitud, estado, sección, evento, clima, horario_de_corte, tipo_de_carretera, alternativa_de_circulación_o_desvios, restricción_vehicular, sector, trabajos_de_conservación_vial` |
| Clave natural | `(fecha_reporte, latitud, longitud)`. No hay identificador |
| Zona horaria | Hora de Bolivia (GMT-4) sin zona en el texto. No tratar como UTC |
| Filas ≠ bloqueos | La fuente re-registra eventos vigentes. En 2026, 4 325 filas de conflicto equivalen a 513 episodios |
| `fecha_fin` | Primera corrida en que el evento ya no aparece. Cota superior del fin real. Nulo = vigente (censura por la derecha) |
| `fecha_reporte` | Último registro, no el inicio. No extraer patrones por hora del día ni día de la semana |
| Coordenadas | 225 filas con (0, 0) a excluir. 7 con longitud positiva (signo invertido). Marcan el **inicio de la sección** |
| Texto | Minúsculas. Redacción cambiante en `tipo_de_carretera`, `restricción_vehicular`, `clima`. 666 filas con `?` en `sección` |
| Ventana de agosto 2020 | La versión con `fecha_fin` errónea está en el historial de git, no en `data.csv` actual |

### Definición de episodio (regla de la fuente, reproducida)

Filas de conflicto (`estado LIKE 'e -%'`, sin coordenada (0, 0)) en la misma coordenada, sin pausas de más de 24 h entre una fila y el máximo fin previo. Fila abierta: se usa la última `fecha_consulta` como fin provisional y se indica. **Mi recálculo da 2 617 episodios, igual que el README ✔.**

### Cifras de referencia (conflicto, estado `e`)

| Dato | Valor |
|---|---|
| Episodios totales | 2 617 |
| Por año | 2020: 86 (parcial) · 2021: 377 · 2022: 436 · 2023: 457 · 2024: 469 · 2025: 262 · 2026: 530 |
| Duración | mediana 1,0 d · P90 6,6 d · máximo 46,2 d |
| Días con ≥1 episodio activo | 53 % |
| Máximo simultáneo | 97 (2024-08-01) |
| Secciones con conflicto | 483 |
| Secciones con ≥30 / ≥10 episodios | 9 / 77 |
| Secciones que acumulan 50 % / 80 % de episodios | 83 / 216 |
| Filas abiertas hoy | 23 (4 de conflicto) |
| Filas de conflicto en los últimos 30 días | 32 (periodo tranquilo) |
| Retraso `fecha_consulta − fecha_reporte` | mediana ~1,1–1,25 h; P99 ~7,5–9,5 h según subconjunto |

---

## 3. Contradicciones entre `Problematica.md` y los datos

| # | El borrador dice | Lo verificado | Acción |
|---|---|---|---|
| 1 | Usa `conflictos_coordenadas.csv` y `activos_diarios.csv` | No existen en el repo fuente | Derivar episodios y activos diarios desde `data.csv` |
| 2 | Descartar la ventana del 7 al 15 de agosto de 2020 | `data.csv` arranca el 2020-08-15; la versión mala está en git | No filtrar por eso. Sí empezar en **2021-01-01** para comparar años completos |
| 3 | Causa del incidente "por verificar" | Existen `estado` y `evento`, pero son incoherentes (1 344 filas `e` dicen "ningun evento"; 436 filas no-`e` dicen `bloqueo*`) | Elegir una definición (`estado LIKE 'e -%'`) y declararla en la UI |
| 4 | Mínimo ~30 eventos por tramo; si no, agregar a ruta | Solo 9 de 483 secciones llegan a 30 | Agregar a ruta es el caso normal. Mostrar `n` junto a cada métrica por tramo |
| 5 | Asignar incidente a tramo por buffer | La coordenada es el inicio de la sección. `sección` no es ID estable (192 secciones con más de una coordenada). 68 coordenadas tienen otra a <100 m | Buffer configurable sobre la geometría, con incertidumbre expuesta. `sección` solo como respaldo textual |
| 6 | Alternativa: libre de bloqueos o con eventos propios | Existe `alternativa_de_circulación_o_desvios`. En 2 617 episodios: 1 645 (63 %) "sin alternativa", 614 "circulación normal", 302 "existen desvios alternos", 50 "circulación por una vía", 6 "se habilitó un desvio alterno" | Calibrar la palanca de desvío con este campo (≈12 % declara desvío). Es apreciación de la ABC, no verificada |
| 7 | Solo conflictos sociales | El estado `d` (cierre físico) tiene **836 episodios**: derrumbe 143, crecida de río 60, saturación de plataforma 51, pérdida de plataforma 37. Pico de diciembre a marzo. Mediana 0,5 d, P90 3,0 d | Segunda clase de amenaza con interruptor |
| 8 | Replay = episodio con más incidentes activos | El pico de 97 activos es nacional, no de la ruta | Replay **por corredor** |
| 9 | Demo con "Actualizar datos" en vivo | Hoy casi no hay conflicto | El replay es el protagonista. Un "en vivo" mostraría un mapa vacío |

### Advertencias de interpretación

- **553 episodios en mi caja geográfica Cochabamba–Santa Cruz no es el conteo del corredor.** Mezcla anillos urbanos con lo que parecen ser dos carreteras (Chapare y El Torno/Valle Alto). Si se confirma con geometrías reales, la alternativa natural también acumula eventos (El Torno–La Guardia: 30; Angostura–Tolata: 19) y no puede asumirse libre de bloqueos. **Por comprobar.**
- El `estado e` incluye causas no sociales (accidente de tránsito 55, caída de rocas 41, cuarentena sanitaria 35, tramo en construcción 33). Declarar la definición usada.
- La fuente solo cubre lo que la ABC publica. No hay estimación de subregistro.
- Las pérdidas son estimaciones condicionales a supuestos de la empresa, no observaciones. Mantener esa separación en UI y pitch.

---

## 4. Arquitectura

```
Fuente ABC → repo transitabilidad (cron 2 h)
   → ingesta (poll datapackage.json; si cambia hash → bajar CSV; verificar sha256)
   → DuckDB (episodios, eventos)
   → asignación episodio→tramo (GeoPandas, buffer configurable)
   → métricas de riesgo por tramo/ruta (con n visible)
   → Monte Carlo (numpy, block bootstrap, ≥1000 réplicas)
   → métricas + trazas causales (tabla quiebres)
   → Streamlit (mapa, escenarios, replay, trazas, alertas)

Corte opcional de tracking (después del núcleo):
   simulador de flota ─┐
   Traccar (opcional) ─┴→ posiciones → geofence vs buffers de episodios activos
                          → alerta → desvío sugerido (catálogo precalculado offline)
```

### Decisiones por capa

| Capa | Decisión | Razón |
|---|---|---|
| Ingesta | Consultar `datapackage.json` (19 KB) y bajar el CSV (16,5 MB) solo si cambia `hash`. Verificar sha256 y `bytes` | `source.py` actual no verifica integridad. Con snapshot local como respaldo |
| Almacén | **DuckDB** en lugar de SQLite | El SQL de episodios del README corre tal cual. Sirve de oráculo de pruebas |
| Geo | GeoPandas / Shapely | Buffer y asignación a geometrías de ruta |
| Riesgo | Frecuencia, duración media, P90 y fracción de días bloqueados sobre intervalos fusionados. Índice con fórmula explícita y normalizada | Como el borrador, más `n` visible y pooling a ruta cuando n < ~30 |
| Simulación | Paso diario, ≥1000 réplicas, block bootstrap conjunto de días históricos (preserva persistencia y simultaneidad). Ventana temporal como parámetro | 2026 contiene una ola (mayo: 252 episodios nuevos). Los resultados dependen de qué años se incluyan, así que hay que exponerlo |
| Cuantificación | **Duración residual esperada** de un bloqueo activo dado el tiempo transcurrido, tratando los episodios abiertos como censurados (estilo Kaplan–Meier) | Convierte "esperar o desviar" en decisión cuantitativa. Responde a "cuantificación del riesgo" |
| Validación opcional | Backtest: calibrar con datos hasta el año Y−1 y comparar contra el año Y | Da credibilidad. Candidato a recorte si falta tiempo |
| UI | Streamlit + pydeck/deck.gl o folium | `pyproject.toml` pide `streamlit>=1.35`, que **no tiene `st.fragment`** ✔ (solo `experimental_fragment`). Para refresco automático subir a ≥1.37 |

### Pruebas de oro (snapshot fijado por sha256)

- 2 617 episodios de conflicto en total.
- 530 episodios con inicio en 2026.
- Máximo de 97 episodios activos el 2024-08-01.
- Duración: mediana 1,0 d, P90 6,6 d.

Si el snapshot se actualiza, estas cifras cambian. Las pruebas deben fijar el snapshot.

---

## 5. Modelo de simulación y decisión

- **Escenarios:** (1) base sin interrupciones, (2) histórico sin mitigación, (3) histórico con mitigación. Un replay determinista por corredor.
- **Política de inventario:** el inventario baja con la demanda. La reposición cada *L* días queda retenida mientras la ruta esté bloqueada (el corte extiende el lead time).
- **Palancas:** (1) stock de seguridad, recomendado como cuantil del déficit simulado; (2) ruta alternativa.
- **Regla de desvío** (el borrador compara costo extra con costo de quiebre). Se enriquece con:
  - probabilidad de que el desvío exista (prior ≈12 % del campo `alternativa_de_circulación_o_desvios`);
  - riesgo propio de la alternativa (su índice de riesgo por ruta);
  - duración residual esperada del bloqueo activo.
- **Salidas:** costo esperado por escenario, costo de la interrupción, ahorro de la mitigación, riesgo residual, probabilidad de quiebre, días de quiebre P50/P95, stock requerido, cadena causal por quiebre.
- **Trazabilidad causal:** tabla `quiebres` (`id_quiebre, escenario, id_replica, dia, id_evento, tramo, duracion_h, unidades_faltantes, costo`). `id_replica` nulo para el replay determinista.

### Trazabilidad en dos sentidos

1. **Causal** (borrador): evento real → tramo → déficit → costo.
2. **De la carga** (alineada con el eje del reto): envío → camión → posición → desvío → retraso.

Conviene mostrar ambas.

---

## 6. GPS, tiempo real y desvíos

### Latencias reales

| Capa | Latencia |
|---|---|
| ABC → CSV de la fuente | Cron de 2 h + retraso reporte→consulta de ~1,1–1,25 h (mediana) y 7,5–9,5 h (P99) |
| `fecha_fin` | Cota superior del fin real, con horas de retraso |
| GPS camión → servidor | Segundos (configurable, 10–60 s) |

Consecuencia: el GPS va en segundos y la información de bloqueo en horas. **El producto es una alerta que tolera datos viejos.**

### Qué no hacer

No hacer scraping directo de la ABC. La fuente pasa un captcha resuelto con la API de Gemini (requiere clave) y desactiva la verificación TLS porque el certificado venció el 15 de noviembre de 2026 ✔. Es frágil y está en zona gris. Se usa el CSV del repo fuente.

### Diseño del corte de tracking

1. **Simulador de flota:** reproduce posiciones sobre la polilínea de la ruta, con ruido y velocidad configurables. Etiquetado como simulado.
2. **Ingreso real opcional con Traccar** (Apache-2.0 ✔). Verificado en su OpenAPI: `/positions`, `/devices`, `/geofences`, `/events`. Verificado en su código: reenviadores de posición a URL, JSON, Kafka, MQTT, AMQP, Redis y Wialon. Un teléfono con app cliente puede hacer de camión de demo. WebSocket de Traccar: ⚠ no verificado.
3. **Alerta:** si el tramo restante de la ruta del camión cruza el buffer de un episodio activo, se dispara con severidad según el índice de riesgo.
4. **Sugerencia de desvío:** sale de un catálogo precalculado offline. Incluye el **último punto de decisión** (dónde diverge la alternativa). Si el camión ya lo pasó, la alerta no sirve para desviar.
5. **Regla de decisión:** la de §5.

Estimación del corte: 4–5 h (simulador, geofence y alerta, alternativas offline, UI). **Es estimación mía, no medida.**

### Motor de rutas

| Motor | Licencia | Evita zonas por petición | Camión | Veredicto |
|---|---|---|---|---|
| **Valhalla** | MIT ✔ | ✔ `exclude_polygons`, `exclude_locations` | ✔ costing `truck`: height, width, length, weight, axle_load, axle_count, hazmat | **Primera opción** |
| GraphHopper | Apache-2.0 ✔ | ✔ `areas` en custom model (GeoJSON; multiplicar por 0 bloquea) | Vía custom model | Alternativa sólida (Java) |
| OSRM | BSD-2 ✔ | ✗ solo `exclude` por clase de vía; no encontré polígonos en su doc HTTP | No nativo | Rápido pero estático |
| pgRouting | GPL-2.0 ✔ | Control total por SQL | n/a | Exige PostGIS e importar el grafo |
| OpenRouteService | GPL-3.0 ✔ | ⚠ no verificado | ⚠ no verificado | Pesado |
| OSMnx + NetworkX | MIT ✔ (OSMnx) | Quitando aristas en Python | n/a | Plan B sin Docker: grafo reducido (troncales, primarias, secundarias) |

**Decisión:** el motor queda **fuera del camino crítico en ejecución**. Se corre Valhalla offline sobre el extracto de Bolivia de Geofabrik (175 537 322 bytes, actualizado 2026-12-05 ✔) y se guardan rutas y alternativas como GeoJSON en el catálogo. Así se cumple "sin grafo completo de OSM" y "sin servicios externos obligatorios". El reruteo dinámico en vivo es extensión. `docker` y `uv` están instalados en la máquina de desarrollo.

**Validación obligatoria:** ninguna alternativa se presenta como transitable sin revisión en mapa. Declarar el supuesto de disponibilidad.

---

## 7. Catálogo open source

| Función | Herramienta | Licencia |
|---|---|---|
| Tracking GPS | Traccar | Apache-2.0 ✔ |
| Ruteo / desvíos | Valhalla · GraphHopper · OSRM · pgRouting · OpenRouteService · OSMnx | MIT · Apache-2.0 · BSD-2 · GPL-2.0 · GPL-3.0 · MIT ✔ |
| Optimización de flota (extensión) | OR-Tools · VROOM | Apache-2.0 · BSD-2 ✔ |
| Trayectorias GPS | MovingPandas | BSD-3 ✔ |
| Datos y geo | DuckDB · GeoPandas · h3-py · PostGIS | MIT · BSD-3 · Apache-2.0 · GPL-2.0 ✔ |
| Mapas | deck.gl · MapLibre GL JS · Martin · go-pmtiles | MIT · BSD (texto de LICENSE.txt) · Apache-2.0 · BSD-3 ✔ |
| App / API | Streamlit · FastAPI | Apache-2.0 · MIT ✔ |
| Mensajería (solo si hace falta un bus) | Mosquitto · NATS | EPL-2.0/EDL-1.0 · Apache-2.0 ✔ |
| Clima (extensión para la clase `d`) | Open-Meteo (software) | AGPL-3.0 ✔ (licencia de sus datos ⚠ no verificada) |
| Datos viales | Extracto OSM de Bolivia (Geofabrik) | ODbL ⚠ |
| Otros | Shapely · pyproj · SciPy · SimPy · Folium · Leaflet | ⚠ |

**Evitar**
- **EMQX:** Business Source License 1.1 ✔. No es open source.
- **TimescaleDB:** licencia mixta, con partes bajo la Timescale License ✔. No se necesita.
- **OsmAnd y OwnTracks** (clientes móviles): el archivo LICENSE existe, pero no leí el tipo. ⚠

Fuentes sin verificar como candidatas de extensión: APIs de clima (Open-Meteo, CHIRPS, NASA GPM), SENAMHI, geoportales viales de Bolivia (GeoBolivia).

---

## 8. Higiene y seguridad

- `src/logirisk/etl/source.py` descarga sin verificar integridad. **Añadir verificación sha256** contra el datapackage.
- Su `REQUIRED` no incluye `sección`, `evento` ni `alternativa_de_circulación_o_desvios`, columnas que este plan necesita. `leer` tampoco parsea fechas.
- Fijar Python 3.12 con `uv`. El entorno actual tiene 3.14.10 y no verifiqué wheels de geopandas/shapely para esa versión.
- Subir `streamlit` a ≥1.37 si se usa refresco automático.
- Las posiciones de camiones reales son comercialmente sensibles. En el pitch, solo datos simulados y etiquetados.
- No hay secretos que gestionar mientras no se use el scraping de la ABC (que exigiría una clave de Gemini).

---

## 9. Lenguajes

**Solo Python.** No se incorpora Go.

| Capa | Lenguaje / herramienta |
|---|---|
| ETL, riesgo, simulación, geo | Python (DuckDB, GeoPandas, numpy) |
| UI | Python (Streamlit) |
| Simulador GPS y alertas | Python (mismo repo) |
| Ruteo offline | Valhalla en Docker, invocado por HTTP desde un script Python |
| API de posiciones (si hace falta) | FastAPI |

Razones: todo el núcleo es Python, el cuello de botella no es CPU (1 000 réplicas diarias en numpy y 43 mil filas de ETL sobran), y un servicio en Go añade frontera de integración, segundo toolchain y segundo despliegue. Traccar (Java) y Valhalla (C++) se usan como binarios o contenedores, no como código propio.

Se revisaría solo si el alcance exige miles de dispositivos en tiempo real o si ya existe un servicio en Go reutilizable.

---

## 10. Cronograma ajustado (16 h)

Base: cronograma de `Problematica.md` §7. Cambios en negrita.

| Horas | IND | SW |
|---|---|---|
| 0–1 | Inspección de datos (hecha), contrato de tablas, **definición de episodio y de conflicto**, elección de rutas iniciales | Repo, entorno con `uv`/Python 3.12, **verificación sha256**, migración a DuckDB |
| 1–5 | Limpieza, métricas de riesgo por tramo con `n`, **pruebas de oro**, selección del episodio de replay **por corredor** | Catálogo de rutas y tramos, asignación episodio→tramo, esqueleto de Streamlit con mapa, **extracto OSM y Valhalla offline (alternativas)** |
| 5–9 | Monte Carlo, escenarios 1 y 2 | Pantalla de resultados, panel de parámetros editables |
| 9–12 | Mitigación, comparación, replay, **duración residual esperada** | Vista de trazas, botón "Actualizar datos" con hash |
| 12–13.5 | Validación de cifras | Integración y corrección de errores, **corte de tracking si el equipo lo aprueba** |
| 13.5–16 | Guion y cifras del pitch | Demo grabada de respaldo, README |

### Orden de recorte

1. Sensibilidad.
2. Vista de trazas detallada por réplica.
3. Backtest.
4. Clase `d` (interruptor).
5. Ruta alternativa y tracking: **solo si el equipo decide que el tracking no entra**.

**No recortar:** ETL, métricas de riesgo, escenarios, replay y trazabilidad mínima (tabla `quiebres` del replay vinculada a `id_evento` real).

---

## 11. Decisiones pendientes del equipo

1. ¿Se acepta el corte de tracking? El §4 de `Problematica.md` deja el tiempo real continuo fuera de alcance, y su orden de recorte pone la ruta alternativa de primera en caer. Tracking y reruteo dependen de ella. **Recomendación:** recortar sensibilidad y trazas detalladas, conservar alternativa y tracking.
2. ¿Entra la clase `d` (cierres físicos)? Recomendado como interruptor.
3. ¿Ventana desde 2021-01-01? Recomendado.
4. ¿Qué corredor(es) iniciales, con geometrías verificadas y suficientes eventos?
5. ¿Quién implementa la asignación episodio→tramo y con qué buffer?
6. ¿Qué empresa sintética y valores iniciales (demanda, stock, costo de quiebre)?
7. ¿Cómo se reparte el pitch y quién graba la demo de respaldo?
8. **Pedir a la organización los criterios de evaluación con sus pesos.**

---

## 12. Checklist de la hora 0 (estado)

- [x] `df.head()` / `df.dtypes`: 15 columnas confirmadas (§2).
- [x] Eventos por año: tabla en §2. Por zona: pendiente de geometrías de ruta.
- [ ] Episodio con más incidentes activos **por corredor**: requiere la geometría de la ruta elegida.
- [ ] Confirmar la alternativa vial: Valhalla offline y revisión en mapa.
- [ ] Repo, snapshot local y contrato de interfaz: añadir sha256, DuckDB y pruebas de oro.
- [ ] Criterios de evaluación del reto con pesos: **faltan**.

---

## 13. Lo que no se verificó

- Pesos y criterios de evaluación del reto.
- Cifra del Banco Mundial (33 %): sigue siendo candidata a salir del guion del pitch.
- WebSocket de Traccar, y APIs de clima.
- Licencias de OsmAnd y OwnTracks Recorder (tipo no leído).
- `avoid_polygons` y perfil de camión de OpenRouteService.
- Veracidad del campo de alternativas de la ABC.
- Disponibilidad de wheels de geopandas/shapely en Python 3.14.
- Estimación de 4–5 h del corte de tracking.

---

## 14. Fuentes

- Repositorio fuente: https://github.com/mauforonda/transitabilidad-bolivia (`datapackage.json`, `readme.md`, `actualizar.py`)
- Valhalla, API de ruteo: https://github.com/valhalla/valhalla/blob/master/docs/docs/api/route/api-reference.md
- GraphHopper, custom models: https://github.com/graphhopper/graphhopper/blob/master/docs/core/custom-models.md
- OSRM, API HTTP: https://github.com/Project-OSRM/osrm-backend/blob/master/docs/http.md
- Traccar: https://github.com/traccar/traccar · https://www.traccar.org/manual/
- Extracto OSM de Bolivia: https://download.geofabrik.de/south-america/bolivia-latest.osm.pbf
- Reto IEEE UPB: https://ieee-upb.networking.lat/reto/
- Mapa de transitabilidad de la ABC: https://transitabilidad.abc.gob.bo/
