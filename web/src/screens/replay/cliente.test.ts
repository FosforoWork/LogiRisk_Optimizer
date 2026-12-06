import { expect, it, vi } from "vitest";
import { Cliente } from "../../api/client";
import { diarioFixture } from "../../fixtures/diario";
it("diario codifica identificador, escenario, límite, offset y señal", async () => {
  const mock = vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify(diarioFixture['2'])));
  const signal = new AbortController().signal;
  await new Cliente(mock).diario('a/b', '2', { limit: 25, offset: 50 }, signal);
  expect(mock).toHaveBeenCalledWith('/api/v1/simulaciones/a%2Fb/replay/diario?escenario=2&limit=25&offset=50',
    expect.objectContaining({ signal, method: 'GET' }));
});
it("todoDiario pagina de 1000 en 1000 y conserva todas las filas", async () => {
  const base = diarioFixture['2'];
  const filas = Array.from({ length: 1001 }, (_, dia) => ({ ...base.datos.diario[0], dia }));
  const pagina = (offset: number) => new Response(JSON.stringify({ ...base,
    datos: { ...base.datos, diario: filas.slice(offset, offset + 1000), total: 1001, offset } }));
  const mock = vi.fn<typeof fetch>().mockResolvedValueOnce(pagina(0)).mockResolvedValueOnce(pagina(1000));
  const signal = new AbortController().signal;
  const resultado = await new Cliente(mock).todoDiario('id', '2', signal);
  expect(resultado.datos.diario).toEqual(filas);
  expect(resultado.datos.hay_mas).toBe(false);
  expect(mock.mock.calls.map(([url]) => url)).toEqual([
    '/api/v1/simulaciones/id/replay/diario?escenario=2&limit=1000',
    '/api/v1/simulaciones/id/replay/diario?escenario=2&limit=1000&offset=1000',
  ]);
  expect(mock.mock.calls.every(([, opciones]) => opciones?.signal === signal)).toBe(true);
});
it.each([0, 1])("rechaza página vacía antes del total (página %s)", async (n) => {
  const base = diarioFixture['1'];
  const pagina = (diario: unknown[]) => new Response(JSON.stringify({ ...base,
    datos: { ...base.datos, diario, total: 1001 } }));
  const mock = vi.fn<typeof fetch>();
  if (n) mock.mockResolvedValueOnce(pagina(Array(1000).fill(base.datos.diario[0])));
  mock.mockResolvedValueOnce(pagina([]));
  await expect(new Cliente(mock).todoDiario('id', '1')).rejects.toThrow('Página diaria vacía');
});
