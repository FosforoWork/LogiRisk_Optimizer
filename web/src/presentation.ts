import type { Coordenada, Geometria, Parametro, Params } from "./api/types";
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
