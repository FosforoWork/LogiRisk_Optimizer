"""JSON estándar, fechas Bolivia y esquema por ruta de columna."""
from datetime import date, datetime
import math
import json
import numpy as np
import pandas as pd

ZONA = 'America/La_Paz'
HIST = 'medicion_historica'
COND = 'estimacion_condicional'
SIM = 'simulado'
ENTEROS = {'id_episodio', 'id_evento', 'id_replica', 'escenario', 'dia', 'mes', 'n', 'n_filas',
           'n_episodios', 'n_abiertos', 'dias_bloqueados', 'dias_observados', 'n_anios_observados',
           'n_tramo', 'n_candidatos', 'residual_n', 'residual_n_cerrados'}


def limpiar(valor, campo=''):
    if isinstance(valor, pd.DataFrame):
        return [limpiar(r) for r in valor.to_dict('records')]
    if isinstance(valor, dict):
        return {str(k): limpiar(v, str(k)) for k, v in valor.items()}
    if isinstance(valor, (list, tuple, np.ndarray)):
        return [limpiar(v, campo) for v in valor]
    if valor is None or valor is pd.NA or valor is pd.NaT:
        return None
    if isinstance(valor, (datetime, pd.Timestamp, date, np.datetime64)):
        t = pd.Timestamp(valor)
        if pd.isna(t):
            return None
        return (t.tz_localize(ZONA) if t.tzinfo is None else t.tz_convert(ZONA)).isoformat()
    if isinstance(valor, (bool, np.bool_)):
        return bool(valor)
    if isinstance(valor, (int, np.integer)):
        return int(valor)
    if isinstance(valor, (float, np.floating)):
        if not math.isfinite(valor):
            return None
        return int(valor) if campo in ENTEROS and float(valor).is_integer() else float(valor)
    return valor


def unidad(c):
    if c == 'incluir_d':
        return 'adimensional'
    if c == 'mes':
        return 'mes del año'
    if c in {'lat', 'lon', 'latitud', 'longitud', 'coordinates', 'punto', 'semilado_grados'}:
        return 'grado'
    if c in {'demanda_diaria_t'}:
        return 't/día'
    if 'usd_por_t_dia' in c:
        return 'USD/(t·día)'
    if 'usd_por_t' in c:
        return 'USD/t'
    if 'usd_por_dia' in c:
        return 'USD/día'
    if c == 'costo_km_usd':
        return 'USD/km'
    if c.endswith('usd_h'):
        return 'USD/h'
    if 'usd' in c or c == 'costo':
        return 'USD'
    if c.endswith('_t') or c == 'unidades_faltantes':
        return 't'
    if c == 'velocidad_kmh':
        return 'km/h'
    if c.endswith('_km') or c.startswith('km_'):
        return 'km'
    if c.endswith('_m'):
        return 'm'
    if c.endswith('_s'):
        return 's'
    if c.endswith('_h') or c == 'horas_base':
        return 'h'
    if c.endswith('_min'):
        return 'min'
    if c == 'frecuencia_anual':
        return 'episodios/año'
    if 'dias' in c or c.endswith('_d'):
        return 'día'
    if c.startswith('id_') or c in {'id', 'tramo', 'escenario'}:
        return 'identificador'
    if c == 'dia':
        return 'índice de día'
    if c == 'bytes':
        return 'byte'
    if c in ENTEROS or c.startswith('puntos_') or c in {'limit', 'offset', 'total'}:
        return 'conteo'
    return 'adimensional'


def tipo_columna(c, ruta):
    if any(x in ruta for x in ('viajes', 'decisiones', 'transporte')) or c in {'costo_acumulado_usd', 'espera_h', 'distancia_recorrida_m'}:
        return COND
    if c in {'indice', 'n_insuficiente', 'edad_dato_h', 'fecha_consulta_max', 'residual_n', 'residual_n_cerrados',
             'id_evento', 'tramo', 'dia_historico', 'duracion_h', 'bloqueado_historico'}:
        return HIST
    if any(x in ruta for x in ('escenarios', 'comparacion', 'replicas', 'quiebre', 'sensibilidad', 'terminos', 'supuestos', 'parametros', 'recomendaciones', 'diario')):
        return COND
    if c.startswith('residual_') and c not in {'residual_estado'}:
        return COND
    if ('posiciones' in ruta or 'alertas[]' in ruta) and c not in {'id_episodio'}:
        return SIM
    if c.startswith('km_') or c in {'horas_base', 'longitud_km', 'fuente', 'procedencia_longitud'} or any(x in ruta for x in ('geojson', 'geometria', 'alternativa_elegida')) or c.startswith(('puntos_', 'longitud_', 'delta_')) or c == 'tolerancia_m':
        return COND
    return HIST


def esquema(datos):
    salida = {}
    def visitar(v, ruta='', campo=''):
        if isinstance(v, pd.DataFrame):
            for c in v.columns:
                serie = v[c]
                muestra = next((x for x in serie if not (pd.api.types.is_scalar(x) and pd.isna(x))), None)
                if muestra is None:
                    from pandas.api.types import is_bool_dtype, is_integer_dtype, is_numeric_dtype
                    muestra = (False if is_bool_dtype(serie.dtype) else 0 if c in ENTEROS or is_integer_dtype(serie.dtype)
                               else 0.0 if is_numeric_dtype(serie.dtype) else None)
                visitar(muestra, f'{ruta}[].{c}', c)
            return
        if isinstance(v, dict):
            for k, x in v.items():
                visitar(x, f'{ruta}.{k}' if ruta else str(k), str(k))
            return
        if isinstance(v, (list, tuple, np.ndarray)):
            for x in v:
                visitar(x, ruta+'[]', campo)
            return
        x = limpiar(v, campo)
        js = 'boolean' if isinstance(x, bool) else 'integer' if isinstance(x, int) else 'number' if isinstance(x, float) else 'null' if x is None else 'string'
        if x is None and ruta in salida:
            return
        salida[ruta] = dict(json=js, unidad='adimensional' if isinstance(x, bool) else unidad(campo), tipo=tipo_columna(campo, ruta), nullable=True)
    visitar(datos)
    return salida


def codificar(datos):
    return json.dumps(limpiar(datos), ensure_ascii=True, allow_nan=False, separators=(',', ':'), sort_keys=True).encode()
