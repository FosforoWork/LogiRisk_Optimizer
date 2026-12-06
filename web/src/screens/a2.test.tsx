import { expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import c from "../fixtures/corredor";
import s from "../fixtures/simulacion";
import { marcas, etiqueta } from "../presentation";
import { VistaCorredor } from "./Corredor";
import { Formulario, VistaEscenarios } from "./Escenarios";
import { VistaReplay } from "./Replay";
import { VistaTrazas, TablaQuiebres } from "./Trazas";
import { VistaMetodologia } from "./Metodologia";
import type { Corredor, Geometria, Parametros, Replay, Simulacion, Sobre, Trazas, Metodologia } from "../api/types";

it("elige hasta seis marcas separadas y conserva extremos", () => {
  for (const max of [0.064468, 473.7, 425.634, 100000]) {
    const ticks = marcas(0, max);
    expect(ticks.length).toBeLessThanOrEqual(6);
    expect(ticks[0]).toBe(0);
    expect(ticks.at(-1)).toBe(max);
    for (let i = 1; i < ticks.length; i++) {
      expect((ticks[i]! - ticks[i - 1]!) / max * 680).toBeGreaterThanOrEqual(120);
    }
  }
  expect(marcas(5, 5)).toEqual([5]);
  expect(marcas(NaN, 2)).toEqual([]);
  expect(etiqueta("nuevo_parametro")).toBe("nuevo parametro");
});
it("pantallas con datos conservan una cobertura y texto sin nombres internos", () => {
  const sobre = s.trazas as Sobre<Trazas>;
  const metodologia: Sobre<Metodologia> = { ...sobre, datos: {
    secciones: [], banner_tracking: "", rotulo_flota: "", regla_desvio: "", sesgo_residual: "", captions: {},
  } };
  const vistas = [
    <VistaCorredor sobre={c.corredor as Sobre<Corredor>} geometria={c.geometria as unknown as Sobre<Geometria>} />,
    <><Formulario sobre={s.parametros as Sobre<Parametros>} busy={false} onSimular={() => {}} />
      <VistaEscenarios sobre={s.simulacion as Sobre<Simulacion>} n={1000} /></>,
    <VistaReplay sobre={s.replay as Sobre<Replay>} quiebres={sobre.datos.quiebres} />,
    <VistaTrazas sobre={sobre} />,
    <VistaMetodologia sobre={metodologia} />,
  ];
  for (const vista of vistas) {
    const html = renderToStaticMarkup(vista);
    const texto = html.replace(/<[^>]*>/g, "");
    expect(texto).not.toContain("Sin dato a Sin dato");
    expect(html.match(/Cobertura:/g)?.length ?? 0).toBeLessThanOrEqual(1);
    expect(texto).not.toMatch(/\b[a-z]+_[a-z_]+\b/);
  }
});
it("agrupa atribuciones y limita la tabla a 25 quiebres", () => {
  const q = (s.trazas as Sobre<Trazas>).datos.quiebres[0]!;
  const filas = Array.from({ length: 60 }, (_, i) => ({ ...q, id_quiebre: `2:0:${Math.floor(i / 2)}` }));
  const html = renderToStaticMarkup(<TablaQuiebres filas={filas} />);
  expect(html.match(/<tr>/g)).toHaveLength(26);
  expect(html).toContain("de 30 quiebres");
  expect(html).not.toContain("repetido");
});
