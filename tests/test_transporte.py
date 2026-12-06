"""Cuentas manuales de costo pendiente y regla de ahorro estable."""
import pytest

from logirisk.tracking.transporte import TransporteParams, evaluar_transporte


def test_ahorro_estable_manual_y_desglose():
    p = TransporteParams(2, 10)
    r = evaluar_transporte(p, km_principal=100, horas_principal=2,
        km_alternativa=120, horas_alternativa=3, espera_media_h=8, espera_p90_h=20)
    assert r['costos_esperar_media_usd'] == 280
    assert r['costos_esperar_p90_usd'] == 400
    assert r['costos_desviar_media_usd'] == r['costos_desviar_p90_usd'] == 240
    assert r['ahorro_media_usd'] == 40
    assert r['ahorro_p90_usd'] == 160
    assert r['recomendacion'] == 'desviar'
    assert r['sensibilidad'][0]['principal']['espera_usd'] == 80


def test_media_p90_discrepan_y_empate_no_desvia():
    p = TransporteParams(2, 10)
    r = evaluar_transporte(p, km_principal=100, horas_principal=2,
        km_alternativa=120, horas_alternativa=3, espera_media_h=2, espera_p90_h=8)
    assert r['recomendacion'] == 'esperar'
    assert r['decision_sensible_a_R']
    empate = evaluar_transporte(p, km_principal=100, horas_principal=2,
        km_alternativa=120, horas_alternativa=3, espera_media_h=4, espera_p90_h=8)
    assert empate['ahorro_media_usd'] == 0
    assert empate['recomendacion'] == 'esperar'


def test_penalizacion_se_calcula_con_tiempo_transcurrido():
    p = TransporteParams(1, 10, penalizacion_retraso_usd_h=50, plazo_entrega_h=10)
    r = evaluar_transporte(p, km_principal=100, horas_principal=2,
        km_alternativa=130, horas_alternativa=3, transcurrido_h=7,
        espera_media_h=3, espera_p90_h=5)
    # Principal: 100 km + 30 espera + 2 horas tarde * 50.
    assert r['costos_esperar_media_usd'] == 230
    assert r['costos_desviar_media_usd'] == 130
    assert r['recomendacion'] == 'desviar'


def test_sin_plazo_no_penaliza_y_sin_alternativa_no_inventa_costos():
    p = TransporteParams(1, 10, penalizacion_retraso_usd_h=100)
    r = evaluar_transporte(p, km_principal=10, horas_principal=1, transcurrido_h=1000,
                           espera_media_h=0, espera_p90_h=0)
    assert r['costos_esperar_media_usd'] == 10
    assert r['costos_desviar_media_usd'] is None
    assert r['ahorro_media_usd'] is None
    assert r['recomendacion'] == 'esperar'


def test_alternativa_tambien_puede_esperar():
    p = TransporteParams(1, 10)
    r = evaluar_transporte(p, km_principal=10, horas_principal=1,
        km_alternativa=20, horas_alternativa=2, espera_media_h=5, espera_p90_h=10,
        espera_alt_media_h=8, espera_alt_p90_h=12)
    assert r['costos_desviar_media_usd'] == 100
    assert r['recomendacion'] == 'esperar'


@pytest.mark.parametrize('cambio', [dict(costo_km_usd=-1), dict(costo_espera_usd_h=float('nan')),
    dict(costo_km_usd=True), dict(reevaluacion_h=0), dict(residual_media_h=50, residual_p90_h=10),
    dict(plazo_entrega_h=float('inf')), dict(penalizacion_retraso_usd_h=-1)])
def test_parametros_invalidos(cambio):
    valores = dict(costo_km_usd=1, costo_espera_usd_h=10)
    valores.update(cambio)
    with pytest.raises(ValueError):
        TransporteParams(**valores)


@pytest.mark.parametrize('cambio', [dict(km_principal=-1), dict(horas_principal=True),
    dict(transcurrido_h=float('inf')), dict(km_alternativa=20),
    dict(espera_media_h=5, espera_p90_h=1), dict(espera_alt_media_h=5, espera_alt_p90_h=1)])
def test_entradas_invalidas(cambio):
    valores = dict(km_principal=10, horas_principal=1)
    valores.update(cambio)
    with pytest.raises(ValueError):
        evaluar_transporte(TransporteParams(1, 10), **valores)
