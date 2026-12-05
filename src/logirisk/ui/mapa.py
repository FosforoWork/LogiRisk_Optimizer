"""Constructores pydeck offline por defecto; tooltips de texto plano."""
import pydeck as pdk
import pandas as pd


def color_riesgo(indice):
    valor = max(0, min(1, float(indice)))
    return [round(255*valor), round(180*(1-valor)), 40, 150]


def construir_mapa(episodios, catalogo, metricas, *, mapa_base=False, buffer_m=1000):
    def puntos(df, rotulo):
        if df is None or df.empty:
            return []
        return [dict(pos=[float(lon), float(lat)],
                     texto=f'{rotulo}; coordenada = inicio de sección; n={len(g)}')
                for (lat, lon), g in df.groupby(['latitud', 'longitud'])]
    capas = [pdk.Layer('ScatterplotLayer', puntos(episodios, 'Episodios asignados a la selección'),
                       get_position='pos', get_radius=90, get_fill_color=[40, 100, 220], pickable=True)]
    filas = []
    indices = metricas.set_index('id_tramo')
    for t in catalogo.tramos.itertuples():
        m = indices.loc[t.id]
        rutas = catalogo.rutas.loc[catalogo.rutas.tramos.map(lambda ids: t.id in ids).astype(bool)]
        verificada = bool(not rutas.empty and rutas.verificada.all())
        fuentes = '; '.join(rutas.fuente_geometria.astype(str))
        filas.append(dict(path=list(map(list, t.geometry.coords)), pos=list(t.geometry.centroid.coords)[0],
            radio=float(t.buffer_m) if pd.notna(t.buffer_m) else buffer_m,
            color=color_riesgo(m.indice),
            dash=[4, 3] if not verificada else [1, 0],
            texto=f'{t.nombre}; n={m.n_episodios}; n_insuficiente={bool(m.n_insuficiente)}; índice={m.indice:.3f}; '
                  f'verificada={verificada}; fuente_geometria={fuentes}; ' +
                  f"{'Verificada en catálogo' if verificada else 'NO verificada en mapa'}; extremos aproximados; buffer no dibujado"))
    capas.append(pdk.Layer('PathLayer', filas,
        get_position='pos', get_radius='radio', get_path='path', get_color='color',
        get_fill_color='color', get_width=30, pickable=True,
        extensions=[pdk.types.String('new deck.PathStyleExtension({dash: true})')],
        get_dash_array='dash', dash_justified=True))
    centro = filas[0]['pos'] if filas else [-64, -17]
    return pdk.Deck(layers=capas, map_style='light' if mapa_base else None,
        initial_view_state=pdk.ViewState(longitude=centro[0], latitude=centro[1], zoom=9),
        tooltip={'text': '{texto}'})
