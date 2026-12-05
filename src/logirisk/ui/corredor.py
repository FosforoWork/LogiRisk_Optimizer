"""Vistas históricas del único corredor del producto, sin Streamlit."""
import json
import math
import os
from pathlib import Path
import pandas as pd
from logirisk.geo.routes import Catalogo, cargar_catalogo
from logirisk.ui.tracking import trayectoria_catalogo
from logirisk.tracking.flota import proyectar

RUTA_ID = 'scz-cbba'


def cargar_corredor(directorio):
    path = Path(directorio) / 'scz_cbba.json'
    if not path.is_file():
        raise ValueError('Falta scz_cbba.json; generar con scripts/generar_catalogo_valhalla.py')
    # El archivo obligatorio debe contener el corredor; otros JSON no determinan la UI.
    datos = json.loads(path.read_text())
    if (not isinstance(datos, dict) or not isinstance(datos.get('rutas'), list)
            or not all(isinstance(r, dict) for r in datos['rutas'])
            or RUTA_ID not in [r.get('id') for r in datos['rutas']]):
        raise ValueError('scz_cbba.json no contiene scz-cbba')
    try:
        cat = cargar_catalogo(directorio)
    except ValueError as exc:
        raise ValueError(f'Catálogo inválido en config/rutas/: {exc}') from exc
    ruta = cat.rutas[cat.rutas.id == RUTA_ID].copy()
    cat = Catalogo(cat.tramos[cat.tramos.id.isin(ruta.iloc[0].tramos)].copy(), ruta)
    trayectoria_catalogo(cat, RUTA_ID)
    return cat


def perfil_longitudinal(catalogo, metricas):
    coords = trayectoria_catalogo(catalogo, RUTA_ID)
    _, crs = proyectar(coords)
    tramos = catalogo.tramos.to_crs(crs).set_index('id')
    km = 0.0
    filas = []
    for ident in catalogo.rutas.set_index('id').loc[RUTA_ID, 'tramos']:
        fin = km + tramos.loc[ident].geometry.length/1000
        filas.append(dict(id_tramo=ident, km_inicio=km, km_fin=fin))
        km = fin
    perfil = pd.DataFrame(filas).merge(metricas, on='id_tramo', validate='one_to_one', sort=False)
    perfil['critico'] = False
    if not perfil.empty and perfil.indice.max() > 0:
        perfil.loc[perfil.indice.idxmax(), 'critico'] = True
    return perfil


def estacionalidad(episodios, asignaciones, serie, desde, hasta):
    """n = episodios únicos activos en cada mes, incluso si cruzan de mes.

    Días = unión calendario de ruta dentro de la ventana. No suma por tramos.
    Un episodio puede contribuir a más de un mes; n mensual no es aditivo.
    """
    e = episodios[episodios.id_episodio.isin(asignaciones.id_episodio)].copy()
    desde, hasta = pd.Timestamp(desde), pd.Timestamp(hasta)
    ids = {mes: set() for mes in range(1, 13)}
    for ep in e.itertuples():
        inicio, fin = max(desde, ep.inicio), min(hasta, ep.fin)
        if fin > inicio:
            for mes in pd.period_range(inicio, fin-pd.Timedelta(1, 'ns'), freq='M').month:
                ids[mes].add(ep.id_episodio)
    activos = serie.any(axis=1)
    tabla = pd.DataFrame([dict(mes=m, n=len(ids[m]), dias_bloqueados=int(activos[activos.index.month == m].sum()),
                              dias_observados=int((activos.index.month == m).sum()),
                              n_anios_observados=len(set(activos.index[activos.index.month == m].year))) for m in range(1, 13)])
    tabla['fraccion_dias_expuestos'] = tabla.dias_bloqueados.div(tabla.dias_observados.replace(0, float('nan')))
    return tabla


def tiempo_viaje(directorio, rutas, tramos):
    datos = json.loads((Path(directorio)/'scz_cbba.json').read_text())
    ruta = next(r for r in datos['rutas'] if r['id'] == RUTA_ID)
    fuente = 'Valhalla, camión supuesto' if 'tiempo_base_h' in ruta else 'valor por defecto (sin fuente en catálogo)'
    horas = ruta.get('tiempo_base_h', 6.07)
    error = None
    if 'LOGIRISK_TIEMPO_BASE_H' in os.environ:
        try:
            valor = float(os.environ['LOGIRISK_TIEMPO_BASE_H'])
            if not math.isfinite(valor) or valor <= 0:
                raise ValueError
            horas, fuente = valor, 'configurado por el usuario'
        except ValueError:
            error = 'LOGIRISK_TIEMPO_BASE_H inválido: debe ser un número positivo y finito; se usa catálogo o defecto.'
    return dict(horas_base=horas, fuente=fuente, error=error, longitud_km=ruta.get('longitud_km'),
                probabilidad=float(rutas.set_index('id_ruta').loc[RUTA_ID, 'fraccion_dias_bloqueados']),
                por_tramo=tramos[['id_tramo', 'n_episodios', 'fraccion_dias_bloqueados']].copy())
