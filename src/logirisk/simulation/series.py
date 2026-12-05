"""Calendario de exposición histórica, sin estimaciones empresariales."""
import pandas as pd
from logirisk.risk.metrics import calcular_metricas


def serie_diaria(episodios, asignaciones, catalogo, ruta_id, desde, hasta):
    """DataFrame bool por tramo, días locales Bolivia sin zona, ventana [desde,hasta).

    Usa todos los candidatos, igual que metrics; intervalos de duración cero no
    bloquean. attrs['episodios_activos'] es día → tupla de IDs únicos;
    attrs['eventos_por_tramo'] es día → tramo → tupla de IDs, y
    attrs['duraciones_h'] contiene (día, episodio) → horas de intersección real.
    attrs viajan con el DataFrame: conservarlos al serializar. any(axis=1) es la
    serie de bloqueo de ruta. Abiertos usan exclusivamente su fin provisional.
    """
    # Reutiliza la validación de intervalos, referencias y ventana de Fase 2.
    calcular_metricas(episodios, asignaciones, catalogo, desde=desde, hasta=hasta)
    rutas = catalogo.rutas.loc[catalogo.rutas.id == ruta_id, 'tramos']
    if len(rutas) != 1:
        raise ValueError('ruta_id inexistente o duplicado')
    desde, hasta = pd.Timestamp(desde), pd.Timestamp(hasta)
    dias = pd.date_range(desde.normalize(), (hasta-pd.Timedelta(1, 'ns')).normalize(), name='dia')
    serie = pd.DataFrame(False, index=dias, columns=list(rutas.iloc[0]), dtype=bool)
    eventos = {d: {} for d in dias}
    horas = {}
    datos = episodios.set_index('id_episodio')
    for ident, tramo in asignaciones[['id_episodio', 'id_tramo']].drop_duplicates().itertuples(index=False, name=None):
        if tramo not in serie.columns:
            continue
        e = datos.loc[ident]
        inicio, fin = max(pd.Timestamp(e.inicio), desde), min(pd.Timestamp(e.fin), hasta)
        if fin <= inicio:
            continue
        for dia in pd.date_range(inicio.normalize(), (fin-pd.Timedelta(1, 'ns')).normalize()):
            serie.at[dia, tramo] = True
            eventos[dia].setdefault(tramo, []).append(ident)
            horas[dia, ident] = (min(fin, dia+pd.Timedelta(days=1))-max(inicio, dia)).total_seconds()/3600
    serie.attrs['eventos_por_tramo'] = {d: {t: tuple(ids) for t, ids in ts.items()} for d, ts in eventos.items()}
    serie.attrs['episodios_activos'] = {d: tuple(dict.fromkeys(i for ids in ts.values() for i in ids)) for d, ts in eventos.items()}
    serie.attrs['duraciones_h'] = horas
    serie.attrs['ruta_id'] = ruta_id
    return serie


def validar_serie(serie):
    if not isinstance(serie, pd.DataFrame) or serie.empty or not len(serie.columns):
        raise ValueError('serie debe tener días y tramos')
    if (not isinstance(serie.index, pd.DatetimeIndex) or serie.index.tz is not None
            or serie.index.hasnans or not serie.index.equals(pd.date_range(serie.index[0], periods=len(serie)))
            or not serie.index.equals(serie.index.normalize()) or serie.columns.has_duplicates):
        raise ValueError('serie requiere días consecutivos únicos, locales y normalizados')
    if any(dtype != bool for dtype in serie.dtypes) or serie.isna().any().any():
        raise ValueError('columnas de tramo deben ser booleanas sin nulos')
