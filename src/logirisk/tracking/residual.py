"""Residual empírico de cerrados: no es Kaplan–Meier ni corrige censura."""
import numpy as np
import pandas as pd
from .flota import numero, entero

SESGO = ('Solo episodios cerrados no censurados: sesgo de censura hacia duraciones cortas; '
         'fecha_fin es cota superior. No extrapola más allá del soporte observado.')


def duracion_residual(episodios, edad_d, minimo_n=10):
    """E[D-a | D>a], mediana y P90; cuantiles inversos de la CDF empírica.

    n cuenta cerrados que sobreviven estrictamente a edad_d (no todos los cerrados).
    Un campo censurado=True también excluye un episodio, si está presente.
    """
    edad = numero(edad_d, 'edad_d'); entero(minimo_n, 'minimo_n')
    cerrado = ~episodios.abierto.fillna(True).astype(bool)
    if 'censurado' in episodios:
        cerrado &= ~episodios.censurado.fillna(True).astype(bool)
    d = pd.to_numeric(episodios.loc[cerrado, 'duracion_d'], errors='raise').to_numpy(dtype=float)
    if not np.isfinite(d).all() or (d < 0).any():
        raise ValueError('Duraciones cerradas inválidas')
    residual = d[d > edad] - edad
    salida = dict(estado='insuficiente', n=len(residual), n_cerrados=len(d), edad_d=edad,
                  esperado_d=None, mediana_d=None, p90_d=None, sesgo=SESGO)
    if len(residual) >= minimo_n:
        salida.update(estado='estimación empírica', esperado_d=float(residual.mean()),
                      mediana_d=float(np.quantile(residual, .5, method='inverted_cdf')),
                      p90_d=float(np.quantile(residual, .9, method='inverted_cdf')))
    return salida
