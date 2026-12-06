/** Exportación CSV local: sin red, sin dependencias, independiente del idioma del navegador. */

export interface ColumnaCsv<T> {
  /** Nombre estable de la columna (el campo de la API, con su unidad en el sufijo). */
  clave: keyof T & string;
}

const PELIGRO_FORMULA = /^[=+\-@\t\r]/;

/**
 * Convierte una celda. Las cadenas que una hoja de cálculo interpretaría como fórmula
 * (=, +, -, @, tab, CR) se prefijan con apóstrofo para que se lean como texto.
 * Los números salen con punto decimal y sin separador de miles: son datos, no presentación.
 */
export function celda(valor: unknown): string {
  if (valor === null || valor === undefined) return "";
  if (typeof valor === "number") return Number.isFinite(valor) ? String(valor) : "";
  if (typeof valor === "boolean") return valor ? "true" : "false";
  let texto = String(valor);
  if (PELIGRO_FORMULA.test(texto)) texto = `'${texto}`;
  return /[",\r\n]/.test(texto) ? `"${texto.replaceAll('"', '""')}"` : texto;
}

/** RFC 4180: separador coma, saltos CRLF, encabezado con las claves de columna. */
export function aCsv<T extends object>(columnas: ColumnaCsv<T>[], filas: readonly T[]): string {
  const encabezado = columnas.map((c) => celda(c.clave)).join(",");
  const cuerpo = filas.map((f) =>
    columnas.map((c) => celda((f as Record<string, unknown>)[c.clave])).join(","),
  );
  return [encabezado, ...cuerpo].join("\r\n") + "\r\n";
}

/** Unión de claves de TODAS las filas, en orden de aparición (una fila puede traer menos campos). */
export function columnasDe<T extends object>(filas: readonly T[]): ColumnaCsv<T>[] {
  const claves = new Set<string>();
  for (const fila of filas) for (const clave of Object.keys(fila ?? {})) claves.add(clave);
  return [...claves].map((clave) => ({ clave: clave as keyof T & string }));
}

/** logirisk_<tabla>_<sha8>_<AAAA-MM-DD>.csv, solo caracteres seguros. */
export function nombreArchivo(tabla: string, sha256: string | undefined, ahora: Date): string {
  const limpio = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  const dia = ahora.toISOString().slice(0, 10);
  return `logirisk_${limpio(tabla)}_${limpio((sha256 ?? "sin-sha").slice(0, 8))}_${dia}.csv`;
}

/** Descarga en el navegador. UTF-8 con BOM para que Excel respete las tildes. */
export function descargar(nombre: string, csv: string): void {
  const url = URL.createObjectURL(new Blob(["﻿", csv], { type: "text/csv;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = nombre;
  a.rel = "noopener";
  document.body.append(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
