import { afterEach, expect, it, vi } from "vitest";
import { api, ErrorLogiRisk } from "../api/client";
import { cargarDatos, muestrasEnInstante, mensajeError } from "./datos";
import type { Muestra } from "../api/tracking";
const muestra: Muestra = {
  id_camion: "SIM-001",
  t: "2026-12-05T12:00:00-04:00",
  distancia_m: 0,
  velocidad_kmh: 60,
  simulado: true,
  rotulo: "SIMULADO",
  lon: -63,
  lat: -18,
};
afterEach(() => vi.restoreAllMocks());
it("interpola viaje fijo, no despacha antes y conserva llegada", () => {
  const muestras = [muestra, { ...muestra, t: "2026-12-05T12:01:00-04:00", distancia_m: 1000 }];
  expect(
    muestrasEnInstante(muestras, +new Date("2026-12-05T12:00:30-04:00"))[0]?.distancia_m,
  ).toBe(500);
  expect(muestrasEnInstante(muestras, +new Date("2026-12-05T11:59:00-04:00"))).toEqual([]);
  expect(
    muestrasEnInstante(muestras, +new Date("2026-12-05T13:00:00-04:00"))[0]?.distancia_m,
  ).toBe(1000);
});
it.each([409, 413, 422, 503])("HTTP %s propone acción concreta", (status) => {
  const texto = mensajeError(new ErrorLogiRisk("PRUEBA", "mensaje", status));
  expect(texto).toMatch(/Comprueba|Pulsa|Reduce/);
});
it("sin snapshot no inventa muestras ni llama cálculo", async () => {
  vi.spyOn(api, "estado").mockResolvedValue({
    sha256: null,
    cobertura: { desde: null, hasta: null },
    advertencias: [],
    esquema: {},
    datos: {
      disponible: false,
      legible: false,
      solo_lectura: true,
      bytes: null,
      modificacion: null,
      referencia_desvio: null,
      fuente: "",
      estado: "",
    },
  });
  const tracking = vi.spyOn(api, "tracking");
  await expect(cargarDatos(new AbortController().signal)).rejects.toThrow(
    "Sin snapshot legible",
  );
  expect(tracking).not.toHaveBeenCalled();
});
it("peticiones tracking usan cabecera local y AbortSignal sin sockets", async () => {
  const c = new AbortController();
  const mock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
    new Response(
      JSON.stringify({
        sha256: null,
        cobertura: {},
        esquema: {},
        advertencias: [],
        datos: {},
      }),
    ),
  );
  await api.posiciones({ sha256: "a".repeat(64), ruido_m: 0 }, c.signal);
  expect(mock).toHaveBeenCalledWith(
    "/api/v1/tracking/posiciones",
    expect.objectContaining({
      signal: c.signal,
      method: "POST",
      headers: { "Content-Type": "application/json", "X-LogiRisk-Client": "local" },
    }),
  );
});

it("interpola geometría alternativa y preserva detención hasta la reapertura", () => {
  const a = { ...muestra, estado: "esperando", costo_acumulado_usd: 10, espera_h: 0 };
  const b = { ...a, t: "2026-12-05T13:00:00-04:00", estado: "circulando", costo_acumulado_usd: 30, espera_h: 1 };
  const c = { ...b, t: "2026-12-05T14:00:00-04:00", estado: "en alternativa", lon: -64, lat: -17, distancia_m: 2000 };
  const espera = muestrasEnInstante([a, b, c], +new Date("2026-12-05T12:30:00-04:00"))[0]!;
  expect(espera.estado).toBe("esperando");
  expect(espera.lon).toBe(a.lon);
  expect(espera.costo_acumulado_usd).toBe(20);
  expect(espera.espera_h).toBe(0.5);
  expect(muestrasEnInstante([a,b,c], +new Date(b.t))[0]!.estado).toBe("circulando");
  const enRuta = muestrasEnInstante([a,b,c], +new Date("2026-12-05T13:30:00-04:00"))[0]!;
  expect(enRuta.lon).toBe(-63.5);
  expect(enRuta.lat).toBe(-17.5);
});
