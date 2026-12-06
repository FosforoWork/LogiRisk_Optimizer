import { etiqueta as nombreParametro } from "../presentation";
import { hora } from "./formato";
import { humanizar } from "./humanizar";
import type { Sobre } from "../api/types";
import { DescargarCsv } from "../components/DescargarCsv";
const nombres: Record<string, string> = {
  params: "Parámetros de empresa", fecha_fin: "Fecha de fin", asignar_episodios: "Asignación de episodios",
  n_camiones: "Camiones", ruido_m: "Ruido GPS (m)", intervalo_s: "Intervalo GPS (s)", seed: "Semilla",
  buffer_m: "Buffer (m)", umbral: "Umbral de exposición", incluir_d: "Incluir clase d",
  minimo_n: "Muestra mínima residual (n)", r_respaldo_d: "Residual de respaldo (días)",
  stock_disponible_t: "Stock disponible (t)", desde: "Desde", ruta_id: "Corredor", sha256: "Hash del snapshot",
  estado: "Estado", id_camion: "Camión", id_episodio: "Episodio", t: "Hora (Bolivia)", lon: "Longitud (°)", lat: "Latitud (°)",
  distancia_m: "Avance (m)", velocidad_kmh: "Velocidad (km/h)", edad_gps_s: "Edad GPS (s)",
  km_al_cruce: "Distancia al cruce (km)", km_ruta_cruce: "Primer cruce (km)", eta_min: "ETA (min)",
  edad_dato_h: "Edad del dato (h)", fecha_consulta_max: "Última consulta", indice: "Índice",
  n_insuficiente: "Muestra insuficiente", tramo_primer_cruce: "Tramo del primer cruce",
  residual_esperado_d: "Residual medio (días)", residual_mediana_d: "Residual mediano (días)",
  residual_p90_d: "Residual P90 (días)", residual_n: "Muestra residual (n)",
  residual_n_cerrados: "Episodios cerrados (n)", km_decision: "Punto de decisión (km)",
  R_d: "Residual (días)", p_ex: "Probabilidad de exposición", p_blq: "Probabilidad de bloqueo",
  p_persistencia: "Probabilidad de persistencia", terminos_p90: "Términos P90",
  fuente_R: "Fuente del residual", tipo: "Clasificación", filas_origen: "Filas de origen",
};
export function etiqueta(k: string) {
  return nombres[k] ?? nombreParametro(k);
}
export function texto(v: unknown): string {
  if (v == null) return "sin dato";
  if (typeof v === "boolean") return v ? "sí" : "no";
  if (Array.isArray(v)) return v.map(texto).join("; ");
  if (typeof v === "object") return Object.entries(v).map(([k, x]) => `${etiqueta(k)}: ${texto(x)}`).join("; ");
  return typeof v === "number" ? new Intl.NumberFormat("es-BO").format(v) : humanizar(String(v)).replaceAll("_", " ");
}
export function Tabla({ titulo, filas, esquema = {}, ruta, sha, seleccionado, nota }: {
  titulo: string; filas: object[]; esquema?: Sobre<unknown>["esquema"]; ruta: string;
  sha?: string; seleccionado?: string; nota: string;
}) {
  const posiciones = ruta === "posiciones";
  const columnas = [...new Set(filas.flatMap(Object.keys))]
    .filter((k) => !posiciones || !["rotulo", "simulado"].includes(k));
  return <section>
    <div className="tracking-tabla" tabIndex={0} role="region" aria-label={titulo}>
      <table className={posiciones ? "tracking-posiciones" : undefined}><caption>{titulo}
        {posiciones && <span> · Todas las filas son SIMULADO: flota simulada, no son camiones reales;
          posiciones sintéticas sobre polilínea; ruta NO verificada en mapa</span>}</caption><thead><tr>{columnas.map((k) => {
        const path = ruta.replaceAll(".", "[].");
        const meta = esquema[`${path}[].${k}`] ?? esquema[`${ruta}[].${k}`] ?? esquema[`${path}.${k}`]
          ?? esquema[`recomendaciones[].punto_decision.${k}`];
        return <th key={k} scope="col">{etiqueta(k)}
          {!posiciones && <small> · {meta ? texto(meta.tipo) : nota}{meta?.unidad ? ` (${meta.unidad})` : ""}</small>}</th>;
      })}</tr></thead><tbody>{filas.map((fila, i) => {
        const f = fila as Record<string, unknown>;
        return <tr key={i} className={seleccionado && f.id_camion === seleccionado ? "tracking-elegido" : ""}>
          {columnas.map((k, j) => {
            const v = f[k];
            const contenido = posiciones && k === "t" ? hora(String(v))
              : posiciones && ["lat", "lon"].includes(k) && typeof v === "number" ? v.toFixed(4) : texto(v);
            const celda = <>{contenido}{k === "id_camion" && f.id_camion === seleccionado && " · seleccionado"}</>;
            return j === 0 ? <th key={k} scope="row">{celda}</th> : <td key={k}>{celda}</td>;
          })}
        </tr>;
      })}</tbody></table>
      {!filas.length && <p>Sin filas.</p>}
    </div>
    <DescargarCsv tabla={ruta} filas={filas} sha256={sha} descripcion={titulo} nota={nota} />
  </section>;
}
