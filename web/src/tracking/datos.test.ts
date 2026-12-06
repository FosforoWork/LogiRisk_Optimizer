import { afterEach, expect, it, vi } from "vitest";
import { api, ErrorLogiRisk } from "../api/client";
import { cargarDatos, muestrasEnInstante, mensajeError, remuestrear } from "./datos";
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

it("replay de transporte comparte selección, controles y horizonte respecto del corte elegido", async () => {
  const sha = "a".repeat(64), cobertura = "2026-12-05T12:00:00-04:00";
  const t = "2026-12-03T12:00:00-04:00";
  const llamadas: { url: string; cuerpo: Record<string, unknown> }[] = [];
  vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
    const ruta = String(url);
    llamadas.push({ url: ruta, cuerpo: JSON.parse(String(init?.body ?? "{}")) });
    let datos: unknown = {};
    if (ruta.endsWith("/simulacion/parametros")) datos = { parametros: [] };
    if (ruta.endsWith("/estado")) datos = { legible: true };
    if (ruta.endsWith("/tracking/corte")) datos = { t };
    if (ruta.includes("/corredor?")) datos = { perfil: [] };
    if (ruta.endsWith("/tracking/posiciones")) datos = { filas: [], inicio: "2026-12-02T16:00:00.000Z", hay_mas: false };
    const sinSnapshot = ruta.endsWith("/metodologia");
    return new Response(JSON.stringify({ sha256: sinSnapshot ? null : sha,
      sha256_catalogo: sinSnapshot ? null : "catalogo", cobertura: { hasta: cobertura },
      esquema: {}, advertencias: [], datos }));
  });
  const config = { transporte: { costo_km_usd: 2, costo_espera_usd_h: 20 },
    politica: "ahorro_estable" as const, horizonte_h: 24 };
  const resultado = await cargarDatos(new AbortController().signal,
    { incluir_d: true, buffer_m: 550 }, { demanda_diaria_t: 3 },
    { t, n_camiones: 7, velocidad_kmh: 45, ruido_m: 4, intervalo_s: 15, seed: 7, escalon_s: 300 }, config);
  for (const ruta of ["/tracking/corte", "/tracking/posiciones"]) {
    expect(llamadas.find((l) => l.url.endsWith(ruta))?.cuerpo).toMatchObject({
      sha256: sha, incluir_d: true, buffer_m: 550, params: { demanda_diaria_t: 3 },
      n_camiones: 7, velocidad_kmh: 45, ruido_m: 4, intervalo_s: 15, seed: 7,
      inicio: "2026-12-02T16:00:00.000Z", duracion_s: 86400, escalon_s: 300,
      transporte: config.transporte, politica: config.politica,
    });
  }
  expect(resultado.efectivos?.t).toBe(t);
  expect(resultado.configuracion).toEqual(config);
  expect(resultado.metodologia).toEqual({});
});

it("remuestreo conserva ambos lados de espera, cambio de ruta y llegada", () => {
  const inicio = +new Date(muestra.t);
  const filas = Array.from({ length: 15001 }, (_, i): Muestra => {
    const distancia = i <= 100 ? i : i <= 127 ? 101 : i - 26;
    return { ...muestra, t: new Date(inicio + i * 1000).toISOString(),
      distancia_m: distancia, distancia_recorrida_m: distancia,
      lon: -63 - distancia / 100000, estado: i < 101 ? "circulando" : i < 127 ? "esperando" : i < 15000 ? "en alternativa" : "entregado",
      ruta_utilizada: i < 201 ? "principal" : "alternativa-1",
      velocidad_kmh: i >= 101 && i < 127 || i === 15000 ? 0 : 60,
      costo_acumulado_usd: i, espera_h: Math.max(0, Math.min(26, i - 101)) / 3600 };
  });
  const reducidas = remuestrear(filas);
  expect(reducidas.length).toBeLessThan(filas.length);
  for (const i of [0, 100, 101, 126, 127, 200, 201, 14999, 15000])
    expect(reducidas.some((m) => m.t === filas[i]!.t)).toBe(true);
  const detenido = muestrasEnInstante(reducidas, inicio + 110500)[0]!;
  expect(detenido.estado).toBe("esperando");
  expect(detenido.distancia_m).toBe(101);
  expect(detenido.velocidad_kmh).toBe(0);
  expect(detenido.lon).toBe(filas[101]!.lon);
  expect(muestrasEnInstante(reducidas, inicio + 201000)[0]!.ruta_utilizada).toBe("alternativa-1");
  expect(muestrasEnInstante(reducidas, inicio + 15000000)[0]!.estado).toBe("entregado");
});

it("no elimina eventos aunque los límites obligatorios excedan el objetivo visual", () => {
  const inicio = +new Date(muestra.t);
  const filas = Array.from({ length: 12001 }, (_, i): Muestra => ({ ...muestra,
    t: new Date(inicio + i * 1000).toISOString(), estado: i % 2 ? "esperando" : "circulando" }));
  expect(remuestrear(filas)).toHaveLength(filas.length);
});
