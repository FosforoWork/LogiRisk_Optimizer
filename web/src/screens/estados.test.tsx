import { expect, it, vi } from "vitest";
import { renderToString } from "react-dom/server";
const consulta = vi.hoisted(() => ({ error: "Sin snapshot. Pulsa Actualizar datos" }));
vi.mock("../components/Data", async (importar) => {
  const real = await importar<typeof import("../components/Data")>();
  return {
    ...real,
    useConsulta: () => ({ data: null, error: consulta.error, reintentar: vi.fn() }),
  };
});
import Corredor from "./Corredor";
import Escenarios from "./Escenarios";
import Replay from "./Replay";
import Trazas from "./Trazas";
import Metodologia from "./Metodologia";
it.each([
  ["Corredor", <Corredor />],
  ["Escenarios", <Escenarios onResultado={() => {}} />],
  ["Replay", <Replay id="resultado" />],
  ["Trazas", <Trazas id="resultado" />],
  ["Metodología", <Metodologia />],
] as const)("%s muestra error y permite reintentar", (_nombre, pantalla) => {
  const html = renderToString(pantalla);
  expect(html).toContain('role="alert"');
  expect(html).toContain(consulta.error);
  expect(html).toContain("Reintentar");
});
