"""Textos propios del transporte y constantes compartidas del producto."""
from logirisk.ui.resultados import LIMITES
from logirisk.ui.tracking import BANNER
from logirisk.tracking.flota import ROTULO
from logirisk.tracking.residual import SESGO
from logirisk.tracking.desvio import REGLA

SUPUESTO = 'SUPUESTO: todos los parámetros de empresa son sintéticos. Las pérdidas simuladas no son pérdidas observadas.'
RUTA = 'ruta NO verificada en mapa; extremos aproximados'
EXPOSICION = 'exposición coincidente, no bloqueo confirmado; coordenada = inicio de sección, no ubicación exacta del bloqueo'
FUENTE = 'fecha_fin es cota superior; abiertos usan fin provisional; resolución aproximada 2 h; subregistro desconocido'
DIARIO = [
    'Trayectoria diaria única y determinista del replay: estimación condicional con parámetros SUPUESTO, no una esperanza.',
    'Inventario y pedidos se reinician al inicio de la ventana, sin pipeline previo. Sin backorder: cada faltante se pierde.',
    'inventario_t es el saldo al cierre del día. pedido_liberado_t es la demanda por el lead time; arribo_t llega el primer día libre y acumula los pedidos retenidos.',
    'bloqueado_historico es medición histórica de exposición coincidente, no bloqueo confirmado. El escenario 1 ignora los bloqueos (bloqueo_aplicado es falso).',
    'uso_alternativa marca el día en que el escenario 3 paga el desvío; su disponibilidad sale de una semilla fija 0, no de disponibilidad observada.',
]
METODOLOGIA = '''Conflicto: estado LIKE `e -%`; puede incluir causas no sociales. `d -%` es una segunda clase de amenaza opcional, fusionada por separado.

Episodio: misma coordenada, intervalos separados por no más de 24 h; se fusiona toda la historia antes de seleccionar intersecciones con la ventana. Fechas locales Bolivia, sin conversión UTC. Episodios abiertos: fin provisional en la última consulta.

Resolución ~2 h. `fecha_fin` es cota superior del fin real. La coordenada corresponde al inicio de sección; no es la ubicación exacta del bloqueo. Subregistro desconocido: solo se mide lo publicado por ABC.

Medición histórica: episodios, métricas y días de exposición del replay. Estimación condicional: todos los costos, quiebres y stocks, incluso en replay. Todos los parámetros de empresa son SUPUESTO.

Bootstrap circular conjunto: preserva simultaneidad y persistencia dentro del bloque; puede truncar episodios y unir extremos del calendario. Los resultados dependen de ventana, bloque, horizonte y semilla.

Tracking y residual empírico se muestran aparte en Tracking (simulado), sin modificar el motor de inventario. No se modelan GPS real, tráfico, rutas alternativas reales, capacidad vial, subregistro, pedidos previos al día cero, backorders ni valor terminal de inventario. El desvío es una palanca probabilística hipotética; no una recomendación de carretera.'''
CAPTIONS = {
    'buffer': 'En catálogo, buffer_m declarado por tramo prevalece sobre el buffer general.',
    'perfil': 'km acumulados sobre polilínea (aproximación UTM local, ~0,1 %).',
    'viaje': 'Un episodio de 2 h cuenta el día completo; no es la probabilidad de que un viaje se interrumpa. Fracción de días calendario con exposición posible; no predice persistencia durante el viaje ni suma horas de demora. Distribución por tramo no aditiva por simultaneidad.',
    'indice': 'Índice = fracción de días bloqueados × min(1, P90 / 7 días). Cero actividad observada no garantiza seguridad.',
    'comparacion': 'Interrupción=2−1; ahorro=2−3; riesgo residual=3−1 en USD, no probabilidad. Ahorro ≥ 0 no está garantizado. Stock recomendado: seguridad TOTAL adicional al stock inicial, cuantil muestral 95% del déficit pico para este horizonte, no incremento sobre la seguridad configurada ni garantía fuera de muestra.',
    'replay': 'Trayectoria única determinista, no una esperanza. Mayor número de días bloqueados; empate: ventana más reciente. Inventario y despachos reiniciados sin pipeline previo. Alternativa con semilla fija 0, no disponibilidad observada.',
    'tracking': 'Hora local Bolivia; ahora = fin de cobertura, no reloj en vivo. Corte independiente del Monte Carlo. Viaje único, salidas escalonadas, última posición disponible; edad GPS y ETA sintéticas. Tiempo base independiente de velocidad.',
}


def metodologia():
    return dict(secciones=[dict(id='metodologia', titulo='Metodología y limitaciones', texto=METODOLOGIA),
                           dict(id='atribucion', titulo='Límites de atribución', texto=LIMITES)],
                banner_tracking=BANNER, rotulo_flota=ROTULO, regla_desvio=REGLA,
                sesgo_residual=SESGO, captions=CAPTIONS)

# Literales de captions y avisos de app.py al migrar fase 1.
CAPTIONS.update({'ui_01': 'SUPUESTO: todos los parámetros de empresa son sintéticos. Las pérdidas simuladas no son '
          'pérdidas observadas.',
 'ui_02': 'Fuente: ABC vía transitabilidad-bolivia. Actualización de la fuente cada 2 h; fecha_fin '
          'es cota superior, no fin exacto.',
 'ui_03': 'Sin snapshot. Usa Actualizar datos históricos o configura LOGIRISK_DATA_DIR con un '
          'data.csv local.',
 'ui_04': 'Snapshot sin filas: no hay cobertura disponible. Puedes actualizar los datos.',
 'ui_05': 'Ruta NO verificada en mapa; extremos aproximados.',
 'ui_06': 'Un episodio de 2 h cuenta el día completo; no es la probabilidad de que un viaje se '
          'interrumpa. Fracción de días calendario con exposición posible; no predice persistencia '
          'durante el viaje ni suma horas de demora. Distribución por tramo no aditiva por '
          'simultaneidad.',
 'ui_07': 'Puntos: episodios reales en coordenadas de inicio de sección. Verde→rojo: índice. Color '
          'por índice de tramo; n_insuficiente visible. Línea discontinua si NO verificada en '
          'catálogo; buffer de asignación no dibujado.',
 'ui_08': 'Índice = fracción de días bloqueados × min(1, P90 / 7 días). Cero actividad observada '
          'no garantiza seguridad.',
 'ui_09': 'Hora local Bolivia; ahora = fin de cobertura, no reloj en vivo. Corte independiente del '
          'Monte Carlo.',
 'ui_10': 'orden de magnitud ≈2–3 h típico (cron de 2 h + retraso reporte→consulta 1,1–1,25 h '
          'mediana); P99 hasta ~9,5 h. edad_dato_h no incluye cron de 2 h ni retraso '
          'reporte→consulta de 1,1–9,5 h.',
 'ui_11': 'Tiempo base de viaje y velocidad del tracking (60 km/h por defecto) son supuestos '
          'independientes; el tracking no deriva su velocidad del tiempo base.',
 'ui_12': 'tramo_primer_cruce indica el primer cruce con el buffer; puede diferir del tramo '
          'asignado por asignar_episodios (buffer de hasta 1 km). km: aproximación UTM (~0,1 %).',
 'ui_13': 'Estimación condicional — SUPUESTO. Costos USD; demanda y stocks en toneladas. No son '
          'pérdidas observadas.',
 'ui_14': 'Interrupción=2−1; ahorro=2−3; riesgo residual=3−1 en USD, no probabilidad. Ahorro ≥ 0 '
          'no está garantizado. Stock recomendado: seguridad TOTAL adicional al stock inicial, '
          'cuantil muestral 95% del déficit pico para este horizonte, no incremento sobre la '
          'seguridad configurada ni garantía fuera de muestra.',
 'ui_15': 'Criterio: mayor número de días bloqueados de la selección; empate → ventana más '
          'reciente.',
 'ui_16': 'Estimación condicional de empresa SUPUESTO sobre esa exposición histórica',
 'ui_17': 'trayectoria única determinista, no una esperanza',
 'ui_18': 'SUPUESTO: disponibilidad de la alternativa en escenario 3 mediante sorteos con semilla '
          'fija 0; no es disponibilidad observada. El ahorro del replay depende de ese sorteo.',
 'ui_19': 'Trazas del replay: evento real → tramo → déficit supuesto (t) → costo supuesto (USD).',
 'ui_20': 'En catálogo, buffer_m declarado por tramo prevalece sobre el buffer general.',
 'ui_21': 'Ventana inválida o sin cobertura: el inicio debe ser anterior al fin disponible.',
 'ui_22': 'Ventana recortada a la cobertura disponible.',
 'ui_23': 'Sin episodios en la ventana elegida.',
 'ui_24': 'Una ventana de viaje hasta el corte; salidas escalonadas uniformemente. Última posición '
          'por camión; cadencia GPS y llegada exacta; edad GPS efectiva. ETA = velocidad constante '
          'supuesta.',
 'ui_25': 'Sin quiebres de inventario en el replay bajo estos supuestos.',
 'ui_26': 'Hora posterior a cobertura: abiertos persistidos por supuesto, sin confirmación actual.',
 'ui_27': 'Sin episodios activos en la hora de referencia; no se inventan alertas.',
 'ui_28': 'Serie sin días bloqueados en la ventana y selección geográfica; no se ejecuta '
          'simulación ni replay.',
 'ui_29': 'Sin episodio activo atribuible ese día; no se inventa una causa previa.',
 'ui_30': 'Sin red o actualización fallida; snapshot anterior conservado.',
 'ui_31': 'Sin exposición coincidente en la trayectoria restante; hay episodios activos en otras '
          'posiciones.',
 'ui_32': 'Medición: id_evento, tramo, dia_historico',
 'ui_33': 'Estimación condicional — SUPUESTO'})
