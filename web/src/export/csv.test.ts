import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { createElement } from "react";
import { aCsv, celda, columnasDe, nombreArchivo } from "./csv";
import { DescargarCsv } from "../components/DescargarCsv";

describe("celda", () => {
  it("neutraliza fórmulas de hoja de cálculo en texto", () => {
    for (const peligro of ["=1+1", "+cmd", "-2+3", "@SUM(A1)", "\tx", "\rx"]) {
      expect(celda(peligro).replaceAll('"', "").startsWith("'")).toBe(true);
    }
  });
  it("no altera números negativos ni cero", () => {
    expect(celda(-5.25)).toBe("-5.25");
    expect(celda(0)).toBe("0");
  });
  it("números sin separador de miles ni coma decimal", () => {
    expect(celda(3856.5)).toBe("3856.5");
  });
  it("escapa comillas, comas y saltos de línea", () => {
    expect(celda('a"b')).toBe('"a""b"');
    expect(celda("a,b")).toBe('"a,b"');
    expect(celda("a\nb")).toBe('"a\nb"');
  });
  it("nulos, no finitos y booleanos", () => {
    expect(celda(null)).toBe("");
    expect(celda(undefined)).toBe("");
    expect(celda(Number.NaN)).toBe("");
    expect(celda(Number.POSITIVE_INFINITY)).toBe("");
    expect(celda(true)).toBe("true");
    expect(celda(false)).toBe("false");
  });
});

describe("aCsv", () => {
  const filas = [
    { dia: 0, inventario_t: 7, tramo: "scz-cbba-t01", nota: null },
    { dia: 1, inventario_t: 6.5, tramo: "=HYPERLINK(1)", nota: 'dice "hola"' },
  ];
  it("encabezado de claves, CRLF y fila final", () => {
    const csv = aCsv(columnasDe(filas), filas);
    expect(csv.split("\r\n")).toEqual([
      "dia,inventario_t,tramo,nota",
      "0,7,scz-cbba-t01,",
      `1,6.5,'=HYPERLINK(1),"dice ""hola"""`,
      "",
    ]);
  });
  it("el encabezado es la unión de claves aunque la primera fila traiga menos campos", () => {
    const parcial = [{ id: 1 }, { id: 2, km_decision: 10.5, mejor: "desvío" }];
    expect(aCsv(columnasDe(parcial), parcial)).toBe("id,km_decision,mejor\r\n1,,\r\n2,10.5,desvío\r\n");
  });
  it("sin filas deja solo el encabezado vacío", () => {
    expect(aCsv(columnasDe([]), [])).toBe("\r\n");
  });
  it("respeta el orden y la selección de columnas pedida", () => {
    expect(aCsv([{ clave: "inventario_t" }, { clave: "dia" }], filas)).toBe("inventario_t,dia\r\n7,0\r\n6.5,1\r\n");
  });
});

describe("nombreArchivo", () => {
  const dia = new Date("2026-12-06T15:00:00Z");
  it("incluye tabla, sha corto y fecha", () => {
    expect(nombreArchivo("Replay diario · esc 2", "a5b2ecccbac87954", dia)).toBe(
      "logirisk_replay-diario-esc-2_a5b2eccc_2026-12-06.csv",
    );
  });
  it("sin sha y sin caracteres peligrosos de ruta", () => {
    expect(nombreArchivo("../../etc/passwd", undefined, dia)).toBe("logirisk_etc-passwd_sin-sha_2026-12-06.csv");
  });
});

describe("DescargarCsv", () => {
  it("botón con nombre accesible y nota de honestidad visible", () => {
    const html = renderToStaticMarkup(
      createElement(DescargarCsv, {
        tabla: "replay",
        filas: [{ dia: 0 }],
        descripcion: "trayectoria diaria del replay",
        nota: "Estimación condicional, SUPUESTO.",
      }),
    );
    expect(html).toContain('aria-label="Descargar CSV: trayectoria diaria del replay"');
    expect(html).toContain("Estimación condicional, SUPUESTO.");
    expect(html).not.toContain("disabled");
  });
  it("deshabilitado y explicado cuando no hay filas", () => {
    const html = renderToStaticMarkup(
      createElement(DescargarCsv, { tabla: "x", filas: [], descripcion: "vacía" }),
    );
    expect(html).toContain("disabled");
    expect(html).toContain("Sin filas para descargar.");
  });
});
