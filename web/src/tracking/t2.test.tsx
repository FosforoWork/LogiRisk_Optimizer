import { expect, it } from "vitest";
import { renderToString } from "react-dom/server";
import { Tabla } from "./Tabla";
import { hora } from "./formato";
import { aCsv, columnasDe } from "../export/csv";
// @ts-expect-error El proyecto no incluye tipos Node; Vitest ejecuta este builtin sin dependencias nuevas.
import { readFileSync } from "node:fs";
const css = readFileSync(new URL("./tracking.css", import.meta.url), "utf8");
import fuente from "./Tracking.tsx?raw";

it("contraste real de las celdas seleccionadas supera 4,5:1 y tiene marcador textual", () => {
  const regla = css.match(/\.tracking \.tracking-elegido > th,[\s\S]*?\{([^}]+)\}/)?.[1] ?? "";
  const luminancia = (hex: string) => {
    const canales = hex.match(/[a-f\d]{2}/gi)!.map((c) => parseInt(c, 16) / 255)
      .map((c) => c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
    return canales.reduce((s, c, i) => s + c * [0.2126, 0.7152, 0.0722][i]!, 0);
  };
  const fondo = regla.match(/background: (#\w+)/)![1]!;
  const tinta = regla.match(/color: (#\w+)/)![1]!;
  expect((luminancia(fondo) + 0.05) / (luminancia(tinta) + 0.05)).toBeGreaterThanOrEqual(4.5);
  expect(css).toContain("border-left: 4px solid #f2b705");
});
it("posiciones compactas conservan rótulo original en CSV y hora sin saltos", () => {
  const filas = [{ id_camion: "SIM-001", t: "2026-12-05T21:45:38Z", lat: -17.123456,
    lon: -63.123456, simulado: true, rotulo: "SIMULADO original" }];
  const html = renderToString(<Tabla titulo="Posiciones" filas={filas} ruta="posiciones"
    seleccionado="SIM-001" nota="SIMULADO" />);
  const cabecera = html.match(/<thead>(.*?)<\/thead>/)![1]!;
  expect(cabecera).not.toMatch(/rotulo|simulado|Rótulo|Simulado/i);
  expect(html).toContain("Todas las filas son SIMULADO");
  expect(html.replace(/<!--.*?-->/g, "")).toContain("SIM-001 · seleccionado");
  expect(html).toContain("-17.1235");
  expect(html).toContain("Hora (Bolivia)");
  expect(hora(filas[0]!.t)).not.toMatch(/[\r\n]/);
  expect(hora(filas[0]!.t)).toContain("5/12/26");
  expect(css).toMatch(/tracking-posiciones th[^}]+white-space: nowrap/);
  expect(css).toMatch(/tracking-tabla[^}]+overflow: auto/);
  const csv = aCsv(columnasDe(filas), filas);
  expect(csv).toContain("rotulo");
  expect(csv).toContain("SIMULADO original");
});
it("formulario precede al panel y las notas están en un único details cerrado", () => {
  expect(fuente.indexOf("{formulario}")).toBeLessThan(fuente.indexOf("<Panel"));
  expect(fuente).toContain("<details><summary>Notas y límites del corte</summary>");
  expect(fuente).toContain("<details><summary>Parámetros de empresa en uso</summary>");
  expect(fuente).toContain('className="tracking-efectivos"');
  expect(fuente).not.toContain("<details open");
  // El contenido permanece montado: cerrar details no condiciona ni reinicia el estado del formulario.
  expect(fuente).toContain("{formulario}\n          </details>");
});
