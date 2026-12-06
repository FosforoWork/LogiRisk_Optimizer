"""Replay de exposición real, con parámetros empresariales supuestos."""
from dataclasses import asdict
import numpy as np
import pandas as pd

from .engine import ejecutar
from .montecarlo import _entero, _resumir, _trazar, comparar, validar_procedencia, disponibilidad_episodios
from .series import validar_serie


COLUMNAS_DIARIO = ['escenario', 'dia', 'dia_historico', 'bloqueado_historico', 'bloqueo_aplicado',
                   'uso_alternativa', 'pedido_liberado_t', 'arribo_t', 'pendiente_t', 'inventario_t',
                   'faltante_t', 'costo_quiebre_usd', 'costo_mantener_usd', 'costo_alternativa_usd', 'costo_usd']


def inventario_inicial(params, escenario):
    """Stock con que arranca el escenario: inicial más seguridad (mitigada sólo en 3)."""
    seguridad = params.stock_seguridad_mitigado_t if escenario == 3 else params.stock_seguridad_t
    return float(params.stock_inicial_t + seguridad)


def _diario(params, serie, indices, bloqueos, salida, escenario):
    """Trayectoria diaria de la única réplica del replay, reconstruida desde la salida del motor.

    No recalcula decisiones: inventario, arribos, faltantes, desvíos y costos son los del motor.
    El pedido liberado y el saldo pendiente repiten, en el mismo orden de operaciones que
    engine.ejecutar, el calendario de pedidos (d>0 y d%L==0, demanda*L cada uno), así que
    pendiente_t es exacto. bloqueo_aplicado es falso en el escenario 1: el motor ignora los
    bloqueos históricos allí. Todo salvo dia_historico y bloqueado_historico es estimación condicional.
    """
    horizonte = indices.shape[1]
    arribo = salida['llegadas'][0]
    faltante = salida['faltantes'][0]
    inventario = salida['inventarios'][0]
    desvio = salida['desvios'][0]
    pedido = np.zeros(horizonte)
    pendiente = np.zeros(horizonte)
    saldo = 0.0
    for d in range(horizonte):
        if d > 0 and d % params.lead_time_dias == 0:
            pedido[d] = params.demanda_diaria_t * params.lead_time_dias
            saldo += pedido[d]
        saldo -= arribo[d]
        pendiente[d] = saldo
    historico = bloqueos[0].astype(bool)
    return pd.DataFrame(dict(
        escenario=escenario, dia=np.arange(horizonte), dia_historico=serie.index[indices[0]],
        bloqueado_historico=historico, bloqueo_aplicado=historico if escenario != 1 else np.zeros(horizonte, dtype=bool),
        uso_alternativa=desvio.astype(bool), pedido_liberado_t=pedido, arribo_t=arribo,
        pendiente_t=pendiente, inventario_t=inventario, faltante_t=faltante,
        costo_quiebre_usd=faltante * params.costo_quiebre_usd_por_t,
        costo_mantener_usd=inventario * params.costo_mantener_usd_por_t_dia,
        costo_alternativa_usd=desvio * params.costo_extra_alternativa_usd_por_dia,
        costo_usd=salida['costos'][0]), columns=COLUMNAS_DIARIO)


def replay(params, serie, episodios, vinculos, ventana_dias=90):
    """Evalúa los tres escenarios sobre la ventana real de más días bloqueados.

    Desempate: ventana más reciente. Requiere historia de al menos ventana_dias;
    usa exactamente esa longitud, ignorando horizonte_dias de Params. Reinicia
    inventario y calendario de despachos al principio de la ventana; no infiere
    pedidos previos. Alternativas: uniformes fijos seed=0 (replay reproducible,
    no disponibilidad observada). id_replica=None. Devuelve (resultados, trazas),
    resultados incluye supuestos, tipo, nota, ventana, escenarios y comparacion; trazas incluye quiebres
    y origenes (join de quiebres con vínculos sin perder columnas de la fuente), diario (una fila por
    escenario y día con inventario, pedidos, arribos, faltantes y costos) e inventario_inicial_t por escenario.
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
    escenarios, tablas, diarios, iniciales = {}, [], [], {}
    for e in (1, 2, 3):
        salida = ejecutar(params, bloqueos, e, disponible, riesgo)
        escenarios[e] = _resumir(salida, .95)
        escenarios[e].update(supuestos=asdict(params), tipo='estimacion_condicional')
        tablas.append(_trazar(params, serie, indices, salida, e, 1, replay=True))
        diarios.append(_diario(params, serie, indices, bloqueos, salida, e))
        iniciales[e] = inventario_inicial(params, e)
    quiebres = pd.concat(tablas, ignore_index=True)
    quiebres['id_evento'] = quiebres.id_evento.astype('Int64')
    origenes = quiebres.merge(vinculos, left_on='id_evento', right_on='id_episodio', how='left')
    return dict(supuestos=asdict(params), tipo='estimacion_condicional',
                nota='peor ventana de exposición con inventario reiniciado al inicio (sin pipeline previo); sesgo: optimista en los primeros L días, peor caso por selección',
                ventana=dict(tipo='medicion_historica', desde=serie.index[inicio], hasta=serie.index[fin]+pd.Timedelta(days=1),
                             dias_bloqueados=int(conteos.iloc[fin])),
                escenarios=escenarios, comparacion=comparar(*(escenarios[e] for e in (1, 2, 3)))), dict(
        quiebres=quiebres, origenes=origenes, diario=pd.concat(diarios, ignore_index=True), inventario_inicial_t=iniciales)
