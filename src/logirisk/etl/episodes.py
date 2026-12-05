"""Fusión de intervalos por coordenada según la regla de la fuente."""
import duckdb
import pandas as pd


def construir_episodios(
    filas: pd.DataFrame,
    *,
    estado: str = "e -%",
    desde: str | None = "2021-01-01",
    hasta: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Devuelve (episodios, vínculos con filas de origen).

    `estado` es un patrón SQL LIKE (por ejemplo, 'd -%'). La ventana incluye
    inicios >= desde y < hasta, después de fusionar toda la historia. None
    elimina ese límite. No recorta intervalos ni rompe episodios en la ventana.
    Los vínculos conservan la longitud original, incluso si se corrigió su signo.
    Cada fin se eleva como mínimo a fecha_reporte para corregir fines anteriores.
    IDs deterministas para el mismo conjunto de datos, sin depender de su orden.
    """
    datos = filas.copy()
    for column in ("fecha_consulta", "fecha_reporte", "fecha_fin"):
        datos[column] = pd.to_datetime(datos[column], format="mixed", errors="raise")
    with duckdb.connect() as con:
        con.register("fuente", datos)
        con.execute("""
            CREATE TEMP TABLE miembros AS
            WITH limpios AS (
                SELECT fecha_reporte, latitud, longitud AS longitud_origen,
                       -abs(longitud) AS longitud,
                       greatest(coalesce(fecha_fin, (SELECT max(fecha_consulta) FROM fuente)),
                                fecha_reporte) AS fin,
                       fecha_fin IS NULL AS abierto
                FROM fuente
                WHERE estado LIKE ? AND NOT (latitud = 0 AND longitud = 0)
            ), previos AS (
                SELECT *, max(fin) OVER (
                    PARTITION BY latitud, longitud ORDER BY fecha_reporte, fin, longitud_origen
                    ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
                ) AS fin_previo FROM limpios
            ), grupos AS (
                SELECT *, sum(CASE WHEN fin_previo IS NULL OR
                    fecha_reporte > fin_previo + INTERVAL '24 hours' THEN 1 ELSE 0 END)
                    OVER (PARTITION BY latitud, longitud ORDER BY fecha_reporte, fin, longitud_origen
                          ROWS UNBOUNDED PRECEDING) AS grupo
                FROM previos
            )
            SELECT *, dense_rank() OVER (ORDER BY latitud, longitud, grupo) AS id_episodio
            FROM grupos
        """, [estado])
        con.execute("""
            CREATE TEMP TABLE episodios AS
            SELECT id_episodio, latitud, longitud, min(fecha_reporte) AS inicio,
                   max(fin) AS fin, bool_or(abierto) AS abierto, count(*) AS n_filas,
                   epoch(max(fin) - min(fecha_reporte)) / 86400.0 AS duracion_d
            FROM miembros GROUP BY id_episodio, latitud, longitud
        """)
        episodios = con.execute("""
            SELECT * FROM episodios
            WHERE (?::TIMESTAMP IS NULL OR inicio >= ?::TIMESTAMP)
              AND (?::TIMESTAMP IS NULL OR inicio < ?::TIMESTAMP)
            ORDER BY id_episodio
        """, [desde, desde, hasta, hasta]).df()
        con.register("seleccionados", episodios)
        vinculos = con.execute("""
            SELECT m.id_episodio, m.fecha_reporte, m.latitud, m.longitud_origen AS longitud
            FROM miembros m JOIN seleccionados s USING (id_episodio)
            ORDER BY m.id_episodio, m.fecha_reporte, m.longitud_origen
        """).df()
    return episodios, vinculos
