import { DescargarCsv } from "../components/DescargarCsv";
import { TablaDatos } from "../components/TablaDatos";
import { Captions } from "../components/Captions";
import { useMemo, useState } from "react";
import { api } from "../api/client";
import type { Corredor, Geometria, Seleccion, Sobre, Perfil } from "../api/types";
import { Rotulo } from "../components/Rotulo";
import { EstadoCarga, Procedencia, useConsulta } from "../components/Data";
import { etiquetaColumna, cifraEje, marcas, color, fecha, numero, valorColumna, projection } from "../presentation";
export function VistaCorredor({
  sobre,
  geometria,
}: {
  sobre: Sobre<Corredor>;
  geometria: Sobre<Geometria>;
}) {
  const d = sobre.datos,
    [selected, select] = useState("");
  return (
    <>
      <p className="intro">
        Exposición histórica del corredor · ruta{" "}
        {d.ruta.verificada === true ? "verificada" : <Rotulo tipo="NO verificada" />}
      </p>
      <p>
        Exposición coincidente ≠ bloqueo confirmado. Extremos aproximados; esquema local sin mapa
        base ni elevación.
      </p>
      <p>Fuente de geometría: {d.ruta.fuente_geometria ?? "Sin dato"}</p>
      {!d.asignaciones.length && <p>Sin episodios asignados en la ventana elegida.</p>}
      <MapaCorredor corredor={d} geometria={geometria.datos} selected={selected} select={select} />
      <Leyenda />
      <p>Selección: {selected || "pulsa un tramo o usa el teclado"}.</p>
      <PerfilSvg perfil={d.perfil} />
      <TablaTramos perfil={d.perfil} selected={selected} select={select} />
      <DescargarCsv tabla="tramos" filas={d.perfil} sha256={sobre.sha256 ?? undefined}
        descripcion="Métricas por tramo" nota="medición histórica" />
      <TablaDatos titulo="Corredor" filas={d.rutas} sha256={sobre.sha256}
        esquema={sobre.esquema} ruta="rutas[]" />
      <TablaDatos titulo="Pooling a ruta cuando n<30" filas={d.pooling} sha256={sobre.sha256}
        esquema={sobre.esquema} ruta="pooling[]"
        caption="Para cada tramo con n < 30 se usan las métricas agregadas de la ruta; por eso los valores se repiten" />
      <h2>Estacionalidad</h2>
      <BarrasMensuales filas={d.estacionalidad} />
      <DescargarCsv tabla="estacionalidad" filas={d.estacionalidad} sha256={sobre.sha256 ?? undefined}
        descripcion="Estacionalidad mensual" nota="medición histórica" />
      <div className="tabla" tabIndex={0} role="region"
        aria-label="Estacionalidad mensual, tabla desplazable">
        <table>
          <caption>Medición histórica mensual; n no aditivo entre meses</caption>
          <thead>
            <tr>
              {[etiquetaColumna("mes"), etiquetaColumna("n_episodios"),
                etiquetaColumna("fraccion_dias_expuestos"), etiquetaColumna("dias_observados")].map((t) => (
                <th scope="col" key={t}>
                  {t}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {d.estacionalidad.map((m) => (
              <tr key={m.mes}>
                <th scope="row">
                  {new Intl.DateTimeFormat("es", { month: "long", timeZone: "UTC" }).format(
                    new Date(Date.UTC(2020, m.mes - 1)),
                  )}
                </th>
                <td>{numero(m.n)}</td>
                <td>{valorColumna("fraccion_dias_expuestos", m.fraccion_dias_expuestos)}</td>
                <td>{numero(m.dias_observados)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h2>Viaje de referencia</h2>
      <p className="cifra">
        {numero(d.viaje.horas_base)} h · {numero(d.viaje.longitud_km, "km")} km
      </p>
      <p>
        Estimación condicional · {d.viaje.fuente} · <Rotulo tipo="SUPUESTO" />.{" "}
        {d.viaje.procedencia_longitud}. {d.viaje.error}
      </p>
      <p>
        Ventana efectiva: {fecha(d.ventana_efectiva.desde)} a {fecha(d.ventana_efectiva.hasta)} (fin
        exclusivo).
      </p>
      <TablaDatos titulo="Viaje de referencia por tramo" filas={d.viaje.por_tramo} sha256={sobre.sha256}
        esquema={sobre.esquema} ruta="viaje.por_tramo[]" />
      <TablaDatos titulo="Alertas de rutas" filas={d.alertas_rutas} sha256={sobre.sha256}
        esquema={sobre.esquema} ruta="alertas_rutas[]" />
      <TablaDatos titulo="Alertas de tramos" filas={d.alertas_tramos} sha256={sobre.sha256}
        esquema={sobre.esquema} ruta="alertas_tramos[]" />
      {d.alertas_tramos.length ? (
        <ul>
          {d.alertas_tramos.map((t) => (
            <li key={t.id_tramo}>
              {t.id_tramo}: índice {numero(t.indice, "fraccion")} adimensional · medición histórica
              · n {numero(t.n_episodios)}
              {t.n_insuficiente ? " · n insuficiente" : ""}
            </li>
          ))}
        </ul>
      ) : (
        <p>Sin alertas sobre el umbral seleccionado. Esto no garantiza ruta libre.</p>
      )}
      <Procedencia sobre={sobre} />

    </>
  );
}
export default function Pantalla({
  seleccion = {},
  onSeleccion = () => {},
}: {
  seleccion?: Seleccion;
  onSeleccion?: (q: Seleccion) => void;
}) {
  const q = seleccion;
  const setQ = onSeleccion;
  const r = useConsulta(
    async (s) => {
      const c = await api.corredor(q, s);
      const g = await api.geometria({ uso: "mapa", sha256_catalogo: c.sha256_catalogo }, s);
      return { c, g };
    },
    [q],
  );
  return (
    <>
      <Captions claves={["buffer", "perfil", "viaje", "indice"]} />
      <FormularioSeleccion seleccion={q} aplicar={setQ} />
      {r.data ? <VistaCorredor sobre={r.data.c} geometria={r.data.g} /> : <EstadoCarga {...r} />}
    </>
  );
}

export function Leyenda() {
  return (
    <ul className="leyenda" aria-label="Leyenda del índice histórico de 0 a 1">
      {[
        ["#2BB5A0", "Ruta libre"],
        ["#F2B705", "Cinta vial"],
        ["#D64933", "Cierre"],
        ["#9AA7A0", "n insuficiente"],
      ].map(([tono, texto]) => (
        <li key={texto}>
          <span className="muestra" style={{ background: tono }} />
          {texto}
        </li>
      ))}
    </ul>
  );
}
export function escalaPerfil(perfil: Perfil[]) {
  return Math.max(0, ...perfil.map((p) => p.indice ?? 0));
}
export function PerfilSvg({ perfil }: { perfil: Perfil[] }) {
  const maximo = escalaPerfil(perfil);
  const maxKm = Math.max(...perfil.map((p) => p.km_fin), 1);
  return (
    <>
      <h2>Perfil longitudinal</h2>
      <p>Índice adimensional · máximo del perfil: {cifraEje(maximo)}. Distancia en km.</p>
      <div className="grafico-desplazable" tabIndex={0} role="region"
        aria-label="Perfil longitudinal, gráfico desplazable">
        <svg viewBox="0 0 800 220" role="img" aria-label="Índice histórico por kilómetro">
          <title>Perfil con escala al máximo observado</title>
          <path d="M 90 25 V 170 H 780" fill="none" stroke="#1B2A33" />
          <text x="5" y="35">
            {cifraEje(maximo)}
          </text>
          <text x="45" y="175">
            0
          </text>
          {marcas(0, maxKm).map((km) => (
            <text key={km} x={90 + km / maxKm * 680} y="205" textAnchor="middle" fontSize="13">
              {cifraEje(km)}
            </text>
          ))}
          {perfil.map((p) => {
            const alto = maximo ? ((p.indice ?? 0) / maximo) * 130 : 0;
            return (
              <g key={p.id_tramo}>
                <title>{p.id_tramo}{p.critico ? " · crítico" : ""}</title>
                {p.critico && <text x={90 + p.km_inicio / maxKm * 680} y="20" fontSize="12">◆ crítico</text>}
                <rect
                  x={90 + (p.km_inicio / maxKm) * 680}
                  y={170 - alto}
                  width={Math.max(1, ((p.km_fin - p.km_inicio) / maxKm) * 680 - 2)}
                  height={Math.max(2, alto)}
                  fill={color(p.indice, p.n_insuficiente)}
                  stroke="#1B2A33"
                  strokeDasharray={p.n_insuficiente ? "6 4" : undefined}
                />

              </g>
            );
          })}
        </svg>
      </div>
    </>
  );
}

export function MapaCorredor({
  corredor: d,
  geometria,
  selected,
  select,
}: {
  corredor: Corredor;
  geometria: Geometria;
  selected: string;
  select: (id: string) => void;
}) {
  const lineas = useMemo(() => projection(geometria), [geometria]);
  const first = lineas[0]?.points[0];
  const last = lineas.at(-1)?.points.at(-1);
  return (
    <svg
      viewBox="0 0 800 360"
      role="group"
      aria-label="Mapa esquemático del corredor por índice de riesgo"
    >
      <title>Santa Cruz – Cochabamba, extremos aproximados</title>
      <desc>Ver métricas por tramo en la tabla. Gris significa n insuficiente.</desc>
      {lineas.map((l) => {
        const p = d.perfil.find((p) => p.id_tramo === l.id);
        return (
          <g key={l.id}>
            <polyline
              points={l.points.map((p) => p.join(",")).join(" ")}
              fill="none"
              stroke="#1B2A33"
              strokeWidth={selected === l.id ? 14 : 10}
              strokeDasharray={p?.n_insuficiente ? "12 6" : undefined}
              aria-hidden="true"
            />
            <polyline
              points={l.points.map((p) => p.join(",")).join(" ")}
              fill="none"
              stroke={color(p?.indice ?? null, p?.n_insuficiente ?? true)}
              strokeWidth={selected === l.id ? 10 : 6}
              strokeDasharray={p?.n_insuficiente ? "12 6" : undefined}
              role="button"
              tabIndex={0}
              aria-label={`Seleccionar ${l.nombre}`}
              aria-pressed={selected === l.id}
              onClick={() => select(l.id)}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  select(l.id);
                }
              }}
            />
          </g>
        );
      })}
      {[first, last].map(
        (p, i) =>
          p && (
            <g key={i}>
              <circle cx={p[0]} cy={p[1]} r="6" fill="#1B2A33" />
              <text x={p[0] > 400 ? p[0] - 12 : p[0] + 12} y={p[1] > 180 ? p[1] - 30 : p[1] + 30}
                stroke="#EEF1EC" strokeWidth="5" paintOrder="stroke" textAnchor={p[0] > 400 ? "end" : "start"}>
                {i ? "Cochabamba" : "Santa Cruz"}
              </text>
            </g>
          ),
      )}
    </svg>
  );
}

export function TablaTramos({
  perfil,
  selected,
  select,
}: {
  perfil: Perfil[];
  selected: string;
  select: (id: string) => void;
}) {
  return (
    <div className="tabla" tabIndex={0} role="region"
        aria-label="Métricas por tramo, tabla desplazable">
      <table>
        <caption>Métricas por tramo · medición histórica; km: estimación condicional UTM</caption>
        <thead>
          <tr>
            {[
              "Tramo",
              "Muestra",
              "Inicio / fin (km)",
              etiquetaColumna("n_episodios"),
              etiquetaColumna("fraccion_dias_bloqueados"),
              etiquetaColumna("p90_dias"),
              etiquetaColumna("indice"),
            ].map((t) => (
              <th scope="col" key={t}>
                {t}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {perfil.map((p) => (
            <tr key={p.id_tramo} aria-selected={selected === p.id_tramo}>
              <th scope="row">
                <button className="seleccion-tramo" onClick={() => select(p.id_tramo)}>
                  {p.id_tramo}
                </button>
                {p.critico && <strong> · ◆ crítico</strong>}
              </th>
              <td>{p.n_insuficiente ? "n insuficiente" : "n suficiente"}</td>
              <td>
                {numero(p.km_inicio, "km")} / {numero(p.km_fin, "km")}
              </td>
              <td>{numero(p.n_episodios)}</td>
              <td>{valorColumna("fraccion_dias_bloqueados", p.fraccion_dias_bloqueados)}</td>
              <td>{numero(p.p90_dias)}</td>
              <td>{numero(p.indice, "fraccion")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function FormularioSeleccion({
  seleccion: q,
  aplicar,
}: {
  seleccion: Seleccion;
  aplicar: (q: Seleccion) => void;
}) {
  return (
    <form
      className="controles"
      onSubmit={(e) => {
        e.preventDefault();
        const f = new FormData(e.currentTarget);
        aplicar({
          desde: `${f.get("desde")}T00:00:00-04:00`,
          hasta: f.get("hasta") ? `${f.get("hasta")}T00:00:00-04:00` : null,
          incluir_d: f.has("d"),
          buffer_m: Number(f.get("buffer")),
          umbral: Number(f.get("umbral")),
        });
      }}
    >
      <label>
        Desde
        <input
          name="desde"
          type="date"
          min="1900-01-01"
          max="2100-01-01"
          defaultValue={q.desde?.slice(0, 10) ?? "2021-01-01"}
          required
        />
      </label>
      <label>
        Hasta exclusivo
        <input name="hasta" type="date" defaultValue={q.hasta?.slice(0, 10)} />
      </label>
      <label>
        Buffer (m)
        <input
          name="buffer"
          type="number"
          min="10"
          max="10000"
          defaultValue={q.buffer_m ?? 1000}
          required
        />
      </label>
      <label>
        Umbral (adimensional)
        <input
          name="umbral"
          type="number"
          min="0"
          max="1"
          step="any"
          defaultValue={q.umbral ?? 0.3}
          required
        />
      </label>
      <label className="checkbox">
        <input name="d" type="checkbox" defaultChecked={q.incluir_d} /> Incluir episodios de clase d
      </label>
      <button>Aplicar selección</button>
    </form>
  );
}

function BarrasMensuales({ filas }: { filas: Corredor["estacionalidad"] }) {
  return <>{(["fraccion_dias_expuestos", "n"] as const).map((campo) => {
    const titulo = campo === "n" ? "Episodios por mes (conteo)" : "Fracción de días expuestos por mes";
    const max = Math.max(1e-9, ...filas.map((f) => f[campo] ?? 0));
    return <figure className="estacionalidad-panel" key={campo}><figcaption>{titulo} · medición histórica</figcaption>
      <div className="grafico-desplazable" tabIndex={0} role="region" aria-label={titulo}>
        <svg viewBox="0 0 800 240" role="img" aria-label={titulo}>
          <title>{titulo}. Alternativa en la tabla de estacionalidad.</title>
          {filas.map((f, i) => {
            const valor = f[campo], alto = (valor ?? 0) / max * 150;
            const x = 40 + i * 62;
            return <g key={f.mes}>
              <rect x={x} y={190 - alto} width="40" height={alto} fill="#1B2A33" />
              <text x={x + 20} y={180 - alto} textAnchor="middle" fontSize="12">{numero(valor)}</text>
              <text x={x + 20} y="215" textAnchor="middle" fontSize="12">{f.mes}</text>
            </g>;
          })}
        </svg>
      </div>
    </figure>;
  })}</>;
}
