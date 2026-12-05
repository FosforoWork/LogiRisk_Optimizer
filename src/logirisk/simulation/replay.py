"""Replay de exposición real, con parámetros empresariales supuestos."""
from dataclasses import asdict
import numpy as np
import pandas as pd

from .engine import ejecutar
from .montecarlo import _entero, _resumir, _trazar, comparar, validar_procedencia, disponibilidad_episodios
from .series import validar_serie


def replay(params, serie, episodios, vinculos, ventana_dias=90):
    """Evalúa los tres escenarios sobre la ventana real de más días bloqueados.

    Desempate: ventana más reciente. Requiere historia de al menos ventana_dias;
    usa exactamente esa longitud, ignorando horizonte_dias de Params. Reinicia
    inventario y calendario de despachos al principio de la ventana; no infiere
    pedidos previos. Alternativas: uniformes fijos seed=0 (replay reproducible,
    no disponibilidad observada). id_replica=None. Devuelve (resultados, trazas),
    resultados incluye supuestos, tipo, nota, ventana, escenarios y comparacion; trazas incluye quiebres
    y origenes (join de quiebres con vínculos sin perder columnas de la fuente).
    """
    validar_serie(serie)
    validar_procedencia(serie)
    _entero(ventana_dias, 'ventana_dias')
    if ventana_dias > len(serie):
        raise ValueError('ventana_dias excede la historia')
    if episodios.id_episodio.duplicated().any():
        raise ValueError('id_episodio debe ser único')
    activos = {i for ids in serie.attrs.get('episodios_activos', {}).values() for i in ids}
    if not activos <= set(episodios.id_episodio):
        raise ValueError('serie refiere episodios inexistentes')
    if not set(vinculos.id_episodio) <= set(episodios.id_episodio):
        raise ValueError('vínculos con episodio inexistente')
    conteos = serie.any(axis=1).rolling(ventana_dias).sum()
    fin = np.flatnonzero(conteos.to_numpy() == conteos.max())[-1]
    inicio = fin-ventana_dias+1
    indices = np.arange(inicio, fin+1)[None, :]
    bloqueos = serie.to_numpy()[indices].any(axis=2)
    rng = np.random.default_rng(0)
    disponible = disponibilidad_episodios(serie, indices, rng)
    riesgo = rng.random((1, ventana_dias))
    escenarios, tablas = {}, []
    for e in (1, 2, 3):
        salida = ejecutar(params, bloqueos, e, disponible, riesgo)
        escenarios[e] = _resumir(salida, .95)
        escenarios[e].update(supuestos=asdict(params), tipo='estimacion_condicional')
        tablas.append(_trazar(params, serie, indices, salida, e, 1, replay=True))
    quiebres = pd.concat(tablas, ignore_index=True)
    quiebres['id_evento'] = quiebres.id_evento.astype('Int64')
    origenes = quiebres.merge(vinculos, left_on='id_evento', right_on='id_episodio', how='left')
    return dict(supuestos=asdict(params), tipo='estimacion_condicional',
                nota='peor ventana de exposición con inventario reiniciado al inicio (sin pipeline previo); sesgo: optimista en los primeros L días, peor caso por selección',
                ventana=dict(tipo='medicion_historica', desde=serie.index[inicio], hasta=serie.index[fin]+pd.Timedelta(days=1),
                             dias_bloqueados=int(conteos.iloc[fin])),
                escenarios=escenarios, comparacion=comparar(*(escenarios[e] for e in (1, 2, 3)))), dict(quiebres=quiebres, origenes=origenes)
