/** Transporte manual: src/logirisk/api prevalece sobre ejemplos abreviados. */
export type Tipo = "medicion_historica" | "estimacion_condicional" | "simulado";
export type Json = null | boolean | number | string | Json[] | { [clave: string]: Json };
export interface Cobertura {
  desde: string | null;
  hasta: string | null;
}
export interface Columna {
  json: "boolean" | "integer" | "number" | "null" | "string";
  unidad: string;
  tipo: Tipo;
  nullable: boolean;
}
export interface Sobre<T> {
  sha256: string | null;
  cobertura: Cobertura;
  advertencias: string[];
  esquema: Record<string, Columna>;
  datos: T;
  sha256_catalogo?: string;
}
export interface SobreError {
  sha256: string | null;
  cobertura: Cobertura;
  advertencias: string[];
  esquema: Record<string, Columna>;
  error: { codigo: string; mensaje: string };
  datos?: Json;
}
export interface Pagina<T> {
  filas: T[];
  limit: number;
  offset: number;
  total: number;
  hay_mas: boolean;
}
export interface Ventana {
  desde: string;
  hasta: string;
}
/** buffer_m 10..10000; umbral 0..1. Validación autoritativa: esquemas.py. */
export interface Seleccion {
  sha256?: string | null;
  ruta_id?: string;
  desde?: string;
  hasta?: string | null;
  incluir_d?: boolean;
  buffer_m?: number;
  umbral?: number;
}
export interface Estado {
  disponible: boolean;
  legible: boolean;
  solo_lectura: boolean;
  bytes: number | null;
  modificacion: string | null;
  referencia_desvio: number | null;
  fuente: string;
  estado: string;
}
export interface Actualizacion {
  estado: "al día" | "hay cambios" | "sin red" | "actualizado";
  hash_remoto: string | null;
  descargado: boolean;
  snapshot_conservado: boolean;
  solo_lectura: boolean;
}
export interface Metricas {
  n_episodios: number;
  frecuencia_anual: number | null;
  duracion_media_dias: number | null;
  p90_dias: number | null;
  dias_bloqueados: number;
  fraccion_dias_bloqueados: number | null;
  n_abiertos: number;
  n_insuficiente: boolean;
  indice: number | null;
}
export interface Tramo extends Metricas {
  id_tramo: string;
}
export interface RutaMetricas extends Metricas {
  id_ruta: string;
}
export interface Perfil extends Tramo {
  km_inicio: number;
  km_fin: number;
  critico: boolean;
}
export interface Pooling extends RutaMetricas {
  id_tramo: string;
  n_tramo: number;
}
export interface Asignacion {
  id_episodio: number;
  id_tramo: string;
  distancia_m: number;
  n_candidatos: number;
  ambiguo: boolean;
}
export interface Estacionalidad {
  mes: number;
  n: number;
  dias_bloqueados: number;
  dias_observados: number;
  n_anios_observados: number;
  fraccion_dias_expuestos: number | null;
}
export interface Corredor {
  ruta: {
    id: string;
    nombre: string;
    tramos: string[];
    verificada: boolean;
    fuente_geometria: string;
  };
  perfil: Perfil[];
  tramos: Tramo[];
  rutas: RutaMetricas[];
  pooling: Pooling[];
  asignaciones: Asignacion[];
  estacionalidad: Estacionalidad[];
  alertas_tramos: Tramo[];
  alertas_rutas: RutaMetricas[];
  viaje: {
    horas_base: number;
    fuente: string;
    error: string | null;
    longitud_km: number | null;
    probabilidad: number;
    procedencia_longitud: string;
    por_tramo: Pick<Tramo, "id_tramo" | "n_episodios" | "fraccion_dias_bloqueados">[];
  };
  solicitud: Seleccion;
  ventana_efectiva: Ventana;
}
export type Coordenada = [number, number];
export interface Linea {
  type: "LineString";
  coordinates: Coordenada[];
}
export interface Simplificacion {
  puntos_originales: number;
  puntos_simplificados: number;
  longitud_original_km: number;
  longitud_simplificada_km: number;
  delta_longitud_km: number;
}
export interface Geometria extends Simplificacion {
  uso: "mapa" | "3d";
  tolerancia_m: number;
  por_tramo: (Simplificacion & { id_tramo: string })[];
  geojson: {
    type: "FeatureCollection";
    features: {
      type: "Feature";
      id: string;
      properties: { id_tramo: string; nombre: string; verificada: boolean };
      geometry: Linea;
    }[];
  };
}
export interface Episodio {
  id_episodio: number;
  latitud: number;
  longitud: number;
  inicio: string;
  fin: string;
  abierto: boolean;
  n_filas: number;
  duracion_d: number;
  clase: "e" | "d";
}
/** El CSV conserva columnas adicionales: no existe un ID estable de fila. */
export interface Origen {
  [columna: string]: Json;
  id_episodio: number;
  fecha_reporte: string;
  fecha_consulta: string;
  fecha_fin: string | null;
  latitud: number;
  longitud: number;
  estado: string | null;
  sección: string | null;
  evento: string | null;
  alternativa_de_circulación_o_desvios: string | null;
}
export type Episodios = Pagina<Episodio> & { solicitud: Seleccion; ventana_efectiva: Ventana };
export interface Params {
  demanda_diaria_t: number;
  stock_inicial_t: number;
  stock_seguridad_t: number;
  lead_time_dias: number;
  horizonte_dias: number;
  costo_quiebre_usd_por_t: number;
  costo_mantener_usd_por_t_dia: number;
  costo_extra_alternativa_usd_por_dia: number;
  p_alternativa_disponible: number;
  p_bloqueo_alternativa: number;
  stock_seguridad_mitigado_t: number;
  usar_alternativa: boolean;
}
export interface Parametro {
  nombre: keyof Params;
  default: number | boolean;
  json: "boolean" | "integer" | "number";
  unidad: string;
  tipo: "estimacion_condicional";
  rotulo: "SUPUESTO";
  minimo: number | null;
  maximo: number | null;
  maximo_transporte: number | null;
}
export interface Parametros {
  parametros: Parametro[];
}
export interface Analitica extends Seleccion {
  sha256: string;
  params?: Partial<Params>;
}
export interface SolicitudSimulacion extends Analitica {
  n_replicas?: number;
  longitud_bloque?: number;
  seed?: number;
  dias_replay?: number;
}
export type Escenario = "1" | "2" | "3";
export interface Replica {
  costo_usd: number;
  dias_quiebre: number;
  unidades_faltantes: number;
  deficit_pico_t: number;
}
export interface Resumen {
  costo_esperado_usd: number;
  costo_p95_usd: number;
  probabilidad_quiebre: number;
  dias_quiebre_p50: number;
  dias_quiebre_p95: number;
  stock_seguridad_recomendado_t: number;
  q_stock: number;
  tipo: "estimacion_condicional";
  supuestos: Params;
}
export interface Comparacion {
  costo_interrupcion_usd: number;
  ahorro_mitigacion_usd: number;
  riesgo_residual_usd: number;
}
export type Simulacion =
  | {
      resultado_id: string;
      estado: "calculado";
      escenarios: Record<Escenario, Resumen>;
      comparacion: Comparacion;
    }
  | {
      resultado_id: null;
      estado: "sin_dias_bloqueados";
      escenarios: Record<string, never>;
      comparacion: null;
    };
/** Resumen del replay; las series diarias se consultan en replay/diario. */
export interface Replay {
  tipo: "estimacion_condicional";
  supuestos: Params;
  ventana: Ventana & { tipo: "medicion_historica"; dias_bloqueados: number };
  escenarios: Record<Escenario, Resumen & { replicas: Replica[] }>;
  comparacion: Comparacion;
  nota: string;
}
export interface Quiebre {
  id_quiebre: string;
  escenario: number;
  id_replica: number | null;
  dia: number;
  id_evento: number | null;
  tramo: string | null;
  duracion_h: number | null;
  unidades_faltantes: number;
  costo: number;
  atribucion_multiple: boolean;
  dia_historico: string;
}
export interface Trazas {
  quiebres: Quiebre[];
  limit: number;
  offset: number;
  total: number;
  hay_mas: boolean;
  limites: string;
}
export interface Cadena {
  quiebre: Pagina<Quiebre>;
  eventos: Pagina<Episodio>;
  filas: Pagina<Origen>;
  limites: string;
}
export interface TransporteParams {
  costo_km_usd: number;
  costo_espera_usd_h: number;
  penalizacion_retraso_usd_h?: number;
  plazo_entrega_h?: number | null;
  residual_media_h?: number;
  residual_p90_h?: number;
  reevaluacion_h?: number;
}
export interface Muestra {
  estado?: string;
  ruta_utilizada?: string;
  costo_acumulado_usd?: number;
  espera_h?: number;
  distancia_recorrida_m?: number;
  id_camion: string;
  t: string;
  distancia_m: number;
  velocidad_kmh: number;
  simulado: boolean;
  rotulo: string;
  lon: number;
  lat: number;
}
export interface Posicion extends Muestra {
  estado: string;
  edad_gps_s: number;
}
export interface Alerta {
  id_camion: string;
  id_episodio: number;
  severidad: string;
  n_insuficiente: boolean;
  indice: number | null;
  km_al_cruce: number;
  km_ruta_cruce: number;
  eta_min: number;
  edad_dato_h: number | null;
  fecha_consulta_max: string | null;
  filas_origen: Origen[];
  tipo: "simulado";
  simulado: boolean;
  rotulo: string;
  edad_dato_declarada: string;
  residual_estado: string;
  residual_esperado_d: number | null;
  residual_mediana_d: number | null;
  residual_p90_d: number | null;
  residual_n: number;
  residual_n_cerrados: number;
  tramo_primer_cruce: string;
}
export interface Terminos {
  p_persistencia: number;
  R_d: number;
  p_ex: number;
  p_blq: number;
  demanda_diaria_t: number;
  demanda_acumulada_t: number;
  cobertura_stock_t: number;
  deficit_esperado_t: number;
  costo_quiebre_usd_por_t: number;
  costo_extra_alternativa_usd_por_dia: number;
  quiebre_evitado_usd: number;
  costo_desvio_usd: number;
  quiebre_evitado_esperado_usd: number;
  costo_desvio_esperado_usd: number;
  beneficio_neto_usd: number;
  desviar: boolean;
}
export interface PuntoDecision {
  estado: string;
  regla: string;
  punto?: Coordenada;
  km_decision?: number;
  verificada?: boolean;
  error?: boolean;
}
export interface Alternativa {
  nombre: string;
  verificada: boolean;
  fuente_geometria: string | null;
  geometria: null;
  geometria_ref: string;
  tramo: string | null;
  excluye: {
    lat: number;
    lon: number;
    semilado_grados: number;
    n_episodios: number;
    nota: string;
  } | null;
  longitud_km: number | null;
  tiempo_h: number | null;
  extra_km_vs_principal: number | null;
  fuera_de_ruta_km: number | null;
  p_ex: number | null;
  indice_riesgo: number | null;
}
export interface Recomendacion {
  id_camion: string;
  id_episodio: number;
  recomendacion: string;
  motivo: string;
  terminos: Terminos | Record<string, never>;
  terminos_p90: Terminos | null;
  supuestos: string[];
  tipo: "estimacion_condicional";
  advertencia: string;
  sensibilidad: Terminos[];
  origen_alternativa: string | null;
  distancia_exclusion_m: number | null;
  errores_exclusion: string[];
  detalle_alternativa: string | null;
  datos_alternativa: {
    extra_km_vs_principal: number | null;
    tiempo_h: number | null;
    tiempo_extra_h: number | null;
  } | null;
  punto_decision: PuntoDecision | null;
  residual: ResidualDecision | null;
  fuente_R: string | null;
  decision_sensible_a_R: boolean | null;
  alternativa_elegida: Alternativa | null;
}
/** Join de quiebres con origen: puede faltar toda la fila fuente. */
export interface OrigenTraza extends Quiebre {
  [columna: string]: Json;
  id_episodio: number | null;
  fecha_reporte: string | null;
  fecha_consulta: string | null;
  fecha_fin: string | null;
  latitud: number | null;
  longitud: number | null;
  estado: string | null;
  sección: string | null;
  evento: string | null;
  alternativa_de_circulación_o_desvios: string | null;
}
export interface ResidualDecision {
  estado: string;
  esperado_d: number | null;
  p90_d: number | null;
  n: number | null;
  n_cerrados: number | null;
}
export interface Tracking {
  posiciones: Posicion[];
  activos: Episodio[];
  alertas: Alerta[];
  recomendaciones: Recomendacion[];
  alternativas: Record<
    string,
    { geometria: Linea; simplificacion: Simplificacion & { tolerancia_m: number } }
  >;
  t: string;
  ventana_efectiva: Ventana;
}
export interface Flota extends Analitica {
  transporte?: TransporteParams;
  politica?: "ahorro_estable" | "esperar";
  n_camiones?: number;
  velocidad_kmh?: number;
  ruido_m?: number;
  intervalo_s?: number;
  seed?: number;
}
export interface SolicitudCorte extends Flota {
  inicio?: string | null;
  escalon_s?: number;
  duracion_s?: number | null;
  t?: string | null;
  minimo_n?: number;
  stock_disponible_t?: number | null;
  r_respaldo_d?: number;
  p_persistencia?: number;
}
export interface SolicitudPosiciones extends Flota {
  inicio?: string | null;
  escalon_s?: number;
  duracion_s?: number | null;
  limit?: number;
  offset?: number;
}
export type Posiciones = Pagina<Muestra> & {
  inicio: string;
  significado_inicio: string;
  comparacion?: { politica: string; costo_total_usd: number; viajes_entregados: number; viajes_pendientes: number; espera_total_h: number }[];
  viajes?: Record<string, unknown>[];
  decisiones?: Record<string, unknown>[];
};
export interface Metodologia {
  secciones: { id: string; titulo: string; texto: string }[];
  banner_tracking: string;
  rotulo_flota: string;
  regla_desvio: string;
  sesgo_residual: string;
  captions: Record<string, string>;
}

export interface FilaDiario {
  escenario: number;
  dia: number;
  dia_historico: string;
  bloqueado_historico: boolean;
  bloqueo_aplicado: boolean;
  uso_alternativa: boolean;
  pedido_liberado_t: number;
  arribo_t: number;
  pendiente_t: number;
  inventario_t: number;
  faltante_t: number;
  costo_quiebre_usd: number;
  costo_mantener_usd: number;
  costo_alternativa_usd: number;
  costo_usd: number;
}
export interface DiarioReplay {
  escenario: number;
  inventario_inicial_t: number;
  notas: string[];
  total: number;
  limit: number;
  offset: number;
  hay_mas: boolean;
  diario: FilaDiario[];
}
export type SobreDiarioReplay = Sobre<DiarioReplay>;
