"""Punto de entrada de la interfaz de LogiRisk."""
from pathlib import Path

import pandas as pd
import streamlit as st

from logirisk.etl.source import actualizar, leer

st.set_page_config(page_title="LogiRisk Optimizer", layout="wide")
st.title("LogiRisk Optimizer")
st.info("Primera etapa: exploración de la fuente. Las rutas configurables, la simulación y el replay aún no están implementados.")
st.caption("Los registros son eventos históricos de ABC; una fila no equivale necesariamente a un bloqueo.")
path = Path("data/snapshots/data.csv")
if st.button("Actualizar datos históricos"):
    try:
        actualizar(path)
        st.success("Datos descargados y validados.")
    except Exception as exc:
        st.warning(f"No se pudo actualizar: {exc}. Se usará el snapshot anterior si existe.")
if not path.exists():
    st.write("Descarga los datos con el botón para comenzar.")
    st.stop()
try:
    df = leer(path)
except (OSError, ValueError, pd.errors.ParserError) as exc:
    st.error(f"No se pudo leer el snapshot: {exc}")
    st.stop()
st.metric("Registros históricos", f"{len(df):,}")
st.write("Conteo de registros por estado (no representa episodios):")
st.dataframe(df["estado"].value_counts(dropna=False).rename_axis("estado").reset_index(name="registros"), hide_index=True)
st.write("Muestra de la fuente")
st.dataframe(df.head(20), hide_index=True)
st.caption("Fuente: repositorio transitabilidad-bolivia. La fecha de fin indica cuándo el registro dejó de aparecer, no un cierre oficial. Revisa la documentación de la fuente antes de calcular duraciones.")
