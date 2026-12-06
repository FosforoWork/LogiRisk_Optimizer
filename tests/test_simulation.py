"""Pruebas sintéticas offline de exposición, política y trazabilidad."""
from dataclasses import fields, replace
import time

import numpy as np
import pandas as pd
import pytest

from logirisk.geo.routes import Catalogo
from logirisk.risk.metrics import calcular_metricas
from logirisk.simulation import Params, serie_diaria, simular, comparar, replay
from logirisk.simulation.engine import ejecutar
from logirisk.simulation.montecarlo import COLUMNAS_QUIEBRES, muestrear_indices
from logirisk.simulation.replay import COLUMNAS_DIARIO


def historia():
    episodios = pd.DataFrame(dict(id_episodio=[11, 12, 13],
        inicio=pd.to_datetime(['2024-01-03', '2024-01-03 12:00', '2024-01-10'], format='mixed'),
        fin=pd.to_datetime(['2024-01-06', '2024-01-05', '2024-01-14']), abierto=[False]*3))
    asignaciones = pd.DataFrame(dict(id_episodio=[11, 12, 13], id_tramo=['a', 'b', 'a']))
    catalogo = Catalogo(pd.DataFrame({'id': ['a', 'b']}), pd.DataFrame([{'id': 'r', 'tramos': ['a', 'b']}]))
    serie = serie_diaria(episodios, asignaciones, catalogo, 'r', '2024-01-01', '2024-01-21')
    vinculos = pd.DataFrame({'id_episodio': [11, 11, 12, 13], 'fecha_reporte': ['fuente1', 'fuente2', 'fuente3', 'fuente4']})
    return serie, episodios, vinculos, asignaciones, catalogo


def test_serie_calendario_y_metricas():
    s, e, _, a, c = historia()
    assert s.index.tz is None and list(s.columns) == ['a', 'b']
    assert s.loc['2024-01-05', 'a'] and not s.loc['2024-01-06', 'a']
    assert s.attrs['episodios_activos'][pd.Timestamp('2024-01-03')] == (11, 12)
    assert s.attrs['duraciones_h'][pd.Timestamp('2024-01-03'), 12] == 12
    _, rutas, _ = calcular_metricas(e, a, c, desde=s.index[0], hasta='2024-01-21')
    assert s.any(axis=1).sum() == rutas.iloc[0].dias_bloqueados
    # Todos los candidatos, duplicados deduplicados y episodio puntual sin corte.
    a = pd.concat([a, pd.DataFrame({'id_episodio': [11, 11], 'id_tramo': ['b', 'b']})])
    e.loc[e.id_episodio == 13, 'fin'] = e.loc[e.id_episodio == 13, 'inicio']
    s = serie_diaria(e, a, c, 'r', '2024-01-03 18:00', '2024-01-10')
    assert s.loc['2024-01-05', 'b']
    assert s.attrs['eventos_por_tramo'][pd.Timestamp('2024-01-03')]['b'] == (12, 11)
    assert s.attrs['duraciones_h'][pd.Timestamp('2024-01-03'), 11] == 6


def test_politica_manual_retencion_y_sin_backorder():
    p = Params(demanda_diaria_t=10, stock_inicial_t=20, lead_time_dias=2, horizonte_dias=7,
               stock_seguridad_t=0, costo_quiebre_usd_por_t=3, costo_mantener_usd_por_t_dia=1)
    # Arribos previstos días 2,4,6; dos pedidos retenidos llegan juntos el día 5.
    b = np.array([[False, False, True, True, True, False, False]])
    x = ejecutar(p, b, 2, np.ones_like(b, dtype=float), np.ones_like(b, dtype=float))
    np.testing.assert_array_equal(x['llegadas'], [[0, 0, 0, 0, 0, 40, 20]])
    np.testing.assert_array_equal(x['faltantes'], [[0, 0, 10, 10, 10, 0, 0]])
    np.testing.assert_array_equal(x['inventarios'], [[10, 0, 0, 0, 0, 30, 40]])
    assert x['costos'].sum() == 170
    assert x['deficit_pico_t'][0] == 30
    p = replace(p, stock_seguridad_t=30)
    assert ejecutar(p, b, 2, b, b)['faltantes'].sum() == 0
    assert ejecutar(p, b, 1, b, b)['faltantes'].sum() == 0


def test_desvio_regla_estricta_riesgo_y_costo_diario():
    p = Params(stock_inicial_t=1, lead_time_dias=1, demanda_diaria_t=1,
               stock_seguridad_mitigado_t=0, usar_alternativa=True,
               p_alternativa_disponible=1, costo_quiebre_usd_por_t=10,
               costo_extra_alternativa_usd_por_dia=2)
    b = np.ones((2, 4), dtype=bool)
    u = np.zeros((2, 4))
    x = ejecutar(p, b, 3, u, u)
    assert x['faltantes'].sum() == 0 and x['costos'].sum() == 12
    assert ejecutar(replace(p, p_bloqueo_alternativa=1), b, 3, u, u)['faltantes'].sum() == 6
    assert ejecutar(replace(p, costo_extra_alternativa_usd_por_dia=10), b, 3, u, u)['faltantes'].sum() == 6
    assert ejecutar(p, b, 2, u, u)['faltantes'].sum() == 6


def test_bootstrap_consecutivo_conjunto():
    indices = muestrear_indices(20, 25, 30, 4, np.random.default_rng(12))
    for inicio in range(0, 25, 4):
        assert (np.diff(indices[:, inicio:min(inicio+4, 25)], axis=1) % 20 == 1).all()
    valores = np.array([[i % 2 == 0, i % 2 != 0] for i in range(20)])
    muestra = valores[indices]
    assert (muestra[:, :, 0] != muestra[:, :, 1]).all()
    assert (np.diff(muestrear_indices(20, 20, 1, 20, np.random.default_rng(0)), axis=1) % 20 == 1).all()


def test_simulacion_pareada_reproducible_cuantil_y_trazas():
    s, *_ = historia()
    p = Params(demanda_diaria_t=1, stock_inicial_t=2, lead_time_dias=2,
               horizonte_dias=60, stock_seguridad_mitigado_t=8, usar_alternativa=True,
               p_alternativa_disponible=1, costo_extra_alternativa_usd_por_dia=0,
               costo_mantener_usd_por_t_dia=0)
    resultados = {}
    for e in (1, 2, 3):
        resultados[e], t = simular(p, s, e, 120, 4, 8, max_replicas_traza=3)
        if e == 2:
            trazas = t
        if e == 3:
            pd.testing.assert_frame_equal(t['dias_historicos'], trazas['dias_historicos'])
    b, h, m = (resultados[e] for e in (1, 2, 3))
    assert b['probabilidad_quiebre'] == 0
    assert (h['replicas'].costo_usd >= b['replicas'].costo_usd).all()
    assert (m['replicas'].costo_usd <= h['replicas'].costo_usd).all()
    assert comparar(b, h, m)['ahorro_mitigacion_usd'] >= 0
    igual, ti = simular(p, s, 2, 120, 4, 8, max_replicas_traza=3)
    pd.testing.assert_frame_equal(h['replicas'], igual['replicas'])
    pd.testing.assert_frame_equal(trazas['quiebres'], ti['quiebres'])
    otra, _ = simular(p, s, 2, 120, 4, 9)
    assert not h['replicas'].equals(otra['replicas'])
    recomendado = h['stock_seguridad_recomendado_t']
    assert (h['replicas'].deficit_pico_t <= recomendado+1e-10).mean() >= .95
    cubierto, _ = simular(replace(p, stock_seguridad_t=recomendado), s, 2, 120, 4, 8)
    assert cubierto['probabilidad_quiebre'] <= .05+1e-10
    q = trazas['quiebres']
    assert list(q.columns) == COLUMNAS_QUIEBRES
    assert set(q.id_evento.dropna()) <= {11, 12, 13} and q.id_evento.notna().any()
    assert q.id_replica.max() < 3 and q.atribucion_multiple.any()
    for row in q[q.id_evento.notna()].itertuples():
        d = row.dia
        real = trazas['dias_historicos'].iloc[row.id_replica, d]
        assert row.dia_historico == real
        assert row.id_evento in s.attrs['eventos_por_tramo'][real][row.tramo]
    sin, t = simular(p, s, 2, 10, 4, max_replicas_traza=0)
    assert t['quiebres'].empty and len(sin['replicas']) == 10


def test_replay_ventana_reciente_determinista_origenes():
    s, e, v, *_ = historia()
    p = Params(stock_inicial_t=1, lead_time_dias=1, horizonte_dias=365)
    r, t = replay(p, s, e, v, ventana_dias=3)
    assert r['ventana'] == dict(tipo='medicion_historica', desde=pd.Timestamp('2024-01-11'), hasta=pd.Timestamp('2024-01-14'), dias_bloqueados=3)
    assert t['quiebres'].id_replica.isna().all()
    assert set(t['quiebres'].id_evento.dropna()) == {13}
    assert 'fuente4' in set(t['origenes'].fecha_reporte.dropna())
    r2, t2 = replay(p, s, e, v, ventana_dias=3)
    assert r['ventana'] == r2['ventana']
    for esc in (1, 2, 3):
        pd.testing.assert_frame_equal(r['escenarios'][esc]['replicas'], r2['escenarios'][esc]['replicas'])
    pd.testing.assert_frame_equal(t['origenes'], t2['origenes'])
    # Incluye ambos episodios y todas las filas de origen, sin sumar doble costo.
    _, t = replay(p, s.iloc[:8], e, v, ventana_dias=5)
    assert {11, 12} <= set(t['quiebres'].id_evento.dropna())
    assert {'fuente1', 'fuente2', 'fuente3'} <= set(t['origenes'].fecha_reporte.dropna())


@pytest.mark.parametrize('campo', [f.name for f in fields(Params)])
def test_validacion_todos_campos(campo):
    malos = [None, '2', -1, float('nan'), float('inf'), True]
    if campo == 'usar_alternativa':
        malos = [None, 0, 1, 'True']
    if campo in ('lead_time_dias', 'horizonte_dias'):
        malos += [0, 1.5]
    if campo.startswith('p_'):
        malos += [1.01]
    for malo in malos:
        with pytest.raises(ValueError, match=campo):
            Params(**{campo: malo})


@pytest.mark.parametrize('opciones', [dict(escenario=0), dict(escenario=True), dict(n_replicas=0),
    dict(longitud_bloque=0), dict(longitud_bloque=21), dict(seed=-1), dict(q=1.1),
    dict(q=float('nan')), dict(max_replicas_traza=-1)])
def test_validacion_simular(opciones):
    s, *_ = historia()
    kwargs = dict(escenario=2, longitud_bloque=4)
    kwargs.update(opciones)
    with pytest.raises(ValueError):
        simular(Params(), s, **kwargs)


def test_errores_serie_y_replay():
    s, e, v, a, c = historia()
    for malo in (s.iloc[::2], s.astype(int), s.iloc[:0], s.set_axis(s.index.tz_localize('UTC'))):
        with pytest.raises(ValueError):
            simular(Params(), malo, 2)
    for dias in (0, 21, True):
        with pytest.raises(ValueError):
            replay(Params(), s, e, v, dias)
    with pytest.raises(ValueError):
        serie_diaria(e, a, c, 'ausente', '2024-01-01', '2024-02-01')
    with pytest.raises(ValueError):
        replay(Params(), s, e.iloc[:1], v, 3)


def test_rendimiento_1000_por_365():
    s, *_ = historia()
    inicio = time.perf_counter()
    r, _ = simular(Params(), s, 2, max_replicas_traza=0)
    assert len(r['replicas']) == 1000
    # Margen holgado para CI; medición real reportada aparte.
    assert time.perf_counter()-inicio < 10


def test_stock_recomendado_normaliza_cero_negativo():
    from logirisk.simulation.montecarlo import _resumir
    salida = dict(costos=np.zeros((1, 1)), faltantes=np.zeros((1, 1)),
                  deficit_pico_t=np.array([-0.0]))
    recomendado = _resumir(salida, .95)['stock_seguridad_recomendado_t']
    assert recomendado == pytest.approx(0.0)
    assert not np.signbit(recomendado)


def test_disponibilidad_persistente_simultanea_y_pareada(monkeypatch):
    from logirisk.simulation.montecarlo import disponibilidad_episodios
    s = pd.DataFrame(True, index=pd.date_range('2024-01-01', periods=10), columns=['a'])
    s.attrs = dict(episodios_activos={d: (1,) for d in s.index},
                   eventos_por_tramo={d: {'a': (1,)} for d in s.index})
    indices = np.tile(np.arange(10), (10000, 1))
    u = disponibilidad_episodios(s, indices, np.random.default_rng(4))
    assert ((u < .12).any(axis=1).mean()) == pytest.approx(.12, abs=.01)
    assert (u == u[:, :1]).all()
    class Fijo:
        def random(self, shape):
            return np.tile([.1, .12], (shape[0], 1))
    s.attrs['episodios_activos'][s.index[1]] = (1, 2)
    v = disponibilidad_episodios(s, indices[:1], Fijo())
    assert v[0, 0] < .12 and not v[0, 1] < .12
    import importlib
    modulo = importlib.import_module('logirisk.simulation.montecarlo')
    real = modulo.ejecutar
    capturas = []
    def capturar(p, b, e, u, r):
        capturas.append((u.copy(), r.copy()))
        return real(p, b, e, u, r)
    monkeypatch.setattr(modulo, 'ejecutar', capturar)
    for e in (2, 3):
        simular(Params(usar_alternativa=True), s, e, 20, 10, 3)
    for a, b in zip(*capturas):
        np.testing.assert_array_equal(a, b)


def test_procedencia_requerida_y_replay_nulos():
    s, e, v, *_ = historia()
    sin = s.copy()
    sin.attrs = {}
    for accion in (lambda: replay(Params(), sin, e, v, 3),
                   lambda: simular(Params(), sin, 2, longitud_bloque=4),
                   lambda: simular(Params(usar_alternativa=True), sin, 3,
                                   longitud_bloque=4, max_replicas_traza=0)):
        with pytest.raises(ValueError, match='attrs.*episodios_activos.*eventos_por_tramo'):
            accion()
    simular(Params(), sin, 2, longitud_bloque=4, max_replicas_traza=0)
    libre = s.copy()
    libre.loc[:, :] = False
    libre.attrs = {}
    r, t = replay(Params(stock_inicial_t=0, lead_time_dias=30), libre, e, v, 3)
    assert t['quiebres'].id_evento.isna().all()
    assert str(t['quiebres'].id_evento.dtype) == 'Int64'
    assert t['quiebres'].dia.tolist() == [0, 1, 2, 0, 1, 2]
    assert t['quiebres'].dia_historico.notna().all()
    assert r['tipo'] == 'estimacion_condicional' and r['supuestos']['lead_time_dias'] == 30


def test_limites_inventario_extra_y_umbral():
    p = Params(stock_inicial_t=0, lead_time_dias=2, horizonte_dias=7,
               usar_alternativa=True, stock_seguridad_mitigado_t=0,
               p_alternativa_disponible=.12, costo_extra_alternativa_usd_por_dia=2,
               costo_mantener_usd_por_t_dia=0)
    b = np.ones((1, 7), dtype=bool)
    u = np.ones((1, 7)); u[0, 5] = 0
    x = ejecutar(p, b, 3, u, np.ones((1, 7)))
    assert x['llegadas'][0, 5] == 4  # dos pedidos, un extra
    assert x['costos'].sum() == x['faltantes'].sum()*100+2
    assert ejecutar(p, b, 3, np.full((1, 7), .12), u)['llegadas'].sum() == 0
    assert ejecutar(p, b, 1, u, u)['faltantes'].sum() == 2
    s, *_ = historia()
    for q in (0, 1):
        r, _ = simular(p, s, 2, 15, 4, q=q)
        esperado = (r['replicas'].deficit_pico_t.min() if q == 0 else r['replicas'].deficit_pico_t.max())
        assert r['stock_seguridad_recomendado_t'] == esperado
    p = replace(p, demanda_diaria_t=.35, horizonte_dias=17, lead_time_dias=30)
    r, _ = simular(p, s, 2, 1, len(s), q=1)
    r, _ = simular(replace(p, stock_seguridad_t=r['stock_seguridad_recomendado_t']), s, 2, 1, len(s))
    assert r['probabilidad_quiebre'] == 0 and r['replicas'].dias_quiebre.iloc[0] == 0


def test_mantener_puede_hacer_mitigacion_mas_cara_y_enteros_numpy():
    s, *_ = historia()
    p = Params(stock_inicial_t=100, costo_mantener_usd_por_t_dia=100,
               lead_time_dias=np.int64(7), horizonte_dias=np.int64(10))
    h, _ = simular(p, s, np.int64(2), np.int64(1), np.int64(20), np.int64(0), max_replicas_traza=np.int64(0))
    m, _ = simular(p, s, 3, 1, 20, 0)
    assert h['probabilidad_quiebre'] == m['probabilidad_quiebre'] == 0
    assert m['costo_esperado_usd'] > h['costo_esperado_usd']
    assert Params().costo_mantener_usd_por_t_dia == .5


def test_trazas_costos_sin_doble_suma():
    s, e, v, *_ = historia()
    p = Params(stock_inicial_t=0, lead_time_dias=3, costo_mantener_usd_por_t_dia=0)
    _, t = replay(p, s.iloc[:8], e, v, 8)
    q = t['quiebres']
    assert q.id_evento.isna().any()
    assert (q.costo == q.unidades_faltantes*p.costo_quiebre_usd_por_t).all()
    unicos = q.drop_duplicates('id_quiebre')
    assert not unicos.duplicated(['escenario', 'id_replica', 'dia']).any()
    assert unicos.costo.sum() == t['origenes'].drop_duplicates('id_quiebre').costo.sum()


@pytest.mark.parametrize('p, ventana', [
    (Params(stock_inicial_t=1, lead_time_dias=1, usar_alternativa=True, p_alternativa_disponible=1), 3),
    (Params(stock_inicial_t=2, lead_time_dias=2, demanda_diaria_t=1.5, costo_mantener_usd_por_t_dia=.7), 5),
])
def test_replay_diario_cuadra_con_resumenes_y_trazas(p, ventana):
    """La tabla diaria no inventa nada: debe reproducir costos, faltantes, quiebres e inventario."""
    s, e, v, *_ = historia()
    r, t = replay(p, s, e, v, ventana_dias=ventana)
    d, q = t['diario'], t['quiebres']
    assert list(d.columns) == COLUMNAS_DIARIO and len(d) == 3 * ventana
    for esc in (1, 2, 3):
        x = d[d.escenario == esc].reset_index(drop=True)
        fila = r['escenarios'][esc]['replicas'].iloc[0]
        assert x.dia.tolist() == list(range(ventana))
        assert x.costo_usd.sum() == pytest.approx(fila.costo_usd)
        assert x.faltante_t.sum() == pytest.approx(fila.unidades_faltantes)
        assert (x.faltante_t > 1e-9).sum() == fila.dias_quiebre
        assert set(x.dia[x.faltante_t > 1e-9]) == set(q[q.escenario == esc].dia)
        previo = np.r_[t['inventario_inicial_t'][esc], x.inventario_t.to_numpy()[:-1]]
        np.testing.assert_allclose(x.inventario_t, previo + x.arribo_t - p.demanda_diaria_t + x.faltante_t, atol=1e-9)
        esperado = [p.demanda_diaria_t * p.lead_time_dias if i > 0 and i % p.lead_time_dias == 0 else 0 for i in range(ventana)]
        assert x.pedido_liberado_t.tolist() == esperado
        assert (x.pendiente_t >= 0).all()
        assert x.pendiente_t.iloc[-1] == pytest.approx(x.pedido_liberado_t.sum() - x.arribo_t.sum())
        np.testing.assert_allclose(x.costo_quiebre_usd + x.costo_mantener_usd + x.costo_alternativa_usd, x.costo_usd)
        assert (x.bloqueo_aplicado == (x.bloqueado_historico if esc != 1 else False)).all()
        assert x.uso_alternativa.any() == (esc == 3 and p.usar_alternativa)
        assert x.dia_historico.is_monotonic_increasing and x.dia_historico.is_unique
    assert t['inventario_inicial_t'] == {1: p.stock_inicial_t + p.stock_seguridad_t, 2: p.stock_inicial_t + p.stock_seguridad_t,
                                         3: p.stock_inicial_t + p.stock_seguridad_mitigado_t}


def test_engine_desvios_marca_el_dia_pagado_aun_con_costo_cero():
    p = Params(stock_inicial_t=0, stock_seguridad_mitigado_t=0, lead_time_dias=1, usar_alternativa=True,
               p_alternativa_disponible=1, costo_extra_alternativa_usd_por_dia=0)
    b = np.ones((1, 2), dtype=bool)
    out = ejecutar(p, b, 3, np.zeros((1, 2)), np.ones((1, 2)))
    assert out['desvios'].dtype == bool and out['desvios'][0].tolist() == [False, True]
    assert not ejecutar(p, b, 2, np.zeros((1, 2)), np.ones((1, 2)))['desvios'].any()
