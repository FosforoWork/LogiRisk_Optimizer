"""Entradas cerradas y presupuestos del transporte (no límites científicos)."""
from datetime import datetime
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, AfterValidator, BeforeValidator, field_validator, create_model, model_validator
from dataclasses import fields
from logirisk.simulation import Params


def con_zona(v):
    if v.tzinfo is None or v.utcoffset() is None:
        raise ValueError('Se requiere zona horaria')
    return v

def fecha_iso(v):
    if isinstance(v, str):
        return datetime.fromisoformat(v.replace('Z', '+00:00'))
    return v

Fecha = Annotated[datetime, BeforeValidator(fecha_iso), AfterValidator(con_zona)]
Hash = Annotated[str, Field(pattern=r'^[0-9a-f]{64}$', max_length=64)]


class Cerrado(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)


class Vacio(Cerrado):
    pass


_parametros = {}
for campo in fields(Params):
    valor = getattr(Params(), campo.name)
    if isinstance(valor, bool):
        spec = (bool, Field(default=valor, strict=True))
    elif isinstance(valor, int):
        spec = (int, Field(default=valor, strict=True, ge=1, le=3660 if campo.name == 'horizonte_dias' else None))
    else:
        spec = (float, Field(default=valor, strict=True, ge=0, le=1 if campo.name.startswith('p_') else None))
    _parametros[campo.name] = spec
Parametros = create_model('Parametros', __base__=Cerrado, **_parametros)


class Seleccion(Cerrado):
    sha256: Hash | None = None
    ruta_id: str = Field(default='scz-cbba', max_length=64)
    desde: Fecha = datetime.fromisoformat('2021-01-01T00:00:00-04:00')
    hasta: Fecha | None = None
    incluir_d: bool = False
    buffer_m: float = Field(default=1000, ge=10, le=10000)
    umbral: float = Field(default=.3, ge=0, le=1)


    @field_validator('desde')
    @classmethod
    def rango_desde(cls, v):
        from zoneinfo import ZoneInfo
        d = v.astimezone(ZoneInfo('America/La_Paz')).date()
        if not datetime(1900,1,1).date() <= d <= datetime(2100,1,1).date():
            raise ValueError('Desde fuera del rango del control')
        return v


class Analitica(Seleccion):
    sha256: Hash
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False, strict=True)
    # Fechas se validan desde JSON, que admite ISO-8601 aun en modo estricto.
    params: Parametros = Field(default_factory=Parametros)


class Simulacion(Analitica):
    n_replicas: int = Field(default=1000, ge=1, le=20000)
    longitud_bloque: int = Field(default=14, ge=1, le=100000)
    seed: int = Field(default=0, ge=0, le=2**32-1)
    dias_replay: int = Field(default=90, ge=1, le=100000)


class Transporte(Cerrado):
    costo_km_usd: float = Field(ge=0)
    costo_espera_usd_h: float = Field(ge=0)
    penalizacion_retraso_usd_h: float = Field(default=0, ge=0)
    plazo_entrega_h: float | None = Field(default=None, ge=0)
    residual_media_h: float = Field(default=24, ge=0)
    residual_p90_h: float = Field(default=48, ge=0)
    reevaluacion_h: float = Field(default=1, ge=1/60)

    @model_validator(mode='after')
    def residual_ordenado(self):
        if self.residual_p90_h < self.residual_media_h:
            raise ValueError('P90 debe ser >= media')
        return self


class Flota(Analitica):
    transporte: Transporte | None = None
    politica: Literal["ahorro_estable", "esperar"] = "ahorro_estable"
    n_camiones: int = Field(default=3, ge=1, le=50)
    velocidad_kmh: float = Field(default=60., ge=1, le=150)
    ruido_m: float = Field(default=10., ge=0, le=1000)
    intervalo_s: int = Field(default=30, ge=1, le=3600)
    seed: int = Field(default=0, ge=0, le=2**32-1)


class Corte(Flota):
    inicio: Fecha | None = None
    escalon_s: float = Field(default=60, ge=0)
    duracion_s: float | None = Field(default=None, ge=0, le=2678400)
    t: Fecha | None = None
    minimo_n: int = Field(default=10, ge=1, le=100000)
    stock_disponible_t: float | None = Field(default=None, ge=0)
    r_respaldo_d: float = Field(default=1., ge=0)
    p_persistencia: float = Field(default=1., ge=0, le=1)


class Posiciones(Flota):
    inicio: Fecha | None = None
    escalon_s: float = Field(default=60., ge=0)
    duracion_s: float | None = Field(default=None, ge=0, le=2678400)
    limit: int = Field(default=200, ge=1, le=1000)
    offset: int = Field(default=0, ge=0)
