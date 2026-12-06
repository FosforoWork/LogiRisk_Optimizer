import { expect, it } from "vitest";
import { renderToString } from "react-dom/server";
import { TransporteFormulario } from "./TransporteFormulario";
import { Panel } from "./Panel";
import type { Tracking, Muestra } from "../api/tracking";
it("costos requeridos sin valores inventados, formulario etiquetado y editable", () => {
  const html = renderToString(<TransporteFormulario aplicar={() => {}} cargando={false} />);
  expect(html).toContain('name="km"');
  expect(html).toContain('name="espera"');
  expect(html).not.toMatch(/name="(?:km|espera)"[^>]*value=/);
  expect(html).toContain("USD/km");
  expect(html).toContain("USD/h");
  expect(html).toContain("Desviar con ahorro estable");
  expect(html).not.toContain("disabled");
});
it("panel transporte muestra costos y estado sin stock ni ETA a velocidad cero", () => {
  const m = {id_camion: "SIM-001", t: "2026-12-05T12:00:00-04:00", estado: "esperando", ruta_utilizada: "principal", costo_acumulado_usd: 35, espera_h: 2, distancia_m: 2000, distancia_recorrida_m: 2000, velocidad_kmh: 0, simulado: true, rotulo: "SIMULADO", lon: -63,lat: -17 } satisfies Muestra;
  const corte = { posiciones: [], alertas: [], recomendaciones: [] } as unknown as Tracking;
  const html = renderToString(<Panel corte={corte} muestras={[m]} perfil={[]} t={m.t} seleccionado={m.id_camion} transporte />);
  expect(html).toContain("esperando");
  expect(html).toContain("costo acumulado");
  expect(html).not.toContain("quiebre_evitado");
  expect(html).not.toContain("ETA al destino");
});
