# LogiRisk Optimizer

Prototipo para analizar el riesgo de interrupciones viales en el corredor Santa Cruz–Cochabamba y simular sus efectos sobre una empresa. La propuesta y sus límites están en [Problematica.md](Problematica.md).

**Estado:** núcleo ETL implementado: descarga con verificación SHA-256 y tamaño, snapshot atómico de respaldo, consulta del hash remoto, fechas parseadas y episodios en DuckDB con trazabilidad a las filas de origen y ventana configurable. Incluye pruebas sintéticas sin red y pruebas de oro condicionadas al snapshot fijado. Fase 2 implementada: catálogo JSON extensible, asignación por proximidad con candidatos y ambigüedad, métricas por tramo/ruta y pooling con n visible; formato y convenciones en [docs/rutas.md](docs/rutas.md). Incluye geometría derivada de OpenStreetMap vía Valhalla, NO verificada en mapa; extremos aproximados. Fase 3 implementada: simulación Monte Carlo con bootstrap circular conjunto, disponibilidad de desvío persistente por episodio, tres escenarios condicionales pareados, inventario con reposiciones retenidas, mitigación y replay determinista por corredor con trazabilidad. Política, unidades y supuestos en [docs/simulacion.md](docs/simulacion.md). Fase 4 implementada y corregida tras revisión independiente (ventana efectiva, selección geográfica, replay de trayectoria única y reparación de snapshot): interfaz offline del corredor scz-cbba (hoy web React servida por la API FastAPI; Streamlit fue retirado), perfil longitudinal, estacionalidad, tiempo base y exposición histórica, mapa, escenarios, replay y trazas; política de honestidad y controles en [docs/interfaz.md](docs/interfaz.md) y [docs/ui/web.md](docs/ui/web.md). El [prompt one-shot](PROMPT_ONE_SHOT.md) describe el desarrollo completo.

Validación y presentación (horas 12–16): [validador offline de cifras](scripts/validar_cifras.py), [guion de pitch](docs/pitch.md) y [demo en vivo y plan B sin red](docs/demo.md). Ejecutar `.venv/bin/python scripts/validar_cifras.py` sobre el oro fijado antes de citar sus cifras; no valida pérdidas empresariales ni geometrías.

Corredor único del producto: `config/rutas/scz_cbba.json` (Santa Cruz – Cochabamba), geometría derivada de OpenStreetMap con Valhalla, **no verificada en mapa**; cómo se generó y sus límites en [docs/valhalla.md](docs/valhalla.md).

## Primeros pasos

Camino principal reproducible (entorno probado: Python 3.12 con `uv.lock`):

```bash
uv sync --frozen --extra dev
npm --prefix web ci && npm --prefix web run build   # genera web/dist
uv run uvicorn logirisk.api.main:app --host 127.0.0.1 --port 8000
```

Abrir <http://127.0.0.1:8000>: la API (`/api/v1`) sirve además `web/dist` si existe
(y no contiene enlaces simbólicos); sin build solo responde la API. Desarrollo del
frontend: `npm --prefix web run dev` (proxy `/api` a 127.0.0.1:8000). Detalles en
[docs/ui/api.md](docs/ui/api.md) y [docs/ui/web.md](docs/ui/web.md).

Python 3.11 y los pisos mínimos de dependencias de `pyproject.toml` no están
probados. Alternativa con pip (no reproduce necesariamente el lock):

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
uvicorn logirisk.api.main:app --host 127.0.0.1 --port 8000
```

En Windows, activar con `.venv\Scripts\activate`.

Tras cambiar dependencias en `pyproject.toml`: `uv lock` y volver a correr las pruebas.

## Organización

```text
src/logirisk/
  api/                   API FastAPI local (`/api/v1`) que también sirve web/dist
  etl/                   Descarga, limpieza y preparación de datos
  geo/                   Rutas configurables y asignación de incidentes a tramos
  risk/                  Métricas e índice de riesgo
  simulation/            Escenarios, inventario, mitigación y replay
  ui/                    Adaptadores puros para datos, corredor y resultados (sin framework de UI)
data/
  raw/                   Archivos originales descargados
  processed/             Datos procesados y resultados locales
  snapshots/             Respaldo local para trabajar sin red
web/                     Frontend React/Vite (`npm run build` → web/dist)
docs/                    Decisiones y contratos del proyecto
scripts/                 Validación offline de cifras
tests/                   Pruebas (tests/oraculo: cifras congeladas del antiguo app.py)
```

Los datos locales y bases generadas se excluyen de Git. La primera descarga se realiza desde la aplicación (acción de actualizar datos) y conserva un snapshot local; no se incluye ningún snapshot en el repositorio.

## Datos y supuestos

La fuente es [transitabilidad-bolivia](https://github.com/mauforonda/transitabilidad-bolivia). La demanda, los inventarios y los costos de empresa son **SUPUESTOS** editables. Las pérdidas simuladas no son pérdidas observadas. Las coordenadas publicadas indican el inicio de sección y no el sitio exacto del bloqueo; `fecha_fin` es cota superior del fin real.

La interfaz abre directamente `scz-cbba`. Requiere `scz_cbba.json` válido;
si falta, informa cómo generarlo con `scripts/generar_catalogo_valhalla.py`.
Ruta derivada de OpenStreetMap vía ruteo, **NO verificada en mapa; extremos aproximados**.

Para usar datos locales sin red, coloca `data.csv` en `data/snapshots/`. Puedes cambiar los directorios antes de ejecutar:

```bash
export LOGIRISK_DATA_DIR=/ruta/a/snapshots
export LOGIRISK_ROUTES_DIR=/ruta/a/catalogo
uv run uvicorn logirisk.api.main:app --host 127.0.0.1 --port 8000
```

No hay acceso a red al arrancar; la actualización comprueba el hash remoto y conserva el snapshot si falla. Ejecutar pruebas offline con `.venv/bin/python -m pytest -q`.

Las pruebas de oro leen `data/golden/data.csv`, separado del snapshot actualizable y excluido de Git.
`tests/test_api_equivalencia.py` compara la API con cifras congeladas en `tests/oraculo/` (parquet/JSON, calculadas por las funciones `preparar`/`estimar` del antiguo `app.py` antes de retirarlo); no se regeneran, y requieren `pyarrow` (extra `dev`).
Para habilitarlas, copia allí un snapshot con SHA-256 `30a82498ee722932aaf2efdfeea410348fe8f6b2d0df9e3e35e9a1c78ec4c0d3`.

## Tracking simulado (Fase 5)

Pantalla **Tracking (simulado)** con flota determinista, ruido GPS, exposición
coincidente sobre ruta restante, ETA, edad del dato y residual empírico de
cerrados con n y sesgo de censura. **Flota simulada, no son camiones reales;
posiciones sintéticas sobre polilínea; NO verificada en mapa.** No incorpora geometrías verificadas.
Recorre la polilínea del corredor único.
Evalúa punto de decisión y conveniencia económica si existe alternativa declarada; no implementa
Traccar ni modifica Monte Carlo. Contratos y límites en [docs/tracking.md](docs/tracking.md).
Código puro: `src/logirisk/tracking/`; adaptadores: `src/logirisk/ui/tracking.py`.

Tracking simulado: corte con segundos de cobertura, última muestra GPS por camión,
residual retrospectivo sin fines futuros en la referencia y alertas con
n_insuficiente. orden de magnitud ≈2–3 h típico (cron de 2 h + retraso reporte→consulta 1,1–1,25 h mediana); P99 hasta ~9,5 h, separado de edad_dato_h.
Incluye apoyo económico por alerta como estimación condicional SUPUESTO, términos auditables y sensibilidad media/P90; no es una pérdida observada ni garantía. Fórmula y límites en [docs/tracking.md](docs/tracking.md).

## Reconstruir el oro

El SHA-256 fijado corresponde al `data.csv` del commit
`63101c3c24c18ebc7f3723d80143f800a3f414d5` del repositorio fuente
(`mauforonda/transitabilidad-bolivia`, 2026-12-05 13:00 UTC): verificado, el archivo de ese
commit tiene exactamente ese SHA-256. Mientras el historial del repositorio fuente se
conserve, se reconstruye con una URL inmutable; si se reescribiera el historial, hace falta
una copia archivada. Se recomienda además guardar una copia fuera del repositorio.

```bash
mkdir -p data/golden
curl -L -o data/golden/data.csv \
  https://raw.githubusercontent.com/mauforonda/transitabilidad-bolivia/63101c3c24c18ebc7f3723d80143f800a3f414d5/data.csv
sha256sum data/golden/data.csv
# Debe ser 30a82498ee722932aaf2efdfeea410348fe8f6b2d0df9e3e35e9a1c78ec4c0d3
```

Si el archivo viene de una copia archivada en vez de la URL, verificar igual:

```bash
sha256sum /ruta/al/archivo/archivado/data.csv
# Debe ser 30a82498ee722932aaf2efdfeea410348fe8f6b2d0df9e3e35e9a1c78ec4c0d3
mkdir -p data/golden
cp /ruta/al/archivo/archivado/data.csv data/golden/data.csv
.venv/bin/python scripts/validar_cifras.py
```

Sin esa copia íntegra no se pueden reconstruir de forma verificada las cifras
fijadas. No reemplazar el hash para aceptar una descarga nueva.

Medición offline por etapas: `.venv/bin/python scripts/medir_rendimiento.py`.
Tiempo base configurable con `LOGIRISK_TIEMPO_BASE_H` (defecto 6,07 h, Valhalla, camión supuesto).

[Alternativas por exclusión: selección por alerta y límites](docs/tracking.md#alternativas-por-exclusión).

## Decisiones de transporte (SC–CBBA)

Tracking permite introducir costos de circulación y espera para reproducir viajes
con detenciones y desvíos del catálogo. Compara esperar con desviar cuando existe
ahorro tanto con duración media como adversa; muestra costos, pendientes y
registro de decisiones. Es replay retrospectivo con supuestos editables y
alternativas no verificadas. La simulación diaria de inventario se conserva.
Uso y límites: [transporte por eventos](docs/tracking.md#transporte-por-eventos-viajes-programados).
