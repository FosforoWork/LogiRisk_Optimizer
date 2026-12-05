import copy
import json

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import Point

from logirisk.geo.routes import cargar_catalogo
from logirisk.geo.assign import asignar_episodios
from logirisk.risk.metrics import calcular_metricas


def contenido():
    return dict(tramos=[dict(id=t, nombre=t, geometria=dict(type="LineString", coordinates=c))
                        for t, c in [("a", [[-65, -17], [-65, -16.99]]),
                                     ("b", [[-64.999, -17], [-64.999, -16.99]])]],
                rutas=[dict(id="r", nombre="Ejemplo sintético", tramos=["a", "b"],
                            verificada=False, fuente_geometria="sintética"),
                       dict(id="s", nombre="Compartida", tramos=["a"],
                            verificada=False, fuente_geometria="sintética")])


def guardar(tmp_path, datos):
    (tmp_path / "ejemplo.json").write_text(json.dumps(datos), encoding="utf-8")
    return cargar_catalogo(tmp_path)


def episodios():
    return pd.DataFrame(dict(id_episodio=[1, 2, 3, 4, 5], latitud=[-16.995]*5,
                             longitud=[-65.0]*5,
                             inicio=pd.to_datetime(["2025-12-31", "2026-01-02 12:00", "2026-01-05", "2026-01-06", "2025-12-30"], format="mixed"),
                             fin=pd.to_datetime(["2026-01-03", "2026-01-04", "2026-01-07", "2026-01-08", "2026-01-01"]),
                             abierto=[False, True, False, False, False]))


def test_asignacion_borde_ambiguedad_y_reproducibilidad(tmp_path):
    cat = guardar(tmp_path, contenido())
    ep = episodios()
    crs = cat.tramos.estimate_utm_crs()
    linea = cat.tramos.to_crs(crs).geometry.iloc[0]
    medio = linea.interpolate(.5, normalized=True)
    # Punto desplazado en la normal, a exactamente 100 metros del segmento.
    x0, y0 = linea.coords[0]
    x1, y1 = linea.coords[-1]
    dx, dy = x1-x0, y1-y0
    largo = (dx*dx+dy*dy)**.5
    punto = gpd.GeoSeries([Point(medio.x-dy/largo*100, medio.y+dx/largo*100)], crs=crs).to_crs(4326).iloc[0]
    ep = ep.iloc[:1].copy()
    ep.loc[:, "longitud"], ep.loc[:, "latitud"] = punto.x, punto.y
    resultado = asignar_episodios(ep, cat, buffer_m=100)
    assert "a" in resultado.id_tramo.values
    assert resultado.loc[resultado.id_tramo == "a", "distancia_m"].iloc[0] == pytest.approx(100)
    assert asignar_episodios(ep, cat, buffer_m=99.99).empty
    ep.loc[:, "longitud"], ep.loc[:, "latitud"] = -64.9995, -16.995
    resultado = asignar_episodios(ep, cat, buffer_m=100)
    assert resultado.id_tramo.nunique() == 2
    assert resultado.n_candidatos.tolist() == [2, 2]
    assert resultado.ambiguo.all()
    assert resultado.distancia_m.is_monotonic_increasing
    pd.testing.assert_frame_equal(resultado, asignar_episodios(ep, cat, buffer_m=100))
    cat.tramos.loc[:, "buffer_m"] = 1
    assert asignar_episodios(ep, cat, buffer_m=100).empty


def test_metricas_union_ventana_pooling_y_compartidos(tmp_path):
    cat = guardar(tmp_path, contenido())
    ep = episodios()
    asignaciones = pd.DataFrame(dict(id_episodio=[1, 1, 2, 3, 4, 5], id_tramo=["a", "b", "b", "b", "b", "a"]))
    kwargs = dict(desde="2026-01-01", hasta="2026-01-06", min_n=2, d_ref=7)
    tramos, rutas, pooling = calcular_metricas(ep, asignaciones, cat, **kwargs)
    r = rutas.set_index("id_ruta").loc["r"]
    assert r.n_episodios == 3  # compartido no se duplica; fin==desde e inicio==hasta fuera
    assert r.dias_bloqueados == 4  # días 1, 2, 3 y 5
    assert r.fraccion_dias_bloqueados == pytest.approx(.8)
    assert r.duracion_media_dias == pytest.approx((2+1.5+1)/3)
    assert r.p90_dias == pytest.approx(1.9)
    assert r.n_abiertos == 1
    assert r.frecuencia_anual == pytest.approx(3*365.25/5)
    assert r.indice == pytest.approx(.8*1.9/7)
    a = tramos.set_index("id_tramo").loc["a"]
    assert a.n_insuficiente and a.n_episodios == 1
    assert not tramos.set_index("id_tramo").loc["b", "n_insuficiente"]
    assert pooling.id_ruta.tolist() == ["r", "s"]
    assert pooling.n_tramo.tolist() == [1, 1]
    assert pooling.n_episodios.tolist() == [3, 1]
    for x, y in zip((tramos, rutas, pooling), calcular_metricas(ep, asignaciones, cat, **kwargs)):
        pd.testing.assert_frame_equal(x, y)
    _, saturadas, _ = calcular_metricas(ep, asignaciones, cat, **dict(kwargs, d_ref=.1))
    assert saturadas.indice.between(0, 1).all()
    assert saturadas.indice.iloc[0] == pytest.approx(.8)


def test_catalogo_varios_archivos_y_vacio(tmp_path):
    cat = cargar_catalogo(tmp_path)
    assert cat.tramos.empty and cat.rutas.empty
    datos = contenido()
    guardar(tmp_path, dict(tramos=datos["tramos"], rutas=[]))
    (tmp_path / "otra.json").write_text(json.dumps(dict(tramos=[], rutas=datos["rutas"])))
    cat = cargar_catalogo(tmp_path)
    assert cat.tramos.id.tolist() == ["a", "b"]
    assert cat.rutas.id.tolist() == ["r", "s"]
    pd.testing.assert_frame_equal(cat.tramos, cargar_catalogo(tmp_path).tramos)


@pytest.mark.parametrize("cambio, mensaje", [
    (lambda d: d["tramos"].append(copy.deepcopy(d["tramos"][0])), "duplicado"),
    (lambda d: d["rutas"].append(copy.deepcopy(d["rutas"][0])), "duplicado"),
    (lambda d: d["rutas"][0].update(tramos=["ausente"]), "inexistentes"),
    (lambda d: d["rutas"][0].update(tramos=["a", "a"]), "duplicados"),
    (lambda d: d["rutas"][0].update(verificada="true"), "verificada"),
    (lambda d: d["rutas"][0].update(fuente_geometria=""), "fuente_geometria"),
    (lambda d: d["tramos"][0].update(id=""), "id y nombre"),
    (lambda d: d["tramos"][0].update(buffer_m=0), "buffer_m"),
    (lambda d: d["tramos"][0].update(buffer_m=float("nan")), "buffer_m"),
    (lambda d: d["tramos"][0].update(geometria={"type": "Point"}), "LineString"),
    (lambda d: d["tramos"][0]["geometria"].update(coordinates=[[-65, -17]]), "dos coordenadas"),
    (lambda d: d["tramos"][0]["geometria"].update(coordinates=[[-65, -17], [-65, -17]]), "longitud cero"),
    (lambda d: d["tramos"][0]["geometria"].update(coordinates=[[0, -17], [-65, -17]]), "Bolivia"),
    (lambda d: d["tramos"][0]["geometria"].update(coordinates=[[-65, 0], [-65, -17]]), "Bolivia"),
    (lambda d: d["tramos"][0]["geometria"].update(coordinates=[["x", -17], [-65, -17]]), "inválidas"),
    (lambda d: d.update(tramos={}), "lista"),
])
def test_validacion_catalogo(tmp_path, cambio, mensaje):
    datos = contenido()
    cambio(datos)
    with pytest.raises(ValueError, match=mensaje):
        guardar(tmp_path, datos)


def test_json_invalido_y_directorio_ausente(tmp_path):
    (tmp_path / "mal.json").write_text("{")
    with pytest.raises(ValueError, match="mal.json"):
        cargar_catalogo(tmp_path)
    with pytest.raises(ValueError, match="directorio"):
        cargar_catalogo(tmp_path / "ausente")


def test_vacios_y_validaciones_metricas(tmp_path):
    cat = guardar(tmp_path, contenido())
    ep = episodios().iloc[:0]
    asignaciones = asignar_episodios(ep, cat)
    t, r, p = calcular_metricas(ep, asignaciones, cat, desde="2026-01-01", hasta="2026-01-02")
    assert t.n_episodios.eq(0).all() and r.indice.eq(0).all()
    assert len(p) == 3
    for opciones in [dict(desde="2026-01-02"), dict(d_ref=0), dict(min_n=0)]:
        kwargs = dict(desde="2026-01-01", hasta="2026-01-02")
        kwargs.update(opciones)
        with pytest.raises(ValueError):
            calcular_metricas(ep, asignaciones, cat, **kwargs)
    with pytest.raises(ValueError):
        asignar_episodios(ep, cat, buffer_m=0)


def test_ids_duplicados_entre_archivos(tmp_path):
    datos = contenido()
    guardar(tmp_path, datos)
    (tmp_path / "repetido.json").write_text(json.dumps(dict(tramos=[datos["tramos"][0]], rutas=[])))
    with pytest.raises(ValueError, match="duplicado"):
        cargar_catalogo(tmp_path)


def test_ventana_parcial_y_intervalo_nulo(tmp_path):
    cat = guardar(tmp_path, contenido())
    ep = episodios().iloc[:2].copy()
    ep["inicio"] = pd.to_datetime(["2026-01-01 12:00", "2026-01-02 12:00"])
    ep["fin"] = pd.to_datetime(["2026-01-02 00:00", "2026-01-02 12:00"])
    asignaciones = pd.DataFrame(dict(id_episodio=[1, 2], id_tramo=["a", "a"]))
    t, _, _ = calcular_metricas(ep, asignaciones, cat,
                               desde="2026-01-01 12:00", hasta="2026-01-02 12:00")
    a = t.set_index("id_tramo").loc["a"]
    assert a.n_episodios == 1
    assert a.duracion_media_dias == pytest.approx(.5)
    assert a.dias_bloqueados == 1 and a.fraccion_dias_bloqueados == pytest.approx(.5)


def test_fin_invertido_etl_y_metricas(tmp_path):
    from logirisk.etl.episodes import construir_episodios
    datos = pd.DataFrame(dict(fecha_reporte=['2026-01-03'], fecha_fin=['2026-01-01'],
        fecha_consulta=['2026-01-05'], latitud=[-17], longitud=[-65], estado=['b - cierre']))
    ep, _ = construir_episodios(datos, estado='b -%')
    assert ep.duracion_d.iloc[0] == pytest.approx(0)
    cat = guardar(tmp_path, contenido())
    a = asignar_episodios(ep, cat)
    t, _, _ = calcular_metricas(ep, a, cat, desde='2026-01-01', hasta='2026-02-01')
    assert t.n_episodios.sum() == 0


def test_anomalia_fuera_de_ventana(tmp_path):
    cat = guardar(tmp_path, contenido())
    ep = episodios().iloc[:2].copy()
    ep.loc[ep.index[0], ['inicio', 'fin']] = [pd.Timestamp('2020-02-01'), pd.Timestamp('2020-01-01')]
    a = pd.DataFrame(dict(id_episodio=[1, 2], id_tramo=['a', 'a']))
    resultados = calcular_metricas(ep, a, cat, desde='2026-01-01', hasta='2026-02-01')
    esperado = calcular_metricas(ep.iloc[1:], a.iloc[1:], cat, desde='2026-01-01', hasta='2026-02-01')
    for real, oro in zip(resultados, esperado):
        pd.testing.assert_frame_equal(real, oro)
    ep.loc[ep.index[0], ['inicio', 'fin']] = [pd.Timestamp('2026-01-05'), pd.Timestamp('2026-01-04')]
    with pytest.raises(ValueError, match='fin anterior'):
        calcular_metricas(ep, a, cat, desde='2026-01-01', hasta='2026-02-01')


def test_cobertura_recorta_denominadores(tmp_path):
    cat = guardar(tmp_path, contenido())
    ep = episodios().iloc[:1]
    a = pd.DataFrame(dict(id_episodio=[1], id_tramo=['a']))
    kwargs = dict(desde='2026-01-01', hasta='2026-01-11')
    _, completo, _ = calcular_metricas(ep, a, cat, **kwargs)
    _, corto, _ = calcular_metricas(ep, a, cat, cobertura_hasta='2026-01-06', **kwargs)
    assert corto.iloc[0].frecuencia_anual == pytest.approx(365.25/5)
    assert corto.iloc[0].fraccion_dias_bloqueados == pytest.approx(2/5)
    assert corto.iloc[0].frecuencia_anual == pytest.approx(2*completo.iloc[0].frecuencia_anual)
    for x, y in zip(calcular_metricas(ep, a, cat, cobertura_hasta='2026-02-01', **kwargs),
                    calcular_metricas(ep, a, cat, **kwargs)):
        pd.testing.assert_frame_equal(x, y)


def test_buffer_tramo_amplia_y_coordenadas_con_catalogo_vacio(tmp_path):
    cat = guardar(tmp_path, contenido())
    ep = episodios().iloc[:1].copy()
    ep['longitud'] = -64.9995
    assert asignar_episodios(ep, cat, buffer_m=1).empty
    cat.tramos.loc[:, 'buffer_m'] = 100
    assert len(asignar_episodios(ep, cat, buffer_m=1)) == 2
    cat.tramos = cat.tramos.iloc[:0]
    ep['latitud'] = 0
    with pytest.raises(ValueError, match='Coordenadas'):
        asignar_episodios(ep, cat)


def test_integracion_etl_simulacion(tmp_path):
    from logirisk.etl.episodes import construir_episodios
    from logirisk.simulation import Params, serie_diaria, simular
    datos = pd.DataFrame(dict(fecha_reporte=['2026-01-02', '2026-01-06'],
        fecha_fin=['2026-01-04', '2026-01-08'], fecha_consulta=['2026-01-11']*2,
        latitud=[-16.995]*2, longitud=[-65, -64.999], estado=['e - cierre']*2))
    ep, _ = construir_episodios(datos)
    cat = guardar(tmp_path, contenido())
    a = asignar_episodios(ep, cat, buffer_m=10)
    t, r, _ = calcular_metricas(ep, a, cat, desde='2026-01-01', hasta='2026-01-11')
    ruta = r.set_index('id_ruta').loc['r']
    assert len(a) == len(ep) == t.n_episodios.sum() == ruta.n_episodios
    serie = serie_diaria(ep, a, cat, 'r', '2026-01-01', '2026-01-11')
    assert serie.any(axis=1).sum() == ruta.dias_bloqueados
    p = Params(stock_inicial_t=0, horizonte_dias=10, costo_mantener_usd_por_t_dia=0)
    base, _ = simular(p, serie, 1, n_replicas=20, longitud_bloque=2)
    historico, _ = simular(p, serie, 2, n_replicas=20, longitud_bloque=2)
    assert (historico['replicas'].costo_usd >= base['replicas'].costo_usd).all()
