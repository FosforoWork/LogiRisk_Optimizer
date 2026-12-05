# LogiRisk — Propuesta para 16 h

**Hackathon de Automatización Industrial UPB/IEEE · Eje: logística y trazabilidad**
**Estado:** borrador para discutir. Los criterios de evaluación del reto aún no están incorporados.

---

## 1. Idea en una frase

Pipeline automatizado que convierte el registro histórico real de bloqueos viales de Bolivia en decisiones logísticas accionables: monitorea riesgo por tramo, cuantifica cuánto cuesta no estar preparado, recomienda automáticamente el stock de seguridad o desvío óptimo y entrega trazabilidad causal de cada pérdida.

## 2. Qué medimos y qué no

Verificar los nombres de columna con `df.head()` y `df.dtypes` en la hora 0. El esquema exacto no está confirmado.

| Elemento | ¿Existe en los datos? | Uso |
|---|---|---|
| Ubicación del incidente (`conflictos_coordenadas.csv`) | Sí | Asignar a tramos, mapear |
| Inicio y fin del incidente (`data.csv`) | Sí, resolución ~2 h | Frecuencia, duración, persistencia |
| Incidentes activos por día (`activos_diarios.csv`) | Sí | Intensidad de crisis, episodios, estacionalidad |
| Tipo o causa del incidente | Por verificar | Separar bloqueo social de derrumbe, si existe |
| Toneladas, flujo vehicular | **No** | Supuesto de la empresa |
| Demanda, inventario, costos de la empresa | **No** | Supuesto editable |
| Retrasos reales de camiones | **No** | Se infieren por simulación |
| Escasez de combustible | **No** | Fuera de alcance, extensión futura |

**Nota sobre `fecha_fin`:** es el momento en que el incidente dejó de aparecer en la fuente, no un cierre oficial. Los datos del 7 al 15 de agosto de 2020 tienen `fecha_fin` incorrecta; descartar esa ventana o usar el archivo corregido enlazado en el README del repositorio.

### Dos cosas distintas

1. **Analizar y trazar riesgo:** medición con datos reales.
2. **Cuantificar pérdidas:** estimación condicional. Eventos reales más parámetros de empresa supuestos. No es una pérdida observada y así se presenta.

## 3. Preguntas que responde el prototipo

1. ¿Dónde y cuándo se interrumpe la ruta seleccionada y por cuánto tiempo? (medición directa)
2. ¿Cuánto tarda en recuperarse y cuándo se concentra el riesgo? (medición directa)
3. Para una empresa con estos parámetros, ¿cuánto cuesta la interrupción y cuánto ahorra cada mitigación? (estimación condicional)
4. **Replay:** ¿qué habría pasado en el peor episodio real con y sin mitigación? (eventos reales, parámetros supuestos)

## 4. Alcance fijo (16 h)

- **Múltiples rutas configurables:** catálogo extensible de rutas y tramos, con selección en la interfaz. Santa Cruz–Cochabamba puede ser el primer ejemplo, no una restricción. Agregar rutas mediante configuración y geometrías verificadas; documentar la cobertura y permitir tramos compartidos. Una ruta alternativa es opcional y debe verificarse antes de presentarla como transitable.
- **Una empresa sintética:** distribuidora con demanda diaria (t/día), stock inicial, costo de quiebre, costo extra de ruta alternativa. Todo editable en la UI y marcado como supuesto.
- **Tres escenarios:**
  1. Base, sin interrupciones.
  2. Interrupciones históricas, sin mitigación.
  3. Interrupciones históricas, con mitigación.
- **Un replay** del episodio con más incidentes activos.

### Fuera de alcance

- Escasez de combustible y precios.
- Optimización formal de inventarios.
- Grafo completo de OpenStreetMap.
- Tiempo real continuo (solo botón "Actualizar datos" con respaldo en snapshot local).

## 5. Arquitectura

```
Repo transitabilidad (ABC) → ETL (pandas) → SQLite
   → asignación incidente→tramo
   → métricas de riesgo por tramo
   → Monte Carlo (numpy, bootstrap empírico)
   → métricas + trazas causales
   → Streamlit (mapa, escenarios, trazas)
```

Todo en Python. Razón: ecosistema completo (pandas, numpy, scipy, Streamlit, pydeck o folium), cero fronteras de integración y rendimiento suficiente para ~1000 réplicas de la ruta seleccionada; validar el rendimiento al ampliar el catálogo.

### Componentes

**ETL (SW)**
- Descarga de los CSV del repositorio y limpieza (incluyendo filtro por ventana de años).
- Unión de intervalos solapados por tramo antes de calcular duraciones o días bloqueados.
- Botón "Actualizar datos" que repite el proceso, con fallback a un snapshot local (CSV/SQLite) si falla la red.
- Tabla `eventos`: `id_evento, tramo, t_inicio, t_fin, duracion_h, (causa)`.

**Asignación incidente→tramo (SW)**
- Nearest-neighbor o geocerca con buffer fijo sobre la ruta seleccionada.
- Documentar el buffer como supuesto.

**Métricas de riesgo por tramo (IND)**
- Frecuencia de eventos, duración media, duración P90, fracción de días bloqueados (sobre intervalos fusionados).
- Índice de riesgo por tramo con fórmula explícita y normalizada (ej. combinación de fracción de tiempo bloqueado × severidad P90) para colorear el mapa y disparar alertas por umbral.
- Si hay menos de ~30 eventos por tramo, agregar a nivel de ruta y documentarlo.

**Simulación Monte Carlo (IND)**
- Paso diario, ≥1000 réplicas.
- Bloqueo por tramo muestreado mediante **block bootstrap** (bloques de días consecutivos o episodios completos) para preservar la duración real de los cortes y la simultaneidad entre tramos.
- Política de inventario explícita: el inventario baja con la demanda y la reposición (cada $L$ días) queda retenida mientras la ruta seleccionada esté bloqueada (el corte extiende el *lead time*).
- Regla de desvío: si la ruta principal está bloqueada, activar la ruta alternativa cuando `costo_extra_alternativa < costo_quiebre_unitario * demanda_diaria` (declarando en el modelo si la alternativa se asume libre de bloqueos o con eventos propios).

**Mitigación (IND)**
- Palanca 1: subir stock de seguridad.
- Palanca 2: habilitar ruta alternativa.
- Recomendación automática del stock de seguridad requerido como cuantil del déficit simulado.

**Trazabilidad causal (ambos)**
- Tabla `quiebres`: `id_quiebre, escenario, id_replica, dia, id_evento, tramo, duracion_h, unidades_faltantes, costo` (`id_replica = 0` o `NULL` para el *Replay* determinístico).
- En la UI, un clic en un quiebre muestra la cadena: evento real → tramo → déficit → costo.

**Interfaz (SW)**
- Selector de ruta y mapa con índice de riesgo y alertas automáticas sobre tramos que superen el umbral.
- Panel de parámetros editables de la empresa y selector de ventana temporal (años).
- Comparación de los tres escenarios y recomendación automática de mitigación.
- Vista de trazas y vista de replay.

## 6. Salidas del prototipo

- Costo logístico esperado por escenario (1: Base sin interrupciones, 2: Con interrupciones sin mitigación, 3: Con interrupciones y mitigación).
- Costo de la interrupción (Escenario 2 vs. Escenario 1).
- Ahorro de la mitigación (Escenario 3 vs. Escenario 2) y riesgo residual (Escenario 3 vs. Escenario 1).
- Probabilidad de quiebre.
- Días de quiebre, P50 y P95.
- Stock de seguridad requerido.
- Cadena causal por quiebre.

## 7. Reparto y cronograma

| Horas | IND | SW |
|---|---|---|
| 0–1 | Inspección de datos, elección de rutas iniciales, contrato de tablas | Repositorio, entorno, descarga de datos |
| 1–5 | Limpieza, métricas de riesgo por tramo, selección del episodio | Configuración de rutas y tramos, asignación incidente→tramo, esqueleto de Streamlit con mapa |
| 5–9 | Simulador Monte Carlo, escenarios 1 y 2 | Pantalla de resultados, panel de parámetros editables |
| 9–12 | Mitigación, comparación, replay | Vista de trazas, botón "Actualizar datos" |
| 12–13.5 | Sensibilidad y validación de cifras | Integración, corrección de errores, despliegue |
| 13.5–16 | Guion y cifras del pitch | Demo grabada de respaldo, README |

### Contrato de interfaz (definir en la hora 0)

- Esquema de `eventos` y `quiebres` (incluyendo `escenario` e `id_replica`).
- Fórmula del índice de riesgo por tramo, política de reposición y regla de activación de ruta alternativa.
- Función `simular(params, escenario, n_replicas) -> resultados, trazas`.
- Formato del perfil de empresa (diccionario o JSON).

### Orden de recorte si el tiempo aprieta

1. Sensibilidad.
2. Vista de trazas detallada por réplica de Monte Carlo.
3. Ruta alternativa.

**No recortar:** ETL, métricas de riesgo, escenarios, replay y trazabilidad mínima (tabla `quiebres` del *Replay* vinculada a `id_evento` real).

## 8. Riesgos

| Riesgo | Mitigación |
|---|---|
| Esquema real distinto al esperado | Revisar en la hora 0; si no hay tipo de incidente, omitir análisis por causa |
| Pocos eventos por tramo | Agregar a nivel de ruta y documentar |
| Falla la asignación incidente→tramo | Geocerca con buffer fijo y declarar el supuesto |
| Resolución de ±2 h | Declararla; no afecta bloqueos de días |
| Cifra del Banco Mundial (33 %) no verificada | Confirmar la fuente exacta o eliminarla del guion del pitch |
| Falla la descarga en vivo o la demo | Snapshot local pre-cargado en CSV/SQLite + demo grabada antes de la hora 13.5 |
| Alternativa vial no confirmada | Verificar en mapa en la hora 0 y declarar supuesto de disponibilidad |

## 9. Qué decir sobre los datos en el pitch

> Los eventos de bloqueo son reales y están fechados desde 2020. La demanda y los costos de la empresa son supuestos configurables que se reemplazan con datos reales del cliente. El modelo no cambia.

## 10. Puntos para discutir con el equipo

1. ¿Qué rutas tienen geometrías verificadas y suficientes eventos para incluirlas inicialmente?
2. ¿Quién implementa la asignación incidente→tramo y con qué criterio (buffer, nearest)?
3. ¿Qué empresa sintética usamos y qué valores iniciales (demanda, stock, costo de quiebre)?
4. ¿Qué episodio elegimos para el replay?
5. ¿Qué lenguaje domina cada uno y dónde conviene que aporte más? Todo el camino crítico va en Python.
6. ¿Cómo mostramos la trazabilidad para alinearnos con el eje del reto?
7. ¿Qué criterios de evaluación define el reto y qué debemos reforzar según su ponderación?
8. ¿Cómo se reparte el pitch y quién graba la demo de respaldo?

## 11. Checklist de la hora 0

- [ ] Revisar `df.head()` y `df.dtypes` de `data.csv`.
- [ ] Contar eventos por zona y por año (evaluar si años atípicos como 2020 requieren filtro).
- [ ] Identificar el episodio con más incidentes activos en `activos_diarios.csv`.
- [ ] Confirmar la alternativa vial en mapa y definir regla de desvío/reposición.
- [ ] Crear el repositorio, guardar snapshot local de respaldo y acordar el contrato de interfaz (tablas + índice de riesgo).
- [ ] Leer los criterios de evaluación del reto y ajustar este documento.

## 12. Fuentes

- Repositorio de transitabilidad: https://github.com/mauforonda/transitabilidad-bolivia
- Mapa de transitabilidad de ABC: https://transitabilidad.abc.gob.bo/
- OpenStreetMap: https://www.openstreetmap.org
- Reto del hackathon: https://ieee-upb.networking.lat/reto/

## 13. Recomendacion de pares Evaluadores
- Cuantificacion del Riesgo
- Tracking a camiones u/o empresas bolivianas (por gps/tiempo real - latencia media)