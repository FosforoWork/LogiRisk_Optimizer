import { afterEach, expect, it, vi } from "vitest";
import { renderToString } from "react-dom/server";
import esquema from "../../../src/logirisk/api/esquemas.py?raw";
import { DEFAULTS, campos, validar, fechaBolivia, Parametros, borradorInicial } from "./Parametros";
import TrackingPantalla from "./Tracking";
import { cargarDatos } from "./datos";
import { Panel } from "./Panel";
import type { Tracking } from "../api/tracking";
const b = () => ({ ...Object.fromEntries(Object.entries(DEFAULTS).map(([k, v]) => [k, String(v)])),
  stock_disponible_t: "", t: "2026-12-05T12:00:00" });
afterEach(() => vi.restoreAllMocks());
it("defaults coinciden con Flota y Corte autoritativos", () => {
  for (const [k, v] of Object.entries(DEFAULTS)) {
    const linea = esquema.split("\n").find((x) => x.trimStart().startsWith(`${k}:`));
    expect(linea).toMatch(new RegExp(`default=${v}(?:\\.|,|\\))`));
  }
  expect(fechaBolivia("2026-12-05T16:00:00Z")).toBe("2026-12-05T12:00:00");
});
it.each(campos)("valida ambos extremos de %s sin enviar inválidos", (k, _label, min, max, entero) => {
  expect(validar({ ...b(), [k]: String(min) })[k]).toBeUndefined();
  if (Number.isFinite(max)) {
    expect(validar({ ...b(), [k]: String(max) })[k]).toBeUndefined();
    expect(validar({ ...b(), [k]: String(max + 1) })[k]).toBeTruthy();
  }
  expect(validar({ ...b(), [k]: String(min - 1) })[k]).toBeTruthy();
  expect(validar({ ...b(), [k]: "NaN" })[k]).toBeTruthy();
  if (entero) expect(validar({ ...b(), [k]: String(min + 0.5) })[k]).toBeTruthy();
});
it("formulario solo aplica por botón, tiene etiquetas y errores asociados", () => {
  const aplicar = vi.fn();
  const html = renderToString(<Parametros hasta="2026-12-05T16:00:00Z" onAplicar={aplicar}
    borrador={borradorInicial()} onBorrador={() => {}} />);
  expect(aplicar).not.toHaveBeenCalled();
  expect(html).toContain('type="button"');
  expect(html).toContain('aria-describedby="error-seed"');
  expect(html).toContain("Aplicar parámetros");
});
it("el borrador es del padre: n=7 se conserva y se renderiza tras otra aplicación", () => {
  const borrador = { ...borradorInicial(), n_camiones: "7", velocidad_kmh: "80" };
  const html = renderToString(<Parametros hasta="2026-12-05T16:00:00Z" onAplicar={vi.fn()} borrador={borrador} onBorrador={() => {}} />);
  expect(html).toMatch(/id="viaje-n_camiones"[^>]*value="7"/);
  expect(html).toMatch(/id="viaje-velocidad_kmh"[^>]*value="80"/);
});
it("procedencia: sin params aplicados dice por defecto, con params dice de Escenarios", () => {
  const limpio = (h: string) => h.replaceAll("<!-- -->", "");
  const sin = limpio(renderToString(<TrackingPantalla seleccion={{}} params={{}} />));
  expect(sin).toContain("empresa: por defecto");
  const con = limpio(renderToString(<TrackingPantalla seleccion={{ buffer_m: 500 }} params={{ demanda_diaria_t: 3 }} />));
  expect(con).toContain("empresa: de Escenarios");
  expect(con).toContain("Selección: de Corredor");
});
it("fetch lleva selección y empresa en POST y solo selección admitida en GET", async () => {
  const sha = "a".repeat(64), t = "2026-12-05T12:00:00-04:00";
  const llamadas: { url: string; cuerpo: Record<string, unknown> }[] = [];
  vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
    llamadas.push({ url: String(url), cuerpo: JSON.parse(String(init?.body ?? "{}")) });
    const ruta = String(url);
    let datos: unknown = {};
    if (ruta.endsWith("/simulacion/parametros")) datos = { parametros: [] };
    if (ruta.endsWith("/estado")) datos = { legible: true };
    if (ruta.endsWith("/tracking/corte")) datos = { t };
    if (ruta.includes("/corredor?")) datos = { perfil: [] };
    if (ruta.endsWith("/tracking/posiciones")) datos = { filas: [], inicio: t, hay_mas: false };
    // Como la API real: /metodologia no depende del snapshot (sha256 y catálogo nulos).
    const sinSnapshot = ruta.endsWith("/metodologia");
    return new Response(JSON.stringify({ sha256: sinSnapshot ? null : sha, sha256_catalogo: sinSnapshot ? null : "catalogo",
      cobertura: { hasta: t }, esquema: {}, advertencias: [], datos }));
  });
  const seleccion = { ruta_id: "otra", desde: t, hasta: t, incluir_d: true, buffer_m: 2000, umbral: 0.8 };
  const params = { demanda_diaria_t: 44 };
  await cargarDatos(new AbortController().signal, seleccion, params, { n_camiones: 7, intervalo_s: 15 });
  for (const ruta of ["/tracking/corte", "/tracking/posiciones"]) {
    expect(llamadas.find((x) => x.url.endsWith(ruta))?.cuerpo).toMatchObject({
      ...seleccion, params, n_camiones: 7, intervalo_s: 15, sha256: sha,
      velocidad_kmh: 60, ruido_m: 10, seed: 0,
    });
  }
  expect(llamadas.find((x) => x.url.includes("/corredor?"))?.url).not.toContain("params");
});
it("panel incluye toda la flota, CSV y etiquetas humanas", () => {
  const corte = { t: "2026-12-05", ventana_efectiva: {}, activos: [], recomendaciones: [],
    posiciones: [], alertas: ["SIM-001", "SIM-002"].map((id_camion) => ({
      id_camion, id_episodio: 1, residual_estado: "n_insuficiente", filas_origen: [],
    })) } as unknown as Tracking;
  const html = renderToString(<Panel corte={corte} muestras={[]} perfil={[]} t={corte.t} seleccionado="SIM-001" />);
  expect(html).toContain("SIM-002");
  expect(html).toContain("Descargar CSV: Alertas por camión");
  expect(html).toContain("Descargar CSV: Decisiones y punto de decisión");
  expect(html).toContain("Descargar CSV: Últimas posiciones de la flota");
  expect(html).not.toMatch(/residual_estado|n_insuficiente|<details/);
});
it("textos fijos obsoletos ya no están en la fuente", async () => {
  const fuente = (await import("./Tracking.tsx?raw")).default;
  expect(fuente).not.toContain("Buffer de selección: 1000 m");
  expect(fuente).not.toContain("cadencia 120 s, semilla 0");
});
