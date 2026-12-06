import { useState } from "react";
import type { SolicitudCorte } from "../api/tracking";
/** Copia de Flota/Corte en esquemas.py; límites de transporte, no científicos. */
export const DEFAULTS = {
  n_camiones: 3, velocidad_kmh: 60, ruido_m: 10, intervalo_s: 30, seed: 0,
  minimo_n: 10, r_respaldo_d: 1, p_persistencia: 1,
};
export const campos = [
  ["n_camiones", "N camiones", 1, 50, true],
  ["velocidad_kmh", "Velocidad (km/h)", 1, 150, false],
  ["ruido_m", "Ruido GPS por eje (m)", 0, 1000, false],
  ["intervalo_s", "Intervalo GPS (s)", 1, 3600, true],
  ["seed", "Semilla", 0, 4294967295, true],
  ["minimo_n", "Mínimo n residual", 1, 100000, true],
  ["stock_disponible_t", "Stock disponible (t), opcional", 0, Infinity, false],
  ["r_respaldo_d", "R de respaldo (d)", 0, Infinity, false],
  ["p_persistencia", "Probabilidad de persistencia · SUPUESTO", 0, 1, false],
] as const;
export function fechaBolivia(iso: string) {
  return new Date(+new Date(iso) - 4 * 3600000).toISOString().slice(0, 19);
}
export function validar(borrador: Record<string, string>) {
  const errores: Record<string, string> = {};
  for (const [k, label, min, max, entero] of campos) {
    if (k === "stock_disponible_t" && borrador[k] === "") continue;
    const n = Number(borrador[k]);
    if (!borrador[k] || !Number.isFinite(n) || n < min || n > max || (entero && !Number.isInteger(n)))
      errores[k] = `${label}: ingresa ${entero ? "un entero" : "un número"} entre ${min} y ${max === Infinity ? "sin máximo" : max}.`;
  }
  if (!borrador.t || !Number.isFinite(+new Date(`${borrador.t}-04:00`)))
    errores.t = "Ingresa una fecha y hora válidas de Bolivia.";
  return errores;
}
export type Borrador = Record<string, string>;
export const borradorInicial = (): Borrador => ({
  ...Object.fromEntries(Object.entries(DEFAULTS).map(([k, v]) => [k, String(v)])),
  stock_disponible_t: "", t: "",
});
/** El borrador vive en el padre: sobrevive a recargas, errores de la API y al abrir/cerrar el panel. */
export function Parametros({ hasta, onAplicar, borrador: b, onBorrador: setB }: {
  hasta?: string; onAplicar: (v: SolicitudCorte) => void; borrador: Borrador; onBorrador: (b: Borrador) => void;
}) {
  const [errores, setErrores] = useState<Record<string, string>>({});
  const efectivo = { ...b, t: b.t || (hasta ? fechaBolivia(hasta) : "") };
  return <section aria-label="Parámetros del viaje simulado">
    <h3>Parámetros del viaje simulado</h3>
    <p>Hora Bolivia America/La_Paz; ahora = fin de cobertura, no reloj en vivo.</p>
    <form noValidate onSubmit={(e) => e.preventDefault()} className="tracking-parametros">
      {campos.map(([k, label, min, max, entero]) => <div key={k}>
        <label htmlFor={`viaje-${k}`}>{label}</label>
        <input id={`viaje-${k}`} type="number" min={min} max={max === Infinity ? undefined : max}
          step={entero ? 1 : "any"} value={b[k]} aria-invalid={!!errores[k]} aria-describedby={`error-${k}`}
          onChange={(e) => setB({ ...b, [k]: e.target.value })} />
        <span id={`error-${k}`} role="alert">{errores[k]}</span>
      </div>)}
      <div><label htmlFor="viaje-t">Fecha y hora de referencia (Bolivia)</label>
        <input id="viaje-t" type="datetime-local" step="1" value={efectivo.t}
          aria-invalid={!!errores.t} aria-describedby="error-t" onChange={(e) => setB({ ...b, t: e.target.value })} />
        <span id="error-t" role="alert">{errores.t}</span>
      </div>
      <button type="button" onClick={() => {
        const erroresNuevos = validar(efectivo);
        setErrores(erroresNuevos);
        if (Object.keys(erroresNuevos).length) return;
        const valores = Object.fromEntries(campos.map(([k]) => [k, b[k] === "" ? null : Number(b[k])]));
        onAplicar({ ...valores, t: `${efectivo.t}-04:00` } as SolicitudCorte);
      }}>Aplicar parámetros</button>
    </form>
  </section>;
}
