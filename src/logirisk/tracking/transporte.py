"""Costos pendientes de transporte; supuestos editables, sin inventarios.

La regla de ahorro estable compara dos escenarios de duración, no optimiza
una distribución de pérdidas ni certifica disponibilidad de una carretera.
"""
from dataclasses import asdict, dataclass
import math
from numbers import Real


def _numero(valor, nombre, *, positivo=False):
    if (isinstance(valor, bool) or not isinstance(valor, Real)
            or not math.isfinite(valor) or valor < 0 or (positivo and valor == 0)):
        raise ValueError(f'{nombre} debe ser finito y {"positivo" if positivo else "no negativo"}')
    return float(valor)


@dataclass(frozen=True)
class TransporteParams:
    """USD/km, USD/h y horas desde la salida; ningún costo está calibrado.

    costo_km_usd debe integrar las partidas de circulación elegidas por el
    usuario; costo_espera_usd_h, las de inmovilización, sin duplicarlas.
    plazo_entrega_h es relativo a la salida de cada camión.
    """
    costo_km_usd: float
    costo_espera_usd_h: float
    penalizacion_retraso_usd_h: float = 0.0
    plazo_entrega_h: float | None = None
    residual_media_h: float = 24.0
    residual_p90_h: float = 48.0
    reevaluacion_h: float = 1.0

    def __post_init__(self):
        for nombre, valor in asdict(self).items():
            if nombre == 'plazo_entrega_h' and valor is None:
                continue
            _numero(valor, nombre, positivo=nombre == 'reevaluacion_h')
        if self.residual_p90_h < self.residual_media_h:
            raise ValueError('residual_p90_h debe ser >= residual_media_h')


def evaluar_transporte(params, *, km_principal, horas_principal,
                       km_alternativa=None, horas_alternativa=None,
                       espera_media_h=None, espera_p90_h=None,
                       transcurrido_h=0, espera_alt_media_h=0, espera_alt_p90_h=0):
    """Compara costos desde la decisión; excluye costos ya incurridos.

    horas_principal/alternativa son horas de circulación restantes, excluida
    la espera. Las esperas deben estar expresadas al arribo al bloqueo, no
    nuevamente al instante de decisión. El llamador valida la accesibilidad.
    Sin plazo, no se cobra penalización. Se desvía exclusivamente si ambas
    diferencias son estrictamente positivas; empate o desacuerdo → esperar.
    """
    if not isinstance(params, TransporteParams):
        raise ValueError('params debe ser TransporteParams')
    principal_km = _numero(km_principal, 'km_principal')
    principal_h = _numero(horas_principal, 'horas_principal')
    transcurrido = _numero(transcurrido_h, 'transcurrido_h')
    media = _numero(params.residual_media_h if espera_media_h is None else espera_media_h, 'espera_media_h')
    p90 = _numero(params.residual_p90_h if espera_p90_h is None else espera_p90_h, 'espera_p90_h')
    alt_media = _numero(espera_alt_media_h, 'espera_alt_media_h')
    alt_p90 = _numero(espera_alt_p90_h, 'espera_alt_p90_h')
    if p90 < media or alt_p90 < alt_media:
        raise ValueError('espera P90 debe ser >= espera media')
    if (km_alternativa is None) != (horas_alternativa is None):
        raise ValueError('alternativa requiere km y horas juntos')
    hay_alternativa = km_alternativa is not None
    alt_km = _numero(km_alternativa, 'km_alternativa') if hay_alternativa else None
    alt_h = _numero(horas_alternativa, 'horas_alternativa') if hay_alternativa else None

    def costo(km, horas, espera):
        llegada_h = transcurrido + horas + espera
        retraso = max(0., llegada_h - params.plazo_entrega_h) if params.plazo_entrega_h is not None else 0.
        circulacion = km * params.costo_km_usd
        inmovilizacion = espera * params.costo_espera_usd_h
        penalizacion = retraso * params.penalizacion_retraso_usd_h
        total = circulacion + inmovilizacion + penalizacion
        if not math.isfinite(total):
            raise ValueError('costo calculado no finito')
        return dict(circulacion_usd=circulacion, espera_usd=inmovilizacion,
                    penalizacion_usd=penalizacion, total_usd=total,
                    llegada_desde_salida_h=llegada_h, retraso_h=retraso)

    escenarios = []
    for nombre, espera, espera_alt in [('media', media, alt_media), ('p90', p90, alt_p90)]:
        principal = costo(principal_km, principal_h, espera)
        alternativa = costo(alt_km, alt_h, espera_alt) if hay_alternativa else None
        ahorro = principal['total_usd'] - alternativa['total_usd'] if alternativa else None
        escenarios.append(dict(escenario=nombre, espera_h=espera, espera_alt_h=espera_alt,
                               principal=principal, alternativa=alternativa, ahorro_usd=ahorro,
                               desviar=ahorro is not None and ahorro > 0))
    desviar = all(e['desviar'] for e in escenarios)
    sensible = escenarios[0]['desviar'] != escenarios[1]['desviar']
    motivo = ('sin alternativa accesible' if not hay_alternativa else
              'ahorro estrictamente positivo en media y P90' if desviar else
              'decisión sensible a duración: esperar y reevaluar' if sensible else
              'sin ahorro estable: esperar y reevaluar')
    salida = dict(recomendacion='desviar' if desviar else 'esperar', motivo=motivo,
                  sensibilidad=escenarios, decision_sensible_a_R=sensible,
                  tipo='estimacion_condicional', supuestos=asdict(params),
                  advertencia='Costos SUPUESTOS; comparación de escenarios, no garantía ni probabilidad calibrada.')
    for e in escenarios:
        nombre = e['escenario']
        salida[f'costos_esperar_{nombre}_usd'] = e['principal']['total_usd']
        salida[f'costos_desviar_{nombre}_usd'] = e['alternativa']['total_usd'] if e['alternativa'] else None
        salida[f'ahorro_{nombre}_usd'] = e['ahorro_usd']
    return salida
