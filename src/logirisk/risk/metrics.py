"""Métricas históricas con deduplicación por episodio y unión de intervalos."""
import math

import pandas as pd

from logirisk.geo.routes import Catalogo


METRICAS = ["n_episodios", "frecuencia_anual", "duracion_media_dias", "p90_dias",
            "dias_bloqueados", "fraccion_dias_bloqueados", "n_abiertos", "n_insuficiente", "indice"]


def _resumen(datos, desde, hasta, min_n, d_ref):
    n = len(datos)
    duraciones = (datos.fin - datos.inicio).dt.total_seconds() / 86400
    # Fusionar intervalos antes de convertirlos a días calendario [inicio, fin).
    fusionados = []
    for inicio, fin in datos.sort_values(["inicio", "fin"])[["inicio", "fin"]].itertuples(index=False, name=None):
        if fusionados and inicio <= fusionados[-1][1]:
            fusionados[-1] = (fusionados[-1][0], max(fin, fusionados[-1][1]))
        else:
            fusionados.append((inicio, fin))
    dias = set()
    for inicio, fin in fusionados:
        dias.update(pd.date_range(inicio.normalize(), (fin - pd.Timedelta(1, "ns")).normalize()))
    ventana = len(pd.date_range(desde.normalize(), (hasta - pd.Timedelta(1, "ns")).normalize()))
    fraccion = len(dias) / ventana
    p90 = float(duraciones.quantile(.9)) if n else 0.0
    return dict(n_episodios=n, frecuencia_anual=n / ((hasta-desde).total_seconds()/86400/365.25),
                duracion_media_dias=float(duraciones.mean()) if n else 0.0, p90_dias=p90,
                dias_bloqueados=len(dias), fraccion_dias_bloqueados=fraccion,
                n_abiertos=int(datos.abierto.sum()), n_insuficiente=n < min_n,
                indice=fraccion * min(1.0, p90 / d_ref))


def calcular_metricas(episodios, asignaciones, catalogo: Catalogo, *, desde, hasta,
                       min_n=30, d_ref=7.0, cobertura_hasta=None):
    """Devuelve (por_tramo, por_ruta, pooling), sin modificar entradas.

    Ventana local Bolivia [desde, hasta), con límites sin zona horaria. Incluye
    episodios con intersección de duración positiva; recorta intervalos y sus
    duraciones a la ventana. Frecuencia anualizada usando 365.25 días/año.
    Si cobertura_hasta se indica, hasta se limita a esa última observación,
    también para los denominadores de frecuencia y fracción de días bloqueados.
    Sin cobertura_hasta se conserva la ventana solicitada.
    Días bloqueados = días calendario tocados por la unión de intervalos / días
    calendario tocados por la ventana (un fin a medianoche excluye ese día).
    Abiertos conservan el fin provisional del ETL: sus duraciones son censuradas,
    no estimaciones de duración definitiva. Pasar toda la historia necesaria al
    ETL con desde=None para conservar episodios iniciados antes de la ventana.

    indice = fraccion_dias_bloqueados * min(1, p90_dias / d_ref), en [0, 1].
    Sin episodios, duraciones e índice son cero y n_insuficiente permanece visible.
    Usa TODOS los candidatos geográficos como exposición posible; deduplica cada
    episodio dentro de cada tramo/ruta. No interpreta ambigüedad como certeza.
    Pooling contiene una alternativa por cada ruta de cada tramo insuficiente,
    con métricas de ruta y n_tramo visible; no elige arbitrariamente una ruta.
    """
    desde, hasta = pd.Timestamp(desde), pd.Timestamp(hasta)
    if cobertura_hasta is not None:
        cobertura = pd.Timestamp(cobertura_hasta)
        if pd.isna(cobertura) or cobertura.tz is not None:
            raise ValueError("cobertura_hasta debe ser una fecha local no nula")
        hasta = min(hasta, cobertura)
    if pd.isna(desde) or pd.isna(hasta) or desde.tz is not None or hasta.tz is not None or desde >= hasta:
        raise ValueError("Ventana inválida: desde < hasta, sin zona horaria")
    if type(min_n) is not int or min_n < 1:
        raise ValueError("min_n debe ser un entero positivo")
    if isinstance(d_ref, bool) or not math.isfinite(d_ref) or d_ref <= 0:
        raise ValueError("d_ref debe ser > 0 y finito")
    datos = episodios.copy()
    if datos.id_episodio.duplicated().any():
        raise ValueError("id_episodio debe ser único")
    for c in ("inicio", "fin"):
        datos[c] = pd.to_datetime(datos[c], format="mixed", errors="raise")
        if datos[c].isna().any() or datos[c].dt.tz is not None:
            raise ValueError("Intervalos deben tener fechas locales no nulas y fin provisional")
    if not datos.abierto.isin([True, False]).all():
        raise ValueError("abierto debe ser booleano")
    if not set(asignaciones.id_episodio) <= set(datos.id_episodio):
        raise ValueError("Asignación con episodio inexistente")
    if not set(asignaciones.id_tramo) <= set(catalogo.tramos.id):
        raise ValueError("Asignación con tramo inexistente")
    datos = datos[(datos.inicio < hasta) & (datos.fin > desde)].copy()
    if (datos.fin < datos.inicio).any():
        raise ValueError("Intervalo con fin anterior a inicio")
    datos = datos[datos.fin > datos.inicio].copy()
    datos["inicio"] = datos.inicio.clip(lower=desde)
    datos["fin"] = datos.fin.clip(upper=hasta)
    pares = asignaciones[["id_episodio", "id_tramo"]].drop_duplicates()
    def resumen(ids):
        return _resumen(datos[datos.id_episodio.isin(ids)], desde, hasta, min_n, d_ref)
    tramos = pd.DataFrame([dict(id_tramo=t, **resumen(pares.loc[pares.id_tramo == t, "id_episodio"]))
                           for t in sorted(catalogo.tramos.id)], columns=["id_tramo"] + METRICAS)
    rutas = pd.DataFrame([dict(id_ruta=r.id, **resumen(pares.loc[pares.id_tramo.isin(r.tramos), "id_episodio"]))
                          for r in catalogo.rutas.itertuples()], columns=["id_ruta"] + METRICAS)
    pooling = []
    for t in tramos.itertuples():
        if t.n_insuficiente:
            for r in catalogo.rutas.itertuples():
                if t.id_tramo in r.tramos:
                    pooling.append(dict(id_tramo=t.id_tramo, n_tramo=t.n_episodios,
                                        **rutas.loc[rutas.id_ruta == r.id].iloc[0].to_dict()))
    return tramos, rutas, pd.DataFrame(pooling, columns=["id_tramo", "n_tramo", "id_ruta"] + METRICAS)
