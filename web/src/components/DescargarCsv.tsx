import { useState } from "react";
import { aCsv, columnasDe, descargar, nombreArchivo } from "../export/csv";

/**
 * Botón «Descargar CSV» para una tabla ya cargada en pantalla. Exporta las filas tal como llegaron
 * de la API (claves y unidades estables), sin pedir nada nuevo al servidor.
 */
export function DescargarCsv<T extends object>({
  tabla,
  filas,
  sha256,
  descripcion,
  nota,
}: {
  /** Nombre corto de la tabla; entra en el nombre del archivo. */
  tabla: string;
  filas: readonly T[];
  sha256?: string;
  /** Qué contiene, para el nombre accesible del botón. */
  descripcion: string;
  /** Rótulo de honestidad visible junto al botón (p. ej. «estimación condicional, SUPUESTO»). */
  nota?: string;
}) {
  const [aviso, setAviso] = useState("");
  const vacio = filas.length === 0;
  const exportar = () => {
    descargar(nombreArchivo(tabla, sha256, new Date()), aCsv(columnasDe(filas), filas));
    setAviso(`Descargadas ${filas.length} filas.`);
  };
  return (
    <div className="descarga-csv">
      <button type="button" onClick={exportar} disabled={vacio} aria-label={`Descargar CSV: ${descripcion}`}>
        Descargar CSV
      </button>
      <span role="status">{vacio ? "Sin filas para descargar." : aviso}</span>
      {nota ? <small>{nota}</small> : null}
    </div>
  );
}
