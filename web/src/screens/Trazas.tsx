import { DescargarCsv } from "../components/DescargarCsv";
import { useState } from "react";
import { api } from "../api/client";
import type { Cadena, Quiebre, Sobre, Trazas } from "../api/types";
import { EstadoCarga, Paginacion, Procedencia, useConsulta } from "../components/Data";
import { etiqueta, etiquetaColumna, valorColumna, fecha, numero, ordenarId } from "../presentation";
import { Rotulo } from "../components/Rotulo";
export function TablaQuiebres({
  filas,
  seleccionar,
  resultadoId,
}: {
  resultadoId?: string;
  filas: Quiebre[];
  seleccionar?: (id: string) => void;
}) {
  const [pagina, setPagina] = useState(0);
  const porId = new Map<string, Quiebre[]>();
  for (const fila of filas) {
    const grupo = porId.get(fila.id_quiebre) ?? [];
    grupo.push(fila);
    porId.set(fila.id_quiebre, grupo);
  }
  const grupos = [...porId.values()].sort((a, b) => ordenarId(a[0]!.id_quiebre, b[0]!.id_quiebre));
  const offset = Math.min(pagina * 25, Math.max(0, Math.ceil(grupos.length / 25) - 1) * 25);
  return (
    <>
      <div className="tabla tabla-quiebres" tabIndex={0} role="region"
        aria-label="Quiebres y atribuciones, tabla desplazable">
        <table>
          <caption>Evento → tramo → déficit → costo · estimación condicional; una fila por quiebre</caption>
          <thead><tr>
            {["Quiebre / cadena causal", "Fecha histórica (La Paz)", "Tramos implicados", "Déficit (t)", "Costo (USD)"]
              .map((t) => <th scope="col" key={t}>{t}</th>)}
          </tr></thead>
          <tbody>{grupos.slice(offset, offset + 25).map((grupo) => {
            const q = grupo[0]!;
            return <tr key={q.id_quiebre}>
              <th scope="row"><details onToggle={(e) => {
                if (e.currentTarget.open) seleccionar?.(q.id_quiebre);
              }}>
                <summary>{q.id_quiebre} · Ver cadena causal</summary>
                <p>Evento → tramo → déficit {numero(q.unidades_faltantes)} t → costo {numero(q.costo)} USD.</p>
                {!grupo.some((fila) => fila.id_evento) &&
                  <p>Sin episodio activo atribuible ese día; no se inventa una causa previa.</p>}
                <ul>{grupo.map((fila, i) => <li key={i}>
                  Evento {fila.id_evento ?? "sin atribución"} → {fila.tramo ?? "sin tramo"}
                </li>)}</ul>
                {resultadoId && <OrigenEnQuiebre id={resultadoId} quiebre={q.id_quiebre} />}
              </details></th>
              <td>{fecha(q.dia_historico)}</td>
              <td>{[...new Set(grupo.map((f) => f.tramo ?? "Sin tramo"))].join(", ")}</td>
              <td>{numero(q.unidades_faltantes, "t")}</td>
              <td>{numero(q.costo, "USD")}</td>
            </tr>;
          })}</tbody>
        </table>
      </div>
      <div className="acciones">
        <button disabled={!offset} onClick={() => setPagina(Math.max(0, pagina - 1))}>Anterior</button>
        <span>{grupos.length ? `${offset + 1}–${Math.min(offset + 25, grupos.length)} de ${grupos.length} quiebres` : "Sin quiebres"}</span>
        <button disabled={offset + 25 >= grupos.length} onClick={() => setPagina(pagina + 1)}>Mostrar más</button>
      </div>
    </>
  );
}

function OrigenEnQuiebre({ id, quiebre }: { id: string; quiebre: string }) {
  const [abierto, setAbierto] = useState(false);
  return <details onToggle={(e) => setAbierto(e.currentTarget.open)}>
    <summary>Eventos y filas de origen</summary>
    {abierto && <CadenaDetalle id={id} quiebre={quiebre} />}
  </details>;
}
export type TablaCadena = "quiebre" | "eventos" | "filas";
export function PaginaCadena({
  sobre,
  tabla,
  cambiar,
}: {
  sobre: Sobre<Cadena>;
  tabla: TablaCadena;
  cambiar: (n: number) => void;
}) {
  const pagina = sobre.datos[tabla];
  return (
    <section aria-label={`Página de ${tabla}`}>
      <h3>{tabla === "filas" ? "Filas de origen" : tabla}</h3>
      <DescargarCsv<object> tabla={tabla} filas={pagina.filas} sha256={sobre.sha256 ?? undefined}
        descripcion={`Cadena causal: ${tabla}, filas cargadas`}
        nota={tabla === "quiebre" ? "estimación condicional, SUPUESTO" : "medición histórica"} />
      <p>{sobre.datos.limites.replaceAll("_", " ")}</p>
      <p>Esta paginación controla solo {tabla}.</p>
      {pagina.filas.length ? (
        pagina.filas.map((fila, i) => (
          <dl key={i}>
            {Object.entries(fila).map(([clave, valor]) => {
              const columna = Object.entries(sobre.esquema).find(
                ([ruta]) => ruta.includes(tabla) && ruta.endsWith(`.${clave}`),
              )?.[1];
              return (
                <div key={etiqueta(clave)}>
                  <dt>
                    {etiquetaColumna(clave, columna)}
                    {columna ? ` · ${etiqueta(columna.tipo)}` : ""}
                  </dt>
                  <dd>
                    {valorColumna(clave, valor, columna)}
                  </dd>
                </div>
              );
            })}
          </dl>
        ))
      ) : (
        <p>Sin filas en esta tabla.</p>
      )}
      <Paginacion
        offset={pagina.offset}
        total={pagina.total}
        hayMas={pagina.hay_mas}
        cambiar={cambiar}
      />
    </section>
  );
}
function TablaCadenaDetalle({
  id,
  quiebre,
  tabla,
}: {
  id: string;
  quiebre: string;
  tabla: TablaCadena;
}) {
  const [offset, setOffset] = useState(0);
  const r = useConsulta(
    (s) => api.cadena(id, quiebre, { offset, limit: 200 }, s),
    [id, quiebre, offset],
  );
  return r.data ? (
    <>
      <PaginaCadena sobre={r.data} tabla={tabla} cambiar={setOffset} />

    </>
  ) : (
    <EstadoCarga {...r} />
  );
}
function CadenaDetalle({ id, quiebre }: { id: string; quiebre: string }) {
  return (
    <section>
      <h2>Cadena causal {quiebre}</h2>
      <p>Evento real → tramo → déficit supuesto (t) → costo supuesto (USD).</p>
      {(["quiebre", "eventos", "filas"] as const).map((tabla) => (
        <TablaCadenaDetalle key={tabla} id={id} quiebre={quiebre} tabla={tabla} />
      ))}
    </section>
  );
}
function tarifaQuiebre(filas: Quiebre[]) {
  const fila = filas.find((q) => q.unidades_faltantes > 0);
  return fila ? fila.costo / fila.unidades_faltantes : null;
}
export function VistaTrazas({
  sobre,
  seleccionar,
  resultadoId,
}: {
  resultadoId?: string;
  sobre: Sobre<Trazas>;
  seleccionar?: (id: string) => void;
}) {
  return (
    <>
      <Rotulo tipo="SUPUESTO" />
      <p>
        Exposición coincidente ≠ bloqueo confirmado. n de página ={" "}
        {numero(sobre.datos.quiebres.length)} filas de atribución, no quiebres únicos.
      </p>
      <p>{sobre.datos.limites.replaceAll("_", " ")}</p>
      <p>Costo de quiebre: {numero(tarifaQuiebre(sobre.datos.quiebres))} USD/t
        (constante, parámetro). El costo de cada quiebre se cuenta una vez.</p>
      <p>Medición: evento, tramo, día histórico, duración (h).
        Estimación condicional — SUPUESTO: faltante y costo.</p>
      <DescargarCsv tabla="quiebres" filas={sobre.datos.quiebres} sha256={sobre.sha256 ?? undefined}
        descripcion="Quiebres y atribuciones completos" nota="estimación condicional, SUPUESTO; evento y fecha: medición histórica" />
      <TablaQuiebres filas={sobre.datos.quiebres} seleccionar={seleccionar} resultadoId={resultadoId} />
      {!sobre.datos.quiebres.length && (
        <p>Sin quiebres en esta página. Simula otros parámetros en Escenarios.</p>
      )}
      <Procedencia sobre={sobre} />
    </>
  );
}
export default function Pantalla({ id }: { id: string | null }) {
  const r = useConsulta(
    (s) => (id ? api.todasTrazas(id, s) : Promise.resolve(null)),
    [id],
  );
  if (!id)
    return (
      <p>
        Primero <a href="#/escenarios">simula en Escenarios</a> para consultar las trazas.
      </p>
    );
  return (
    <>
      {r.data ? (
        <>
          <VistaTrazas sobre={r.data} resultadoId={id} />
        </>
      ) : (
        <EstadoCarga {...r} />
      )}
    </>
  );
}
