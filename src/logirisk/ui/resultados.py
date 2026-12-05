"""Presentación tabular y límites de atribución."""
import pandas as pd

LIMITES = ('Exposición coincidente, no causalidad demostrada. Atribución múltiple: unidades y costo se '
           'repiten por episodio/tramo; deduplicar id_quiebre antes de sumar. No se separan causas '
           'simultáneas. Puede haber déficit por stock inicial o después del corte. Costo de la traza '
           'solo incluye venta perdida; no mantenimiento ni desvíos. Unidades: toneladas; costo: USD.')


def metricas_tabla(df):
    return df.rename(columns={'n_episodios': 'n'}).copy()


def alertas(df, umbral):
    if not 0 <= umbral <= 1:
        raise ValueError('Umbral debe estar en [0, 1]')
    return df.loc[df.indice > umbral].copy()


def escenarios_tabla(escenarios):
    claves = ['costo_esperado_usd', 'probabilidad_quiebre', 'dias_quiebre_p50',
              'dias_quiebre_p95', 'stock_seguridad_recomendado_t']
    return pd.DataFrame([dict(escenario={1:'Base sin interrupciones', 2:'Histórico sin mitigación',
        3:'Histórico con mitigación'}[i], **{k: r[k] for k in claves}) for i, r in escenarios.items()])


def cadena_causal(quiebres, id_quiebre, episodios, origenes):
    q = quiebres[quiebres.id_quiebre == id_quiebre].copy()
    eventos = episodios[episodios.id_episodio.isin(q.id_evento.dropna())].copy()
    filas = origenes[origenes.id_episodio.isin(eventos.id_episodio)].copy()
    return dict(quiebre=q, eventos=eventos, filas=filas, limites=LIMITES)


def replay_tabla(escenarios):
    """Cada resumen del replay conserva exactamente una fila de trayectoria."""
    return pd.DataFrame([dict(escenario=i, **r['replicas'].iloc[0][
        ['costo_usd', 'dias_quiebre', 'deficit_pico_t']].to_dict())
        for i, r in escenarios.items()])
