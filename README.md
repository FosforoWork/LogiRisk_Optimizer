# LogiRisk Optimizer

Prototipo para analizar el riesgo de interrupciones viales en Bolivia y simular sus efectos sobre una empresa. La propuesta y sus límites están en [Problematica.md](Problematica.md).

**Estado:** explorador inicial de datos con descarga y snapshot local. El procesamiento de episodios, el análisis por ruta, la simulación y el replay todavía no están implementados. El [prompt one-shot](PROMPT_ONE_SHOT.md) describe el desarrollo completo.

## Primeros pasos

Se necesita Python 3.10 o posterior:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
streamlit run app.py
```

En Windows, activar el entorno con `.venv\Scripts\activate`.

## Organización

```text
app.py                   Entrada de Streamlit
src/logirisk/
  etl/                   Descarga, limpieza y preparación de datos
  geo/                   Rutas configurables y asignación de incidentes a tramos
  risk/                  Métricas e índice de riesgo
  simulation/            Escenarios, inventario, mitigación y replay
data/
  raw/                   Archivos originales descargados
  processed/             Datos procesados y resultados locales
  snapshots/             Respaldo local para trabajar sin red
docs/                    Decisiones y contratos del proyecto
tests/                   Pruebas
```

Los datos locales y bases generadas se excluyen de Git. La primera descarga se realiza desde la aplicación y conserva un snapshot local; no se incluye ningún snapshot en el repositorio.

## Datos y supuestos

La fuente prevista es [transitabilidad-bolivia](https://github.com/mauforonda/transitabilidad-bolivia). Es necesario verificar el esquema y la calidad antes de implementar el ETL; en particular, revisar la advertencia sobre fechas del 7 al 15 de agosto de 2020 en la propuesta. Los eventos son datos históricos; la demanda, los inventarios y los costos de empresa serán supuestos configurables. Las pérdidas simuladas no son pérdidas observadas.

El objetivo es admitir múltiples rutas configurables, seleccionables en la interfaz; Santa Cruz–Cochabamba es solo un posible ejemplo inicial. El catálogo de rutas, sus geometrías y tramos, las alternativas viales, la fórmula de riesgo y los contratos de datos siguen pendientes de implementación y validación con el equipo.
