import { DescargarCsv } from "../components/DescargarCsv";
import { useState } from "react";
import { api } from "../api/client";
import type { Escenario, Quiebre, Replay, Sobre } from "../api/types";
import { EstadoCarga, Procedencia, useConsulta } from "../components/Data";
import { Rotulo } from "../components/Rotulo";
import { etiquetaColumna, etiqueta, nombresEscenario, fecha, numero } from "../presentation";
import { Diario } from "./replay/Diario";
import { TablaQuiebres } from "./Trazas";
export function VistaReplay({
  sobre,
  id,
  quiebres = [],
  incompleto = false,
}: {
  sobre: Sobre<Replay>;
  id?: string;
  quiebres?: Quiebre[];
  incompleto?: boolean;
}) {
  const [esc, setEsc] = useState<Escenario>("2");
  const rows = quiebres.filter((q) => String(q.escenario) === esc);
  return (
    <>
      <Rotulo tipo="SUPUESTO" />
      <TablaTrayectorias replay={sobre.datos} />
      <DescargarCsv tabla="trayectorias" sha256={sobre.sha256 ?? undefined}
        filas={Object.entries(sobre.datos.escenarios).flatMap(([escenario, r]) =>
          r.replicas.map((fila) => ({ escenario, ...fila })))}
        descripcion="Trayectorias por escenario" nota="estimación condicional, SUPUESTO" />
      <p>
        Estimación condicional · n = 1 trayectoria por escenario. Ventana histórica:{" "}
        {fecha(sobre.datos.ventana.desde)} a {fecha(sobre.datos.ventana.hasta)} ·{" "}
        {numero(sobre.datos.ventana.dias_bloqueados)} días expuestos, medición histórica.
      </p>
      <p>{sobre.datos.nota}</p>
      <label>
        Escenario
        <select value={esc} onChange={(e) => setEsc(e.target.value as Escenario)}>
          {["1", "2", "3"].map((i) => (
            <option key={i} value={i}>{nombresEscenario[i]}</option>
          ))}
        </select>
      </label>
      {id && <Diario id={id} escenario={esc} />}
      {!rows.length && (
        <p>
          {incompleto
            ? "Sin filas del escenario en la primera página cargada; consulta Trazas. No prueba ausencia de quiebres."
            : "Sin quiebres del escenario en las trazas cargadas."}
        </p>
      )}
      <TablaQuiebres filas={rows} />
      <h2>Comparación · USD · estimación condicional</h2>
      <dl>
        {Object.entries(sobre.datos.comparacion).map(([clave, valor]) => (
          <div key={clave}>
            <dt>{etiqueta(clave)}</dt>
            <dd>{numero(valor, "USD")} USD</dd>
          </div>
        ))}
      </dl>

      {!id && <p>Alternativa con semilla fija 0, no disponibilidad observada.</p>}
      <Procedencia sobre={sobre} />
    </>
  );
}
export default function Pantalla({ id }: { id: string | null }) {
  const r = useConsulta(
    async (s) => {
      if (!id) return null;
      const [rep, trazas] = await Promise.all([
        api.replay(id, s),
        api.todasTrazas(id, s),
      ]);
      return { rep, trazas };
    },
    [id],
  );
  if (!id)
    return (
      <p>
        Primero <a href="#/escenarios">simula en Escenarios</a> para consultar el replay.
      </p>
    );
  return r.data ? (
    <>
      <VistaReplay
        sobre={r.data.rep}
        id={id}
        quiebres={r.data.trazas.datos.quiebres}
        incompleto={r.data.trazas.datos.hay_mas}
      />
      <p>
        Se muestran {numero(r.data.trazas.datos.quiebres.length)} de{" "}
        {numero(r.data.trazas.datos.total)} filas.{" "}
        <a href="#/trazas">Consulta todas las páginas en Trazas</a>.
      </p>

    </>
  ) : (
    <EstadoCarga {...r} />
  );
}

export function TablaTrayectorias({ replay }: { replay: Replay }) {
  return (
    <div className="tabla" tabIndex={0} role="region"
        aria-label="Trayectorias por escenario, tabla desplazable">
      <table>
        <caption>Trayectoria única por escenario · estimación condicional</caption>
        <thead>
          <tr>
            {["Escenario", etiquetaColumna("costo_usd"), etiquetaColumna("dias_quiebre"), etiquetaColumna("deficit_pico_t")].map((t) => (
              <th scope="col" key={t}>
                {t}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {Object.entries(replay.escenarios).map(([id, escenario]) => {
            const replica = escenario.replicas[0];
            return (
              <tr key={id}>
                <th scope="row">{nombresEscenario[id]}</th>
                <td>{numero(replica?.costo_usd, "USD")}</td>
                <td>{numero(replica?.dias_quiebre, "dia")}</td>
                <td>{numero(replica?.deficit_pico_t, "t")}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
