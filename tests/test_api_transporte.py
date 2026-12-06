"""Contrato HTTP del replay de transporte sin cambiar inventario ni tracking legado."""
import pytest

from api_cliente import pedir
from test_api_http import api, comprobar


def solicitud(sha, **cambios):
    return dict(sha256=sha, inicio='2024-01-01T00:00:00-04:00',
                duracion_s=3600., n_camiones=2, escalon_s=60., intervalo_s=120,
                ruido_m=0., transporte=dict(costo_km_usd=1., costo_espera_usd_h=10.),
                **cambios)


@pytest.mark.parametrize('transporte', [
    {}, {'costo_km_usd': 1.}, {'costo_espera_usd_h': 10.},
    {'costo_km_usd': -1., 'costo_espera_usd_h': 10.},
    {'costo_km_usd': 1., 'costo_espera_usd_h': -1.},
    {'costo_km_usd': 1., 'costo_espera_usd_h': 10., 'residual_media_h': 50., 'residual_p90_h': 1.},
    {'costo_km_usd': 1., 'costo_espera_usd_h': 10., 'reevaluacion_h': 0.},
    {'costo_km_usd': 1., 'costo_espera_usd_h': 10., 'penalizacion_retraso_usd_h': -1.},
    {'costo_km_usd': 1., 'costo_espera_usd_h': 10., 'plazo_entrega_h': -1.},
    {'costo_km_usd': 1., 'costo_espera_usd_h': 10., 'demanda_diaria_t': 1.},
])
@pytest.mark.parametrize('ruta', ['/tracking/posiciones', '/tracking/corte'])
def test_validacion_costos_transporte_http(api, transporte, ruta):
    body = solicitud(api[2]); body['transporte'] = transporte
    comprobar(pedir(api[0], 'POST', ruta, body), 422)


@pytest.mark.parametrize('ruta', ['/tracking/posiciones', '/tracking/corte'])
def test_politica_desconocida_rechazada(api, ruta):
    comprobar(pedir(api[0], 'POST', ruta, solicitud(api[2], politica='omnisciente')), 422)


def test_posiciones_paginadas_con_metadatos_de_viaje(api):
    app, _, sha = api
    body = solicitud(sha, politica='esperar', limit=2)
    primera = comprobar(pedir(app, 'POST', '/tracking/posiciones', body))['datos']
    assert primera['modo'] == 'transporte'
    assert len(primera['filas']) == 2 and primera['hay_mas']
    assert len(primera['viajes']) == 2
    assert primera['decisiones']
    assert all('estado' in fila and 'costo_acumulado_usd' in fila for fila in primera['filas'])
    segunda = comprobar(pedir(app, 'POST', '/tracking/posiciones', {**body, 'offset': 2}))['datos']
    assert primera['filas'] != segunda['filas']
    assert primera['viajes'] == segunda['viajes']
    assert primera['decisiones'] == segunda['decisiones']
    assert all(v['costo_total_usd'] >= 0 for v in primera['viajes'])


@pytest.mark.parametrize('duracion_s,t', [(3600., '2024-01-01T01:00:00-04:00'),
                                         (7200., '2024-01-01T02:00:00-04:00')])
def test_corte_y_posiciones_comparten_trayectoria(api, duracion_s, t):
    app, _, sha = api
    body = solicitud(sha, politica='esperar')
    body['duracion_s'] = duracion_s
    posiciones = comprobar(pedir(app, 'POST', '/tracking/posiciones', {**body, 'limit': 1000}))['datos']
    corte = comprobar(pedir(app, 'POST', '/tracking/corte', {**body, 't': t}))['datos']
    ultimas = {}
    for fila in posiciones['filas']:
        ultimas[fila['id_camion']] = fila
    assert len(corte['posiciones']) == len(ultimas) == 2
    for fila in corte['posiciones']:
        muestra = ultimas[fila['id_camion']]
        for campo in ('t', 'lat', 'lon', 'estado', 'ruta_utilizada', 'costo_acumulado_usd', 'espera_h'):
            assert fila[campo] == muestra[campo]
    assert corte['modo'] == 'transporte'
    viajes = {v['id_camion']: v for v in posiciones['viajes']}
    for viaje in corte['viajes']:
        final = viajes[viaje['id_camion']]
        for campo in ('id_camion', 'salida', 'llegada', 'estado', 'ruta_utilizada',
                      'distancia_recorrida_m', 'espera_h', 'costo_total_usd'):
            assert viaje[campo] == final[campo]
    assert any('retrospectivo' in aviso for aviso in comprobar(
        pedir(app, 'POST', '/tracking/corte', {**body, 't': t}))['advertencias'])


def test_corte_temprano_no_revela_llegada_ni_costos_futuros(api):
    app, _, sha = api
    body = solicitud(sha, politica='esperar')
    body.update(n_camiones=1, duracion_s=4*86400., intervalo_s=3600)
    trayectoria = comprobar(pedir(app, 'POST', '/tracking/posiciones', body))['datos']
    final = trayectoria['viajes'][0]
    assert final['estado'] == 'entregado' and final['llegada'] is not None
    corte = comprobar(pedir(app, 'POST', '/tracking/corte',
        {**body, 't': '2024-01-01T01:00:00-04:00'}))['datos']
    parcial = corte['viajes'][0]
    posicion = corte['posiciones'][0]
    assert parcial['llegada'] is None and parcial['estado'] != 'entregado'
    assert parcial['costo_total_usd'] == posicion['costo_acumulado_usd']
    assert parcial['espera_h'] == posicion['espera_h']
    assert parcial['costo_total_usd'] < final['costo_total_usd']
    assert parcial['distancia_recorrida_m'] < final['distancia_recorrida_m']


def test_inventario_y_tracking_legado_siguen_disponibles(api):
    app, _, sha = api
    parametros = comprobar(pedir(app, 'GET', '/simulacion/parametros'))['datos']['parametros']
    assert len(parametros) == 12
    simulacion = comprobar(pedir(app, 'POST', '/simulaciones',
        {'sha256': sha, 'n_replicas': 2, 'dias_replay': 20}))['datos']
    assert set(simulacion['escenarios']) == {'1', '2', '3'}
    legado = comprobar(pedir(app, 'POST', '/tracking/posiciones',
        {'sha256': sha, 'duracion_s': 60., 'limit': 2}))['datos']
    assert 'modo' not in legado and 'viajes' not in legado
    assert len(legado['filas']) == 2


def test_replay_diario_y_transporte_coexisten_sin_mezclar_costos_ni_cache(api):
    """La consulta de transporte no altera el replay diario conservado de inventario."""
    app, _, sha = api
    body = {'sha256': sha, 'n_replicas': 2, 'dias_replay': 20}
    inventario = comprobar(pedir(app, 'POST', '/simulaciones', body))['datos']
    ident = inventario['resultado_id']
    ruta = f'/simulaciones/{ident}/replay/diario?escenario=2&limit=1000'
    antes = comprobar(pedir(app, 'GET', ruta))
    transporte = comprobar(pedir(app, 'POST', '/tracking/posiciones',
        solicitud(sha, politica='esperar', limit=2)))
    assert transporte['datos']['modo'] == 'transporte'
    assert 'diario' not in transporte['datos']
    assert 'viajes' not in antes['datos']
    assert transporte['esquema']['viajes[].costo_total_usd']['tipo'] == 'estimacion_condicional'
    assert transporte['esquema']['viajes[].costo_total_usd']['unidad'] == 'USD'
    assert transporte['esquema']['viajes[].duracion_h']['tipo'] == 'estimacion_condicional'
    assert transporte['esquema']['filas[].espera_h']['tipo'] == 'estimacion_condicional'
    assert antes['esquema']['diario[].bloqueado_historico']['tipo'] == 'medicion_historica'
    assert antes['esquema']['diario[].costo_usd']['tipo'] == 'estimacion_condicional'
    despues = comprobar(pedir(app, 'GET', ruta))
    assert despues == antes
    assert comprobar(pedir(app, 'POST', '/simulaciones', body))['datos']['resultado_id'] == ident
    replay = comprobar(pedir(app, 'GET', f'/simulaciones/{ident}/replay'))['datos']
    assert sum(f['costo_usd'] for f in antes['datos']['diario']) == pytest.approx(
        replay['escenarios']['2']['replicas'][0]['costo_usd'])


def test_comparacion_politicas_mismos_viajes(api):
    app, _, sha = api
    body = solicitud(sha)
    datos = comprobar(pedir(app, 'POST', '/tracking/posiciones', body))['datos']
    assert [r['politica'] for r in datos['comparacion']] == ['esperar', 'ahorro_estable']
    for r in datos['comparacion']:
        assert r['viajes_entregados'] + r['viajes_pendientes'] == body['n_camiones']
        assert r['costo_total_usd'] >= 0 and r['espera_total_h'] >= 0
    seleccion = datos['comparacion'][1]
    assert seleccion['costo_total_usd'] == pytest.approx(sum(v['costo_total_usd'] for v in datos['viajes']))
