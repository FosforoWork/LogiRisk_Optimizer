import { useState } from "react";
import { api } from "../api/client";
import type { Escenario, Quiebre, Replay, Sobre } from "../api/types";
import { EstadoCarga, Procedencia, useConsulta } from "../components/Data";
import { Rotulo } from "../components/Rotulo";
import { cifraEje, etiqueta, marcas, nombresEscenario, fecha, numero } from "../presentation";
import { Captions } from "../components/Captions";
import { TablaQuiebres } from "./Trazas";
export function VistaReplay({
  sobre,
  quiebres = [],
  incompleto = false,
}: {
  sobre: Sobre<Replay>;
  quiebres?: Quiebre[];
  incompleto?: boolean;
}) {
  const [esc, setEsc] = useState<Escenario>("2");
  const diasVentana = Math.max(
    1,
    (new Date(sobre.datos.ventana.hasta).getTime() -
      new Date(sobre.datos.ventana.desde).getTime()) /
      86400000,
  );
  const rows = quiebres.filter((q) => String(q.escenario) === esc),
    unicos = [...new Map(rows.map((q) => [q.id_quiebre, q])).values()],
    max = Math.max(...unicos.map((q) => q.unidades_faltantes), 1);
  return (
    <>
      <Rotulo tipo="SUPUESTO" />
      <TablaTrayectorias replay={sobre.datos} />
      <p>
        Estimación condicional · n = 1 trayectoria por escenario. Ventana histórica:{" "}
        {fecha(sobre.datos.ventana.desde)} a {fecha(sobre.datos.ventana.hasta)} ·{" "}
        {numero(sobre.datos.ventana.dias_bloqueados)} días expuestos, medición histórica.
      </p>
      <p>{sobre.datos.nota}</p>
      <p>
        Inventario, reposiciones y bloqueos diarios no están disponibles en la API; se muestra el déficit de las trazas.
      </p>
      <label>
        Escenario
        <select value={esc} onChange={(e) => setEsc(e.target.value as Escenario)}>
          {["1", "2", "3"].map((i) => (
            <option key={i} value={i}>{nombresEscenario[i]}</option>
          ))}
        </select>
      </label>
      <div className="grafico-desplazable">
        <svg
          viewBox="0 0 800 220"
          role="img"
          aria-label="Déficit por día del replay, limitado a las trazas cargadas"
        >
          <title>Déficit t, estimación condicional. Día como índice desde inicio de replay</title>
          <path d="M 60 25 V 180 H 760" fill="none" stroke="#1B2A33" />
          {marcas(0, max, 150, 50).map((v) => <text key={v} x="52"
            y={180 - v / max * 150} textAnchor="end" fontSize="12">{cifraEje(v)}</text>)}
          <text x="10" y="15" fontSize="12">t</text>
          {marcas(0, diasVentana).map((dia) => <text key={dia} x={60 + dia / diasVentana * 700}
            y="205" textAnchor="middle" fontSize="12">
            {new Intl.DateTimeFormat("es-BO", { day: "numeric", month: "short", timeZone: "UTC" })
              .format(new Date(new Date(sobre.datos.ventana.desde).getTime() + dia * 86400000))}
          </text>)}
          {unicos.map((q) => <rect key={q.id_quiebre}
            x={60 + q.dia / diasVentana * 700} y={180 - q.unidades_faltantes / max * 150}
            width={Math.max(1, 700 / diasVentana - 1)} height={q.unidades_faltantes / max * 150} fill="#D64933">
            <title>{`${fecha(q.dia_historico)}: ${numero(q.unidades_faltantes)} t · quiebre`}</title>
          </rect>)}
        </svg>
      </div>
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
      <p>Alternativa con semilla fija 0, no disponibilidad observada.</p>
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
      <Captions claves={["replay", "comparacion"]} />
      <VistaReplay
        sobre={r.data.rep}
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
    <div className="tabla">
      <table>
        <caption>Trayectoria única por escenario · estimación condicional</caption>
        <thead>
          <tr>
            {["Escenario", "Costo (USD)", "Días de quiebre", "Déficit pico (t)"].map((t) => (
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
                <th scope="row">{id}</th>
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
