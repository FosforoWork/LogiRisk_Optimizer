import { expect, it } from "vitest";
import { renderToString } from "react-dom/server";
import corredorFixture from "../fixtures/corredor";
import simulacionFixture from "../fixtures/simulacion";
import type {
  Sobre,
  Corredor,
  Geometria,
  Simulacion,
  Replay,
  Trazas,
  Parametros,
  Pagina,
  Replica,
} from "../api/types";
import { VistaCorredor } from "./Corredor";
import { VistaEscenarios, Formulario, Distribucion } from "./Escenarios";
import { VistaReplay } from "./Replay";
import { VistaTrazas } from "./Trazas";
import { color, numero, ordenarId, projection, validar, histograma, fecha } from "../presentation";
const c = corredorFixture.corredor as Sobre<Corredor>,
  g = corredorFixture.geometria as unknown as Sobre<Geometria>;
const sim = simulacionFixture.simulacion as Sobre<Simulacion>,
  replay = simulacionFixture.replay as Sobre<Replay>,
  trazas = simulacionFixture.trazas as Sobre<Trazas>,
  parametros = simulacionFixture.parametros as Sobre<Parametros>;
it("Corredor conserva procedencia, honestidad, gris y semántica accesible", () => {
  const copy = structuredClone(c);
  copy.datos.perfil[0]!.n_insuficiente = true;
  copy.datos.perfil[0]!.indice = 1;
  const html = renderToString(<VistaCorredor sobre={copy} geometria={g} />);
  for (const t of [
    "NO verificada",
    "extremos aproximados",
    "medición histórica",
    "estimación condicional",
    "adimensional",
    "km",
    "sha256",
    "#9AA7A0",
    'role="img"',
    "aria-label=",
    "<caption>",
    'scope="col"',
    'scope="row"',
  ])
    expect(html).toContain(t);
  expect(html).toMatch(/stroke="#9AA7A0"[^>]*aria-label="Seleccionar/);
});
it("Escenarios, formulario y distribución mantienen supuestos, unidades y accesibilidad", () => {
  const html = renderToString(
    <>
      <Formulario sobre={parametros} busy={false} onSimular={() => {}} />
      <VistaEscenarios sobre={sim} n={200} />
      <Distribucion sobre={simulacionFixture.replicas as Sobre<Pagina<Replica>>} />
    </>,
  );
  for (const t of [
    "SUPUESTO",
    "condicional",
    "USD",
    "réplicas",
    'scope="col"',
    "<caption>",
    'role="img"',
    "aria-label=",
  ])
    expect(html).toContain(t);
});
it("Replay declara series ausentes sin reconstruir motor", () => {
  const html = renderToString(<VistaReplay sobre={replay} quiebres={trazas.datos.quiebres} />);
  for (const t of [
    "SUPUESTO",
    "no están disponibles",
    "estimación condicional",
    'role="img"',
    "aria-label=",
    "<caption>",
    'scope="col"',
  ])
    expect(html).toContain(t);
});
it("Trazas escapa texto de origen y muestra unidades", () => {
  const copy = structuredClone(trazas);
  copy.datos.quiebres[0]!.tramo = "<script>hola</script>";
  const html = renderToString(<VistaTrazas sobre={copy} />);
  for (const t of [
    "SUPUESTO",
    "estimación condicional",
    "USD",
    "Déficit (t)",
    "<caption>",
    'scope="col"',
    "&lt;script&gt;",
  ])
    expect(html).toContain(t);
  expect(html).not.toContain("<script>");
});
it("color prioriza n insuficiente incluso con riesgo máximo", () => {
  expect(color(1, true)).toBe("#9AA7A0");
  expect(color(null, false)).toBe("#9AA7A0");
  expect(color(0, false)).toBe("rgb(43,181,160)");
  expect(color(1, false)).toBe("rgb(214,73,51)");
});
it("proyecta geometría simplificada dentro del encuadre con valores finitos", () => {
  const lineas = projection(g.datos);
  expect(lineas).toHaveLength(10);
  for (const l of lineas)
    for (const [x, y] of l.points) {
      expect(x).toBeGreaterThanOrEqual(40);
      expect(x).toBeLessThanOrEqual(740.001);
      expect(y).toBeGreaterThanOrEqual(40);
      expect(y).toBeLessThanOrEqual(300.001);
    }
});
it("formatea decimales y fechas locales", () => {
  expect(numero(12.5)).toBe("12,5");
  expect(numero(null)).toBe("Sin dato");
  expect(fecha("2026-12-05T04:00:00Z")).toMatch(/, 0?0:00$/);
});
it("ordena identificadores numéricamente", () => {
  expect(["2:0:10", "2:0:2", "3:0:1"].sort(ordenarId)).toEqual(["2:0:2", "2:0:10", "3:0:1"]);
});
it("valida límites reales, enteros y finitud", () => {
  const params = Object.fromEntries(parametros.datos.parametros.map((p) => [p.nombre, p.default]));
  expect(validar(params, parametros.datos.parametros)).toEqual([]);
  for (const value of [-1, 3661, 1.5, NaN])
    expect(validar({ ...params, horizonte_dias: value }, parametros.datos.parametros)).not.toEqual(
      [],
    );
  expect(
    validar({ ...params, p_alternativa_disponible: 1.1 }, parametros.datos.parametros),
  ).not.toEqual([]);
});
it("histograma conserva conteo y admite distribución constante", () => {
  expect(histograma([5, 5])[0]?.n).toBe(2);
  expect(histograma([0, 1, 2, 3]).reduce((s, b) => s + b.n, 0)).toBe(4);
  expect(histograma([])).toEqual([]);
});
