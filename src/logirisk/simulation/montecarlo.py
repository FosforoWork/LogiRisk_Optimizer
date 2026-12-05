"""Bootstrap conjunto y estimaciones condicionales, sin dependencias externas."""
import math
from dataclasses import asdict
from numbers import Integral
import numpy as np
import pandas as pd

from .engine import ejecutar
from .series import validar_serie

COLUMNAS_QUIEBRES = ['id_quiebre', 'escenario', 'id_replica', 'dia', 'id_evento',
                    'tramo', 'duracion_h', 'unidades_faltantes', 'costo', 'atribucion_multiple', 'dia_historico']


def _entero(valor, nombre, minimo=1):
    if (isinstance(valor, bool) or not isinstance(valor, Integral)) or valor < minimo:
        raise ValueError(f'{nombre} debe ser entero >= {minimo}')


def muestrear_indices(n_dias, horizonte, n_replicas, longitud_bloque, rng):
    """Bootstrap circular: inicios uniformes entre todos los días; sólo se trunca el último bloque concatenado. Salida réplica×día.
    Longitudes mayores que la historia se rechazan, no se reducen silenciosamente.
    """
    for v, nombre in ((n_dias, 'n_dias'), (horizonte, 'horizonte'),
                      (n_replicas, 'n_replicas'), (longitud_bloque, 'longitud_bloque')):
        _entero(v, nombre)
    if longitud_bloque > n_dias:
        raise ValueError('longitud_bloque excede la historia')
    inicios = rng.integers(0, n_dias,
                          size=(n_replicas, math.ceil(horizonte/longitud_bloque)))
    return ((inicios[:, :, None]+np.arange(longitud_bloque)) % n_dias).reshape(n_replicas, -1)[:, :horizonte]


def validar_procedencia(serie, requerida=True):
    """Los bloqueos requieren metadatos para atribución y desvíos por episodio."""
    if not requerida:
        return
    for dia in serie.index[serie.any(axis=1)]:
        if (not serie.attrs.get('episodios_activos', {}).get(dia)
                or not serie.attrs.get('eventos_por_tramo', {}).get(dia)):
            raise ValueError('serie bloqueada requiere attrs episodios_activos y eventos_por_tramo completos')


def disponibilidad_episodios(serie, indices, rng):
    """Un uniforme por réplica/episodio; máximo implementa TODOS con u < p.

    Se generan sobre la historia completa incluso en replay, seed fijo 0.
    Sin procedencia (sólo permitido sin trazas ni desvíos) no hay disponibilidad.
    """
    activos = serie.attrs.get('episodios_activos', {})
    ids = list(dict.fromkeys(i for dia in serie.index for i in activos.get(dia, ())))
    uniformes = rng.random((len(indices), len(ids)))
    posiciones = {ident: j for j, ident in enumerate(ids)}
    diarios = np.ones((len(indices), len(serie)))
    for d, dia in enumerate(serie.index):
        columnas = [posiciones[i] for i in activos.get(dia, ())]
        if columnas:
            diarios[:, d] = uniformes[:, columnas].max(axis=1)
    return np.take_along_axis(diarios, indices, axis=1)


def _resumir(salida, q):
    replicas = pd.DataFrame(dict(costo_usd=salida['costos'].sum(axis=1),
                                dias_quiebre=(salida['faltantes'] > 1e-9).sum(axis=1),
                                unidades_faltantes=salida['faltantes'].sum(axis=1),
                                deficit_pico_t=salida['deficit_pico_t']))
    return dict(costo_esperado_usd=float(replicas.costo_usd.mean()),
                costo_p95_usd=float(replicas.costo_usd.quantile(.95)),
                probabilidad_quiebre=float((replicas.dias_quiebre > 0).mean()),
                dias_quiebre_p50=float(replicas.dias_quiebre.quantile(.5)),
                dias_quiebre_p95=float(replicas.dias_quiebre.quantile(.95)),
                stock_seguridad_recomendado_t=float(replicas.deficit_pico_t.quantile(q, interpolation='higher')) + 0.0,
                q_stock=q, replicas=replicas)


def _trazar(params, serie, indices, salida, escenario, max_replicas, *, replay=False):
    """Una fila por par episodio/tramo activo en el día histórico muestreado.

    Faltantes y costo se REPITEN en atribución múltiple: no sumar esas filas.
    id_quiebre identifica un día/réplica/escenario único; deduplicar por él.
    La exposición del día no demuestra causalidad: sin activos, evento/tramo
    son nulos (p.ej. insuficiencia inicial o efecto diferido del corte).
    duracion_h son horas del episodio dentro del día histórico, no duración
    estimada del quiebre. Sin procedencia se conserva nulo; no se inventan IDs.
    """
    filas = []
    eventos = serie.attrs.get('eventos_por_tramo', {})
    duraciones = serie.attrs.get('duraciones_h', {})
    for r, d in np.argwhere(salida['faltantes'][:max_replicas] > 1e-9):
        historico = serie.index[indices[r, d]]
        pares = [(ident, tramo) for tramo, ids in eventos.get(historico, {}).items() for ident in ids] if escenario != 1 else []
        pares = list(dict.fromkeys(pares)) or [(None, None)]
        for ident, tramo in pares:
            filas.append(dict(id_quiebre=f'{escenario}:{r}:{d}', escenario=escenario,
                              id_replica=None if replay else int(r),
                              dia=int(d), dia_historico=historico,
                              id_evento=ident, tramo=tramo,
                              duracion_h=duraciones.get((historico, ident), np.nan),
                              unidades_faltantes=float(salida['faltantes'][r, d]),
                              costo=float(salida['faltantes'][r, d]*params.costo_quiebre_usd_por_t),
                              atribucion_multiple=len(pares) > 1))
    return pd.DataFrame(filas, columns=COLUMNAS_QUIEBRES)


def simular(params, serie, escenario, n_replicas=1000, longitud_bloque=14, seed=0,
            *, q=0.95, max_replicas_traza=50):
    """Devuelve (resumen con tabla replicas, trazas con tabla quiebres).

    Escenarios 1/2/3: base, histórico, mitigación. Mismo seed y argumentos
    producen EXACTAMENTE los mismos bloques en 2 y 3. Primero se muestrean
    índices conjuntos de todos los tramos; después se generan uniformes.
    Disponibilidad estable por réplica/episodio; todos los activos deben permitirla.
    Riesgo alternativo estable por réplica/día histórico.
    Los tramos no se muestrean independientemente. Cortes pueden truncarse en
    bordes de bloques: no se preserva dependencia más allá de su longitud.

    Stock recomendado: cuantil empírico q (orden estadístico superior, garantiza
    cobertura >=q) del déficit pico definido en engine.ejecutar, seguridad TOTAL
    adicional al stock_inicial, no incremento sobre la seguridad configurada.
    Trazas limitadas a primeras max_replicas_traza; métricas usan todas.
    dias_historicos permite mapear día simulado → día real, sin replicar eventos.
    """
    validar_serie(serie)
    if isinstance(escenario, bool) or not isinstance(escenario, Integral) or escenario not in (1, 2, 3):
        raise ValueError('escenario debe ser 1, 2 o 3')
    _entero(max_replicas_traza, 'max_replicas_traza', 0)
    validar_procedencia(serie, max_replicas_traza > 0 or
                        (escenario == 3 and params.usar_alternativa and params.p_alternativa_disponible > 0))
    if isinstance(q, bool) or not isinstance(q, (int, float)) or not math.isfinite(q) or not 0 <= q <= 1:
        raise ValueError('q debe estar en [0, 1]')
    _entero(seed, 'seed', 0)
    rng = np.random.default_rng(seed)
    indices = muestrear_indices(len(serie), params.horizonte_dias, n_replicas, longitud_bloque, rng)
    bloqueos = serie.to_numpy()[indices].any(axis=2)
    disponibilidad = disponibilidad_episodios(serie, indices, rng)
    riesgo = np.take_along_axis(rng.random((n_replicas, len(serie))), indices, axis=1)
    salida = ejecutar(params, bloqueos, escenario, disponibilidad, riesgo)
    dias = pd.DataFrame(serie.index.to_numpy()[indices[:max_replicas_traza]])
    resumen = _resumir(salida, q)
    resumen.update(supuestos=asdict(params), tipo='estimacion_condicional')
    return resumen, dict(quiebres=_trazar(params, serie, indices, salida, escenario, max_replicas_traza),
                                    dias_historicos=dias)


def comparar(base, historico, mitigado):
    """Diferencias de costos esperados USD; pasar resultados con bloques pareados.
    Riesgo residual es diferencia económica, puede ser negativa o incluir costo
    de mantener más stock. No es una probabilidad ni garantía de ahorro.
    """
    return dict(costo_interrupcion_usd=historico['costo_esperado_usd']-base['costo_esperado_usd'],
                ahorro_mitigacion_usd=historico['costo_esperado_usd']-mitigado['costo_esperado_usd'],
                riesgo_residual_usd=mitigado['costo_esperado_usd']-base['costo_esperado_usd'])
