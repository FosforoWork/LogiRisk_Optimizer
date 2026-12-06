"""Apoyo económico puro por exposición; no ejecuta órdenes ni Monte Carlo."""
import geopandas as gpd
from shapely.geometry import LineString, Point
from .flota import numero, proyectar
from .desvio import ultimo_punto_decision, elegir_alternativa


def recomendar_desvio(alerta, alternativa, residual, params, *, posicion, polilinea,
                       episodio, buffer_m, stock_disponible_t=None, r_respaldo_d=1,
                       residual_aplicable=True, p_persistencia=1.0):
    """Índice opcional del catálogo se mapea linealmente a p_blq (SUPUESTO)."""
    p_persistencia = numero(p_persistencia, 'p_persistencia')
    if p_persistencia > 1:
        raise ValueError('p_persistencia fuera de [0,1]')
    salida = dict(recomendacion='no desviar (estimación)', motivo='', terminos={},
                  supuestos=[], tipo='estimacion_condicional',
                  advertencia='no es una pérdida observada ni garantía', sensibilidad=[])
    catalogo = alternativa or {}
    alternativa, origen, distancia = elegir_alternativa(episodio,
        catalogo.get('alternativas_por_exclusion', []),
        catalogo.get('alternativa_general') if 'alternativas_por_exclusion' in catalogo else alternativa)
    salida['origen_alternativa'] = origen
    salida['distancia_exclusion_m'] = distancia
    salida['errores_exclusion'] = catalogo.get('errores_exclusion', [])
    salida['detalle_alternativa'] = ''
    if alternativa is not None:
        local = (origen == 'exclusion' and
                 alternativa.get('fuera_de_ruta_km', float('inf')) < alternativa.get('longitud_km', 0) / 2)
        descripcion = ('evita este punto caliente (desvío local)' if local else
            'evita este punto caliente (otra carretera; comprobar divergencia)' if origen == 'exclusion' else
            'alternativa general: no evita este bloqueo específico, solo sirve antes de salir')
        tiempo = alternativa.get('tiempo_h')
        base = catalogo.get('tiempo_base_h')
        extra_h = tiempo - base if isinstance(tiempo, (int, float)) and isinstance(base, (int, float)) else None
        salida['datos_alternativa'] = dict(extra_km_vs_principal=alternativa.get('extra_km_vs_principal'),
            tiempo_h=tiempo, tiempo_extra_h=extra_h)
        salida['detalle_alternativa'] = (f'{descripcion}; alternativa derivada de ruteo; '
            f"{'NO verificada' if not alternativa.get('verificada') else 'verificada según catálogo'}; disponibilidad real no verificada; "
            f"extra km={alternativa.get('extra_km_vs_principal', 'sin dato')}; tiempo catálogo h={tiempo if tiempo is not None else 'sin dato'}; "
            f"tiempo extra h={format(extra_h, '.2f') if extra_h is not None else 'sin dato de tiempo base/alternativa'}. "
            'Estimación condicional con supuestos; km y tiempo informativos, costo = costo extra diario × R.')
    if alternativa is None:
        salida['motivo'] = 'sin alternativa en catálogo'
        return salida
    # Evaluar avance antes de comprobar si la divergencia evita la exposición.
    decision = ultimo_punto_decision(posicion, polilinea, alternativa)
    salida['punto_decision'] = decision
    if decision.get('error'):
        salida['motivo'] = decision['estado']
        return salida
    if decision['estado'] == 'la alerta ya no permite desviar':
        salida['motivo'] = 'camión ya pasó el último punto de decisión; diverge antes del camión, la alerta ya no permite desviar'
        return salida
    cruce = ultimo_punto_decision(posicion, polilinea, alternativa, km_al_cruce=alerta['km_al_cruce'])
    _, crs = proyectar(polilinea)
    alt = gpd.GeoSeries([LineString(alternativa['geometria']['coordinates'])], crs=4326).to_crs(crs).iloc[0]
    punto = gpd.GeoSeries([Point(episodio['longitud'], episodio['latitud'])], crs=4326).to_crs(crs).iloc[0]
    if cruce['estado'] == 'la alternativa no evita la exposición detectada' or alt.intersects(punto.buffer(numero(buffer_m, 'buffer', estricto=True))):
        salida['motivo'] = 'la alternativa no evita la exposición: diverge después del bloqueo o cruza su buffer'
        return salida
    respaldo = numero(r_respaldo_d, 'R respaldo')
    valido = residual_aplicable and residual.get('estado') == 'estimación empírica'
    r = numero(residual['esperado_d'], 'R media') if valido else respaldo
    p90 = numero(residual['p90_d'], 'R P90') if valido else respaldo
    salida['residual'] = dict(residual)
    salida['fuente_R'] = 'residual empírico de cerrados (sesgo de censura)' if valido else 'SUPUESTO R de respaldo: n insuficiente o corte retrospectivo no aplicable'
    stock = numero(stock_disponible_t if stock_disponible_t is not None else alerta.get('stock_disponible_t', params.stock_inicial_t + params.stock_seguridad_t), 'stock disponible')
    def prob(valor, nombre):
        valor = numero(valor, nombre)
        if valor > 1:
            raise ValueError(nombre + ' fuera de [0,1]')
        return valor
    pex = prob(alternativa.get('p_ex', params.p_alternativa_disponible), 'p_ex')
    pblq = prob(alternativa.get('indice_riesgo', params.p_bloqueo_alternativa), 'p_blq')
    salida['supuestos'] = ['SUPUESTO: el bloqueo persiste con probabilidad 1 hasta la llegada; R medido en t, no en t+ETA',
        f'SUPUESTO p_persistencia={p_persistencia}: factor del beneficio esperado', 'SUPUESTO demanda, stock disponible y costos de Params; sin reposiciones durante R',
        'SUPUESTO p_ex: ' + ('catálogo.p_ex' if 'p_ex' in alternativa else 'Params.p_alternativa_disponible (prior ≈0,12)'),
        'SUPUESTO p_blq: ' + ('catálogo.indice_riesgo → probabilidad por identidad, sin calibración' if 'indice_riesgo' in alternativa else 'Params.p_bloqueo_alternativa'), salida['fuente_R']]
    def calcular(dias, p):
        demanda = params.demanda_diaria_t * dias
        deficit = max(0, demanda-stock)
        quiebre = params.costo_quiebre_usd_por_t * deficit
        costo = params.costo_extra_alternativa_usd_por_dia * dias
        beneficio = p * (1-pblq) * quiebre * p_persistencia
        return dict(p_persistencia=p_persistencia, R_d=dias, p_ex=p, p_blq=pblq, demanda_diaria_t=params.demanda_diaria_t,
            demanda_acumulada_t=demanda, cobertura_stock_t=stock, deficit_esperado_t=deficit,
            costo_quiebre_usd_por_t=params.costo_quiebre_usd_por_t,
            costo_extra_alternativa_usd_por_dia=params.costo_extra_alternativa_usd_por_dia,
            quiebre_evitado_usd=quiebre, costo_desvio_usd=costo,
            quiebre_evitado_esperado_usd=beneficio, costo_desvio_esperado_usd=p*costo,
            beneficio_neto_usd=beneficio-p*costo, desviar=beneficio-p*costo > 0)
    media = calcular(r, pex)
    salida['terminos'] = media
    salida['terminos_p90'] = calcular(p90, pex)
    salida['sensibilidad'] = [calcular(d, p) for d in sorted(set([r, p90])) for p in sorted(set([0., pex, 1.]))]
    salida['decision_sensible_a_R'] = media['desviar'] != salida['terminos_p90']['desviar']
    salida['recomendacion'] = 'DESVIAR (estimación)' if media['desviar'] else 'no desviar (estimación)'
    salida['motivo'] = ('stock cubre la interrupción' if media['deficit_esperado_t'] == 0 else
                        'beneficio esperado neto > 0' if media['desviar'] else 'beneficio esperado neto <= 0')
    if salida['decision_sensible_a_R']:
        salida['motivo'] += '; decisión sensible a R'
    if not alternativa['verificada']:
        salida['recomendacion'] += '; alternativa NO verificada: revisar en mapa antes de usar'
    return salida
