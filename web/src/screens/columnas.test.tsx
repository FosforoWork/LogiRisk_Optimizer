import { expect, it } from "vitest";
import { renderToStaticMarkup as render } from "react-dom/server";
import corredor from "../fixtures/corredor";
import simulacion from "../fixtures/simulacion";
import { diarioFixture } from "../fixtures/diario";
import { columnas, etiquetaColumna, valorColumna } from "../presentation";
import { TablaDatos } from "../components/TablaDatos";
import { aCsv, columnasDe } from "../export/csv";

import { VistaCorredor } from "./Corredor";
import { Resumenes, Distribucion } from "./Escenarios";
import { TablaTrayectorias } from "./Replay";
import { TablaQuiebres } from "./Trazas";
import { VistaDiario } from "./replay/Diario";
import type { Corredor, Geometria, Sobre, Resumen, Pagina, Replica, Replay, Quiebre } from "../api/types";

function tablas(valor: unknown, ruta = ""): { ruta: string; filas: Record<string, unknown>[] }[] {
  if (!valor || typeof valor !== "object") return [];
  if (Array.isArray(valor)) {
    if (valor.length && valor.every((v) => v && typeof v === "object" && !Array.isArray(v))) {
      return [{ ruta, filas: valor }];
    }
    return [];
  }
  return Object.entries(valor).flatMap(([k, v]) => tablas(v, `${ruta}.${k}`));
}
const colecciones = [
  ...tablas(corredor.corredor.datos), ...tablas(simulacion.replay.datos),
  ...tablas({ resumenes: Object.values(simulacion.replay.datos.escenarios) }),
  ...tablas(simulacion.replicas.datos), ...tablas(simulacion.trazas.datos), ...tablas(diarioFixture),
];
it.each(colecciones)("cubre todas las columnas de $ruta y conserva el CSV", ({ filas }) => {
  for (const fila of filas) for (const clave of Object.keys(fila)) expect(columnas, clave).toHaveProperty(clave);
  const html = render(<TablaDatos titulo="Prueba" filas={filas.slice(0, 1)} />);
  for (const cabecera of html.matchAll(/<th scope="col"[^>]*>(.*?)<\/th>/g)) {
    expect(cabecera[1]).not.toMatch(/^[a-z]+( [a-z]+)*$/);
    expect(cabecera[1]).not.toContain("_");
  }
  expect(aCsv(columnasDe(filas), filas).split("\r\n")[0]).toBe(Object.keys(filas[0]!).join(","));
});
it("convierte solo fracciones, nunca el índice ni un conteo", () => {
  expect(valorColumna("fraccion_dias_bloqueados", 0.037)).toBe("3,7 %");
  expect(valorColumna("probabilidad_quiebre", 0.04)).toBe("4,0 %");
  expect(valorColumna("indice", 0.04)).toBe("0,04");
  expect(valorColumna("n_episodios", 4)).toBe("4");
  expect(valorColumna("indice", -0)).toBe("0");
  expect(etiquetaColumna("clave_dias")).toBe("Clave días");
});

it("usa la unidad de la respuesta y no duplica unidades ni convierte el índice", () => {
  const esquema = { json: "number", unidad: "m", tipo: "medicion_historica", nullable: true } as const;
  expect(etiquetaColumna("distancia_m", esquema)).toBe("Distancia (m)");
  expect(etiquetaColumna("indice", { ...esquema, unidad: "adimensional" })).toBe("Índice (adimensional)");
  expect(etiquetaColumna("fraccion_dias_bloqueados", { ...esquema, unidad: "día" }))
    .toBe("Fracción de días bloqueados (%)");
  expect(valorColumna("n_episodios", 4, { ...esquema, json: "integer" })).toBe("4");
});

it("renderiza las cabeceras de las tablas propias sin claves crudas", () => {
  const vistas = [
    <VistaCorredor sobre={corredor.corredor as unknown as Sobre<Corredor>}
      geometria={corredor.geometria as unknown as Sobre<Geometria>} />,
    <Resumenes escenarios={simulacion.replay.datos.escenarios as unknown as Record<string, Resumen>} />,
    <Distribucion sobre={simulacion.replicas as unknown as Sobre<Pagina<Replica>>} />,
    <TablaTrayectorias replay={simulacion.replay.datos as unknown as Replay} />,
    <TablaQuiebres filas={simulacion.trazas.datos.quiebres as unknown as Quiebre[]} />,
    <VistaDiario datos={diarioFixture["1"].datos} escenario="1" />,
  ];
  for (const vista of vistas) {
    const html = render(vista);
    for (const cabecera of html.matchAll(/<th scope="col"[^>]*>(.*?)<\/th>/g)) {
      expect(cabecera[1]).not.toMatch(/^[a-z]+( [a-z]+)*$/);
      expect(cabecera[1]).not.toContain("_");
    }
  }
});
