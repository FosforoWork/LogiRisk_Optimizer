import pandas as pd
import pytest
from logirisk.tracking.flota import simular_flota, proyectar
from logirisk.tracking.transporte import TransporteParams

LINE = [[-65.,-17.],[-64.98,-17.],[-64.96,-17.]]
T = pd.Timestamp('2026-01-01')


def episodio(inicio=T, fin=T+pd.Timedelta(hours=2), abierto=False):
    return pd.DataFrame([dict(id_episodio=1,inicio=inicio,fin=fin,abierto=abierto,
                              latitud=-17.,longitud=-64.98,duracion_d=(fin-inicio).total_seconds()/86400)])


def run(**kwargs):
    return simular_flota(LINE, velocidad_kmh=60, intervalo_s=60,n_camiones=1,
        inicio=T,transporte=TransporteParams(1,10),buffer_m=100,**kwargs)


def test_transporte_sin_bloqueo_equivale_llegada_y_costos():
    table=run(episodios=pd.DataFrame())
    legacy=simular_flota(LINE,60,60,0,1,inicio=T)
    assert table.iloc[-1].t == legacy.iloc[-1].t
    assert table.iloc[-1].estado=='entregado'
    assert table.attrs['viajes'][0]['espera_h']==0
    assert table.iloc[-1].costo_acumulado_usd == pytest.approx(proyectar(LINE)[0].length/1000)


def test_bloqueo_detiene_cobra_y_reanuda():
    table=run(episodios=episodio())
    waits=table[table.estado=='esperando']
    assert len(waits)>1
    assert waits.distancia_recorrida_m.nunique()==1
    assert (waits.velocidad_kmh==0).all()
    summary=table.attrs['viajes'][0]
    assert 1.9<summary['espera_h']<2
    assert summary['costo_espera_usd']==pytest.approx(summary['espera_h']*10)
    assert summary['llegada']>T+pd.Timedelta(hours=2)
    assert table.iloc[-1].costo_acumulado_usd==pytest.approx(summary['costo_total_usd'])


def test_bloqueo_finalizado_antes_arribo_no_espera():
    table=run(episodios=episodio(fin=T+pd.Timedelta(seconds=1)))
    assert table.attrs['viajes'][0]['espera_h']==0


def test_abierto_persiste_horizonte_y_pendiente_no_entregado():
    table=run(episodios=episodio(fin=T+pd.Timedelta(minutes=1),abierto=True),duracion_s=3600)
    assert table.iloc[-1].t==T+pd.Timedelta(hours=1)
    assert table.attrs['viajes'][0]['llegada'] is None
    assert table.attrs['viajes'][0]['estado']=='esperando'
    assert table.attrs['viajes'][0]['costo_total_usd']>0


def test_desvio_recorre_geometria_sin_teletransportar():
    alt=dict(verificada=False,geometria=dict(type='LineString',coordinates=[LINE[0],[-65.,-16.99],[-64.96,-16.99],LINE[-1]]))
    table=run(episodios=episodio(),alternativas=alt)
    assert 'en alternativa' in set(table.estado)
    assert table.attrs['viajes'][0]['espera_h']==0
    assert table.attrs['viajes'][0]['ruta_utilizada']!='principal'
    assert table.iloc[-1].lon==pytest.approx(LINE[-1][0])
    assert table.iloc[-1].lat==pytest.approx(LINE[-1][1])
    assert table.iloc[0].lon==pytest.approx(LINE[0][0])
    assert table.distancia_recorrida_m.is_monotonic_increasing


def test_politica_esperar_no_desvia():
    alt=dict(verificada=False,geometria=dict(type='LineString',coordinates=[LINE[0],[-65.,-16.99],[-64.96,-16.99],LINE[-1]]))
    table=run(episodios=episodio(),alternativas=alt,politica='esperar')
    assert set(table.ruta_utilizada)=={'principal'}
    assert table.attrs['viajes'][0]['espera_h']>0


def test_final_futuro_no_altera_decision_anterior():
    alt=dict(verificada=False,geometria=dict(type='LineString',coordinates=[LINE[0],[-65.,-16.99],[-64.96,-16.99],LINE[-1]]))
    a=run(episodios=episodio(),alternativas=alt)
    b=run(episodios=episodio(fin=T+pd.Timedelta(hours=20)),alternativas=alt)
    assert a.attrs['decisiones']==b.attrs['decisiones']


def test_conexion_invalida_descartada():
    alt=dict(verificada=False,geometria=dict(type='LineString',coordinates=[[-65.1,-17.],LINE[-1]]))
    table=run(episodios=episodio(),alternativas=alt)
    assert table.attrs['alternativas_descartadas']
    assert table.attrs['viajes'][0]['ruta_utilizada']=='principal'


def test_dos_camiones_comparten_reapertura():
    table=simular_flota(LINE,60,60,n_camiones=2,inicio=T,escalon_s=600,
        transporte=TransporteParams(1,10),episodios=episodio(),buffer_m=100)
    summaries=table.attrs['viajes']
    assert summaries[0]['llegada']==summaries[1]['llegada']
    assert summaries[0]['espera_h']-summaries[1]['espera_h']==pytest.approx(1/6)


def test_final_exclusivo_en_arribo():
    first=run(episodios=episodio())
    arrival=first[first.estado=='esperando'].iloc[0].t
    table=run(episodios=episodio(fin=arrival))
    assert table.attrs['viajes'][0]['espera_h']==0


def test_solo_una_alternativa_se_ejecuta():
    coords=[LINE[0],[-65.,-16.99],[-64.96,-16.99],LINE[-1]]
    alt=dict(verificada=False,geometria=dict(type='LineString',coordinates=coords))
    second=dict(verificada=False,geometria=dict(type='LineString',coordinates=[LINE[0],[-65.,-16.985],[-64.96,-16.985],LINE[-1]]))
    table=run(episodios=episodio(),alternativas=dict(alternativa_general=alt,alternativas_por_exclusion=[second]))
    assert sum(x['ejecutada'] for x in table.attrs['decisiones'])==1
