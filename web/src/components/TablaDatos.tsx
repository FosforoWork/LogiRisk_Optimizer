import type { Columna } from "../api/types";
import { etiquetaColumna, esquemaColumna, valorColumna } from "../presentation";
import { DescargarCsv } from "./DescargarCsv";

export function TablaDatos<T extends object>({ titulo, filas, sha256, nota = "medición histórica", esquema = {}, ruta = "", caption }: {
  titulo: string; filas: readonly T[]; sha256?: string | null; nota?: string;
  esquema?: Record<string, Columna>; ruta?: string; caption?: string;
}) {
  const claves = Object.keys(filas[0] ?? {});
  return <section aria-label={titulo}>
    <h2>{titulo}</h2>
    <DescargarCsv tabla={titulo} filas={filas} sha256={sha256 ?? undefined} descripcion={titulo} nota={nota} />
    <div className="tabla" tabIndex={0} role="region" aria-label={`${titulo}, tabla desplazable`}>
      <table><caption>{titulo} · {nota}{caption && ` · ${caption}`}</caption>
        <thead><tr>{claves.map((c) => <th scope="col" key={c}>{etiquetaColumna(c, esquemaColumna(esquema, ruta, c))}</th>)}</tr></thead>
        <tbody>{filas.map((f, i) => <tr key={i}>{claves.map((c) => {
          const v = (f as Record<string, unknown>)[c];
          return <td key={c} className={typeof v === "number" ? "numero-tabla" : undefined}>
            {valorColumna(c, v, esquemaColumna(esquema, ruta, c))}</td>;
        })}</tr>)}</tbody>
      </table>
    </div>
    {!filas.length && <p>Sin filas.</p>}
  </section>;
}
