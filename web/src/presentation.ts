import type { Columna, Coordenada, Geometria, Parametro, Params } from "./api/types";
export type Unidad = "numero" | "km" | "m" | "USD" | "t" | "dia" | "fraccion";
export function numero(n: number | null | undefined, unidad: Unidad = "numero") {
  if (n == null || !Number.isFinite(n)) return "Sin dato";
  if (Object.is(n, -0)) n = 0;
  const decimales = { numero: 2, km: 3, m: 1, USD: 2, t: 3, dia: 3, fraccion: 6 }[unidad];
  if (n !== 0 && Math.abs(n) < 0.5 * 10 ** -decimales) {
    return n.toExponential(2).replace(".", ",");
  }
  return new Intl.NumberFormat("es-BO", { maximumFractionDigits: decimales }).format(n);
}
export const porcentaje = (n: number | null | undefined) =>
  n == null ? "Sin dato" : `${numero(n * 100)} %`;
export const fecha = (s: string | null) =>
  s
    ? new Intl.DateTimeFormat("es-BO", {
        timeZone: "America/La_Paz",
        dateStyle: "short",
        timeStyle: "short",
        hourCycle: "h23",
      }).format(new Date(s))
    : "Sin dato";
export function color(indice: number | null, insuficiente: boolean) {
  if (insuficiente || indice == null) return "#9AA7A0";
  const t = Math.max(0, Math.min(1, indice));
  const a = t < 0.5 ? [43, 181, 160] : [242, 183, 5],
    b = t < 0.5 ? [242, 183, 5] : [214, 73, 51];
  return `rgb(${a.map((v, i) => Math.round(v + ((b[i] ?? v) - v) * (t < 0.5 ? t * 2 : (t - 0.5) * 2))).join(",")})`;
}
/** Proyección local equirectangular para presentación esquemática. */
export function projection(g: Geometria) {
  const points = g.geojson.features.flatMap((f) => f.geometry.coordinates);
  if (!points.length) return [];
  const lat = ((points.reduce((s, p) => s + p[1], 0) / points.length) * Math.PI) / 180;
  const local = ([x, y]: Coordenada): Coordenada => [x * Math.cos(lat), -y];
  const xy = points.map(local),
    xs = xy.map((p) => p[0]),
    ys = xy.map((p) => p[1]);
  const minX = Math.min(...xs),
    minY = Math.min(...ys),
    scale = Math.min(700 / (Math.max(...xs) - minX || 1), 260 / (Math.max(...ys) - minY || 1));
  return g.geojson.features.map((f) => ({
    id: f.id,
    nombre: f.properties.nombre,
    points: f.geometry.coordinates.map((p) => {
      const [x, y] = local(p);
      return [40 + (x - minX) * scale, 40 + (y - minY) * scale] as Coordenada;
    }),
  }));
}
export const ordenarId = (a: string, b: string) => {
  const x = a.split(":").map(Number),
    y = b.split(":").map(Number);
  for (let i = 0; i < Math.max(x.length, y.length); i++) {
    const d = (x[i] ?? 0) - (y[i] ?? 0);
    if (d) return d;
  }
  return 0;
};
export function validar(params: Partial<Params>, campos: Parametro[]) {
  return campos
    .filter((p) => {
      const v = params[p.nombre];
      return p.json === "boolean"
        ? typeof v !== "boolean"
        : typeof v !== "number" ||
            !Number.isFinite(v) ||
            (p.json === "integer" && !Number.isInteger(v)) ||
            v < (p.minimo ?? -Infinity) ||
            v > (p.maximo_transporte ?? p.maximo ?? Infinity);
    })
    .map((p) => `Revisa ${p.nombre.replaceAll("_", " ")}.`);
}
export function histograma(values: number[]) {
  if (!values.length) return [];
  const min = Math.min(...values),
    max = Math.max(...values),
    step = (max - min) / 10 || 1;
  return Array.from({ length: max === min ? 1 : 10 }, (_, i) => ({
    desde: min + i * step,
    hasta: min + (i + 1) * step,
    n: values.filter((v) => Math.min(9, Math.floor((v - min) / step)) === i).length,
  }));
}

export const nombresEscenario: Record<string, string> = {
  "1": "1: Base sin interrupciones",
  "2": "2: Histórico sin mitigación",
  "3": "3: Histórico con mitigación",
};
const etiquetas: Record<string, string> = {
  demanda_diaria_t: "Demanda diaria (t/día)",
  stock_inicial_t: "Stock inicial (t)",
  stock_seguridad_t: "Stock de seguridad (t)",
  lead_time_dias: "Plazo de reposición (días)",
  horizonte_dias: "Horizonte (días)",
  costo_quiebre_usd_por_t: "Costo de quiebre (USD/t)",
  costo_mantener_usd_por_t_dia: "Costo de mantener (USD por t y día)",
  costo_extra_alternativa_usd_por_dia: "Costo extra de la alternativa (USD/día)",
  p_alternativa_disponible: "Probabilidad de que haya alternativa",
  p_bloqueo_alternativa: "Probabilidad de bloqueo de la alternativa",
  stock_seguridad_mitigado_t: "Stock de seguridad con mitigación (t)",
  usar_alternativa: "Usar alternativa",
  ahorro_mitigacion_usd: "Ahorro por mitigación",
  costo_interrupcion_usd: "Costo por interrupción",
  riesgo_residual_usd: "Riesgo residual",
};
export const etiqueta = (nombre: string) => etiquetas[nombre] ?? nombre.replaceAll("_", " ");
export const cifraEje = (n: number) => new Intl.NumberFormat("es-BO", { maximumSignificantDigits: 3 }).format(n);
/** Marcas equidistantes con separación mínima en coordenadas del SVG. */
export function marcas(min: number, max: number, ancho = 680, separacion = 120) {
  if (!Number.isFinite(min) || !Number.isFinite(max) || max < min) return [];
  if (max === min) return [min];
  const intervalos = Math.max(1, Math.min(5, Math.floor(ancho / separacion)));
  return Array.from({ length: intervalos + 1 }, (_, i) => min + (max - min) * i / intervalos);
}

/** Etiquetas de columnas 2D; las claves originales se conservan en los CSV. */
export const columnas: Record<string, string> = {
  id_ruta: "Identificador de ruta", id_tramo: "Tramo", indice: "Índice (adimensional)",
  dias_bloqueados: "Días bloqueados", duracion_media_dias: "Duración media",
  fraccion_dias_bloqueados: "Fracción de días bloqueados", frecuencia_anual: "Frecuencia anual",
  n_abiertos: "Episodios abiertos", n_episodios: "Episodios", n_insuficiente: "N insuficiente",
  p90_dias: "P90 de duración", n_tramo: "Episodios del tramo", km_inicio: "Inicio", km_fin: "Fin",
  critico: "Crítico", mes: "Mes", n: "Episodios", dias_observados: "Días observados",
  n_anios_observados: "Años observados", fraccion_dias_expuestos: "Fracción de días expuestos",
  id_episodio: "Identificador de episodio", distancia_m: "Distancia", n_candidatos: "Candidatos", ambiguo: "Ambiguo",
  id_quiebre: "Identificador de quiebre", escenario: "Escenario", id_replica: "Identificador de réplica",
  dia: "Día", id_evento: "Identificador de evento", tramo: "Tramo", duracion_h: "Duración",
  unidades_faltantes: "Unidades faltantes", costo: "Costo", atribucion_multiple: "Atribución múltiple",
  dia_historico: "Fecha histórica", latitud: "Latitud", longitud: "Longitud", inicio: "Inicio", fin: "Fin",
  abierto: "Abierto", n_filas: "Filas de origen", duracion_d: "Duración", clase: "Clase",
  fecha_reporte: "Fecha de reporte", fecha_consulta: "Fecha de consulta", fecha_fin: "Fecha de fin",
  estado: "Estado", sección: "Sección", evento: "Evento",
  alternativa_de_circulación_o_desvios: "Alternativa de circulación o desvíos",
  costo_usd: "Costo", dias_quiebre: "Días de quiebre", deficit_pico_t: "Déficit pico",
  costo_esperado_usd: "Costo esperado", costo_p95_usd: "P95 del costo", probabilidad_quiebre: "Probabilidad de quiebre",
  dias_quiebre_p50: "P50 de días de quiebre", dias_quiebre_p95: "P95 de días de quiebre",
  stock_seguridad_recomendado_t: "Seguridad TOTAL recomendada", q_stock: "Cuantil del stock",
  replicas: "Réplicas", tipo: "Tipo", supuestos: "Supuestos",
  bloqueado_historico: "Exposición histórica", bloqueo_aplicado: "Bloqueo aplicado",
  uso_alternativa: "Uso de alternativa", pedido_liberado_t: "Pedido liberado", arribo_t: "Arribo",
  pendiente_t: "Pendiente", inventario_t: "Inventario", faltante_t: "Faltante",
  costo_quiebre_usd: "Costo de quiebre", costo_mantener_usd: "Costo de mantener",
  costo_alternativa_usd: "Costo de alternativa",
};
const fracciones = new Set(["fraccion_dias_bloqueados", "fraccion_dias_expuestos", "probabilidad_quiebre"]);
export function esquemaColumna(esquema: Record<string, Columna>, ruta: string, clave: string) {
  return esquema[`${ruta}.${clave}`] ?? esquema[clave];
}
const unidadesColumnas: Record<string, string> = {
  duracion_media_dias: "días", p90_dias: "días", frecuencia_anual: "episodios/año",
  km_inicio: "km", km_fin: "km", duracion_d: "días", duracion_h: "h", distancia_m: "m",
  costo: "USD", unidades_faltantes: "t", dias_quiebre: "días",
  dias_quiebre_p50: "días", dias_quiebre_p95: "días", latitud: "grado", longitud: "grado",
};
export function etiquetaColumna(clave: string, esquema?: Columna) {
  const texto = columnas[clave] ?? clave.replaceAll("_", " ")
    .replace(/\bdias\b/g, "días").replace(/\bindice\b/g, "índice").replace(/^./, (c) => c.toUpperCase());
  const unidad = fracciones.has(clave) ? "%" : esquema?.unidad ?? unidadesColumnas[clave]
    ?? (clave.endsWith("_usd") ? "USD" : clave.endsWith("_t") ? "t" : undefined);
  if (!unidad || ["identificador", "conteo", "adimensional", "índice de día", "mes del año"].includes(unidad)) return texto;
  if (/\([^)]*\)/.test(texto)) return texto;
  return `${texto} (${unidad === "día" ? "días" : unidad})`;
}
export function valorColumna(clave: string, valor: unknown, esquema?: Columna): string {
  if (valor == null) return "Sin dato";
  if (typeof valor === "boolean") return valor ? "Sí" : "No";
  if (typeof valor !== "number") return String(valor).replaceAll("_", " ");
  if (!Number.isFinite(valor)) return "Sin dato";
  if (fracciones.has(clave)) {
    const n = Math.abs(valor * 100) < 0.005 ? 0 : valor * 100;
    return `${new Intl.NumberFormat("es-BO", { minimumFractionDigits: 1, maximumFractionDigits: 2 }).format(n)} %`;
  }
  if (esquema?.json === "integer") return new Intl.NumberFormat("es-BO", { maximumFractionDigits: 0 }).format(valor || 0);
  return numero(valor);
}
