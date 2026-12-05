"""Referencia declarativa de desvíos, por modalidad de cada episodio."""
from logirisk.ui.datos import filas_origen

CAMPO = 'alternativa_de_circulación_o_desvios'
DESVIOS = {'existen desvios alternos', 'se habilitó un desvio alterno'}


def fraccion_desvio(df, episodios, vinculos=None):
    """Fracción de episodios cuya moda textual declara desvío; empates léxicos.

    Se reconstruyen los vínculos e/d completos, con los mismos IDs del adaptador.
    El denominador incluye episodios sin texto. No cambia ningún parámetro.
    """
    from logirisk.ui.datos import episodios_ventana
    if vinculos is None:
        _, vinculos = episodios_ventana(df, incluir_d='clase' in episodios and (episodios.clase == 'd').any())
    v = vinculos
    datos = filas_origen(df, v[v.id_episodio.isin(episodios.id_episodio)])
    modos = datos.groupby('id_episodio')[CAMPO].agg(
        lambda s: s.dropna().astype(str).str.strip().str.lower().mode().iloc[0] if s.notna().any() else '')
    return float(modos.isin(DESVIOS).sum() / len(episodios)) if len(episodios) else 0.0
