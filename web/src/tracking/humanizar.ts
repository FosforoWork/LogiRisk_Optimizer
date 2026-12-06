import { etiqueta } from "../presentation";
const especiales: Record<string, string> = {
  fecha_fin: "fecha de fin", edad_dato_h: "edad del dato (h)",
  tramo_primer_cruce: "tramo del primer cruce", asignar_episodios: "asignación de episodios",
  params: "parámetros de empresa",
};
const parametros = [
  "usar_alternativa", "p_alternativa_disponible", "p_bloqueo_alternativa",
  "costo_extra_alternativa_usd_por_dia", "demanda_diaria_t", "costo_quiebre_usd_por_t",
];
/** Solo transforma tokens conocidos de presentación; conserva cifras e identificadores de entidades. */
export function humanizar(texto: string): string {
  return texto.replace(/\b[a-z][a-z_0-9]*\b/g, (token) =>
    especiales[token] ?? (parametros.includes(token) ? etiqueta(token) : token));
}
