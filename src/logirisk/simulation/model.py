"""Parámetros de una empresa sintética; ningún valor representa una empresa real."""
from dataclasses import dataclass, fields
import math
from numbers import Integral, Real


@dataclass(frozen=True)
class Params:
    """Unidades: stocks y demanda en toneladas (demanda por día); L y horizonte
    en días enteros; costos en USD/t, USD/(t·día) y USD/día, respectivamente.
    TODOS los defaults empresariales son SUPUESTOS editables.
    p_alternativa_disponible=0.12: prior derivado de episodios que declaran el campo ABC
    alternativa_de_circulación_o_desvios, no verificado en terreno.
    p_bloqueo_alternativa=0: SUPUESTO, alternativa declarada libre de bloqueos.
    La seguridad se añade al stock inicial; no cambia el tamaño de los pedidos.
    """
    demanda_diaria_t: float = 1.0
    stock_inicial_t: float = 7.0
    stock_seguridad_t: float = 0.0
    lead_time_dias: int = 7
    horizonte_dias: int = 365
    costo_quiebre_usd_por_t: float = 100.0
    costo_mantener_usd_por_t_dia: float = 0.5
    costo_extra_alternativa_usd_por_dia: float = 10.0
    p_alternativa_disponible: float = 0.12
    p_bloqueo_alternativa: float = 0.0
    stock_seguridad_mitigado_t: float = 7.0
    usar_alternativa: bool = False

    def __post_init__(self):
        for f in fields(self):
            valor = getattr(self, f.name)
            if f.name == 'usar_alternativa':
                if type(valor) is not bool:
                    raise ValueError('usar_alternativa debe ser bool')
            elif f.name in ('lead_time_dias', 'horizonte_dias'):
                if (isinstance(valor, bool) or not isinstance(valor, Integral)) or valor < 1:
                    raise ValueError(f'{f.name} debe ser entero positivo')
            elif isinstance(valor, bool) or not isinstance(valor, Real) or not math.isfinite(valor) or valor < 0:
                raise ValueError(f'{f.name} debe ser numérico, finito y no negativo')
            elif f.name.startswith('p_') and valor > 1:
                raise ValueError(f'{f.name} debe estar en [0, 1]')
