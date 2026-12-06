/** Tipos propios de Tracking; autoridad: API y dominio Python. */
import type {
  Coordenada,
  Linea,
  Simplificacion,
  Origen,
  Ventana,
  Analitica,
  Pagina,
  Episodio,
} from "./types";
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

export type { Sobre, Geometria, Perfil, Coordenada } from "./types";
