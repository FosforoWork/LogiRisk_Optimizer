import { expect, it, vi } from "vitest";
import { Cliente, ErrorLogiRisk } from "./client";
const sobre = {
  sha256: null,
  cobertura: { desde: null, hasta: null },
  esquema: {},
  advertencias: [],
  datos: {},
};
it("conserva el sobre de error", async () => {
  const body = { ...sobre, error: { codigo: "SNAPSHOT_CAMBIO", mensaje: "Vuelve a consultar." } };
  const cliente = new Cliente(
    vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify(body), { status: 409 })),
  );
  await expect(cliente.estado()).rejects.toMatchObject({
    name: "ErrorLogiRisk",
    codigo: "SNAPSHOT_CAMBIO",
    message: "Vuelve a consultar.",
    status: 409,
    sobre: body,
  });
});
it("envía POST JSON con cabecera local", async () => {
  const mock = vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify(sobre)));
  await new Cliente(mock).simular({ sha256: "a".repeat(64), params: {} });
  expect(mock).toHaveBeenCalledWith(
    "/api/v1/simulaciones",
    expect.objectContaining({
      method: "POST",
      headers: { "Content-Type": "application/json", "X-LogiRisk-Client": "local" },
      body: JSON.stringify({ sha256: "a".repeat(64), params: {} }),
    }),
  );
});
it("propaga señal y aborta la petición pendiente", async () => {
  const controller = new AbortController();
  const mock = vi.fn<typeof fetch>().mockImplementation(
    (_url, opciones) =>
      new Promise((_resolve, reject) => {
        opciones?.signal?.addEventListener(
          "abort",
          () => reject(new DOMException("Cancelada", "AbortError")),
          { once: true },
        );
      }),
  );
  const pendiente = new Cliente(mock).estado(controller.signal);
  const comprobacion = expect(pendiente).rejects.toMatchObject({ name: "AbortError" });
  controller.abort();
  await comprobacion;
  expect(mock.mock.calls[0]?.[1]?.signal).toBe(controller.signal);
});
it("GET no envía cuerpo y codifica consultas", async () => {
  const mock = vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify(sobre)));
  await new Cliente(mock).activos({ t: "2026-12-05T12:00:00-04:00" });
  expect(mock.mock.calls[0]?.[0]).toBe(
    "/api/v1/episodios/activos?t=2026-12-05T12%3A00%3A00-04%3A00",
  );
  expect(mock.mock.calls[0]?.[1]).not.toHaveProperty("body");
});
it("tipa fallos de conexión", async () => {
  const cliente = new Cliente(vi.fn<typeof fetch>().mockRejectedValue(new Error("/ruta/interna")));
  await expect(cliente.estado()).rejects.toBeInstanceOf(ErrorLogiRisk);
  await expect(cliente.estado()).rejects.toMatchObject({ codigo: "CONEXION", status: 0 });
});
it.each([413, 422, 429])("conserva error HTTP %s para admisión y validación", async (status) => {
  const body = {
    ...sobre,
    error: { codigo: "PARAMETROS_INVALIDOS", mensaje: "Revisa parámetros." },
  };
  const cliente = new Cliente(
    vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify(body), { status })),
  );
  await expect(cliente.simular({ sha256: "a".repeat(64) })).rejects.toMatchObject({
    status,
    sobre: body,
  });
});

it("conserva cuerpo 502 de actualización y snapshot anterior", async () => {
  const body = {
    ...sobre,
    datos: { estado: "sin red", snapshot_conservado: true },
    error: { codigo: "ACTUALIZACION_FALLIDA", mensaje: "No se pudo procesar la solicitud." },
  };
  const cliente = new Cliente(
    vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify(body), { status: 502 })),
  );
  await expect(cliente.actualizar()).rejects.toMatchObject({
    codigo: "ACTUALIZACION_FALLIDA",
    status: 502,
    sobre: body,
  });
});
it.each([200, 409, 502])(
  "respuesta no JSON conserva HTTP %s sin filtrar contenido",
  async (status) => {
    const cliente = new Cliente(
      vi
        .fn<typeof fetch>()
        .mockResolvedValue(new Response("<html>ruta privada</html>", { status })),
    );
    await expect(cliente.actualizar()).rejects.toMatchObject({
      codigo: "RESPUESTA_INVALIDA",
      status,
      message: "Respuesta local no JSON.",
    });
  },
);
it("carga todas las réplicas con límite 1000 y la misma señal", async () => {
  const pagina = (filas: unknown[], total: number) => new Response(JSON.stringify({
    ...sobre, datos: { filas, total, offset: 0, limit: 1000, hay_mas: filas.length < total },
  }));
  const replica = { costo_usd: 1, dias_quiebre: 0, unidades_faltantes: 0, deficit_pico_t: 0 };
  const mock = vi.fn<typeof fetch>()
    .mockResolvedValueOnce(pagina(Array(1000).fill(replica), 1001))
    .mockResolvedValueOnce(pagina([replica], 1001));
  const signal = new AbortController().signal;
  const progreso = vi.fn();
  const r = await new Cliente(mock).todasReplicas("id", "2", signal, progreso);
  expect(r.datos.filas).toHaveLength(1001);
  expect(r.datos.hay_mas).toBe(false);
  expect(mock.mock.calls[0]?.[0]).toContain("limit=1000");
  expect(mock.mock.calls[1]?.[0]).toContain("offset=1000");
  expect(mock.mock.calls.every(([, opciones]) => opciones?.signal === signal)).toBe(true);
  expect(progreso).toHaveBeenCalledWith("1000 de 1001 réplicas");
});
