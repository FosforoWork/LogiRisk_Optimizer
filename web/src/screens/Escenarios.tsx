import { DescargarCsv } from "../components/DescargarCsv";
import { CifraAnimada, Movimiento } from "../components/Movimiento";
import { Captions } from "../components/Captions";
import { useEffect, useRef, useState } from "react";
import { api, ErrorLogiRisk } from "../api/client";
import type {
  Escenario,
  Parametros,
  Params,
  Simulacion,
  Sobre,
  Resumen,
  Pagina,
  Replica,
  Seleccion,
  SolicitudSimulacion,
} from "../api/types";
import { Rotulo } from "../components/Rotulo";
import {
  EstadoCarga,
  mensaje,
  Procedencia,
  useAvisos,
  useConsulta,
} from "../components/Data";
import {
  etiquetaColumna, cifraEje, etiqueta, marcas, nombresEscenario, fecha, histograma, numero, valorColumna, validar,
} from "../presentation";
export function Resumenes({ escenarios }: { escenarios: Record<string, Resumen> }) {
  return (
    <div className="tabla" tabIndex={0} role="region"
        aria-label="Comparación de escenarios, tabla desplazable">
      <Movimiento cambio={JSON.stringify(escenarios)} destello />
      <table>
        <caption>
          Estimación condicional · pérdidas bajo supuestos, nunca pérdidas observadas
        </caption>
        <thead>
          <tr>
            {[
              "Escenario",
              etiquetaColumna("costo_esperado_usd"),
              etiquetaColumna("costo_p95_usd"),
              etiquetaColumna("probabilidad_quiebre"),
              "Quiebre P50 / P95 (día)",
              etiquetaColumna("stock_seguridad_recomendado_t"),
            ].map((t) => (
              <th scope="col" key={t}>
                {t}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {Object.entries(escenarios).map(([id, r]) => (
            <tr key={id}>
              <th scope="row">
                {id}: {id === "1" ? "Base" : id === "2" ? "Histórico" : "Mitigación"}
              </th>
              <td><CifraAnimada valor={r.costo_esperado_usd} /></td>
              <td>{numero(r.costo_p95_usd)}</td>
              <td>{valorColumna("probabilidad_quiebre", r.probabilidad_quiebre)}</td>
              <td>
                {numero(r.dias_quiebre_p50)} / {numero(r.dias_quiebre_p95)}
              </td>
              <td>{numero(r.stock_seguridad_recomendado_t, "t")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export function Distribucion({ sobre }: { sobre: Sobre<Pagina<Replica>> }) {
  const bins = histograma(sobre.datos.filas.map((r) => r.costo_usd)),
    max = Math.max(...bins.map((b) => b.n), 1);
  return (
    <>
      <h2>Distribución de réplicas</h2>
      <p>
        Estimación condicional · n: {numero(sobre.datos.filas.length)}; total{" "}
        {numero(sobre.datos.total)} réplicas de la población completa.
      </p>
      <div className="grafico-desplazable" tabIndex={0} role="region"
        aria-label="Distribución de costos, gráfico desplazable">
        <svg
          viewBox="0 0 800 220"
          role="img"
          aria-label="Histograma de costos en USD de todas las réplicas"
        >
          <title>Costo USD, estimación condicional; frecuencia en conteo</title>
          {bins.length > 0 && marcas(bins[0]!.desde, bins.at(-1)!.hasta).map((v, i, ticks) => (
            <text key={v} x={30 + i / Math.max(1, ticks.length - 1) * 730} y="205"
              textAnchor="middle" fontSize="13">{cifraEje(v)}</text>
          ))}
          {bins.map((b, i) => (
            <g key={i}>
              <rect
                x={30 + i * 73}
                y={180 - (b.n / max) * 150}
                width="65"
                height={(b.n / max) * 150}
                fill="#2BB5A0"
              />

            </g>
          ))}
        </svg>
      </div>
      <details>
        <summary>Tabla alternativa del histograma</summary>
        <table>
          <caption>Intervalos USD · estimación condicional</caption>
          <thead>
            <tr>
              <th scope="col">Desde / hasta (USD)</th>
              <th scope="col">Réplicas (conteo)</th>
            </tr>
          </thead>
          <tbody>
          {bins.map((b, i) => (
              <tr key={i}>
                <th scope="row">
                  {numero(b.desde)} / {numero(b.hasta)}
                </th>
                <td>{numero(b.n)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </>
  );
}
function Replicas({ id }: { id: string }) {
  const [esc, setEsc] = useState<Escenario>("2");
  const [progreso, setProgreso] = useState("");
  const r = useConsulta((signal) => api.todasReplicas(id, esc, signal, (texto) => {
    if (!signal.aborted) setProgreso(texto);
  }), [id, esc]);
  return (
    <>
      <label>
        Escenario de distribución
        <select
          value={esc}
          onChange={(e) => {
            setEsc(e.target.value as Escenario);

          }}
        >
          {["1", "2", "3"].map((i) => (
            <option key={i} value={i}>{nombresEscenario[i]}</option>
          ))}
        </select>
      </label>
      <p role="status">{progreso}</p>
      {r.data ? (
        <>
          <Distribucion sobre={r.data} />
          <DescargarCsv tabla="replicas" filas={r.data.datos.filas} sha256={r.data.sha256 ?? undefined}
            descripcion="Réplicas del escenario elegido" nota="estimación condicional, SUPUESTO" />

        </>
      ) : (
        <EstadoCarga {...r} />
      )}
    </>
  );
}
export function VistaEscenarios({ sobre, n }: { sobre: Sobre<Simulacion>; n: number }) {
  return (
    <>
      <Rotulo tipo="SUPUESTO" />
      <p>Estimación condicional · n = {numero(n)} réplicas por escenario.</p>
      <Resumenes escenarios={sobre.datos.escenarios} />
      <DescargarCsv tabla="comparacion" sha256={sobre.sha256 ?? undefined}
        filas={Object.entries(sobre.datos.escenarios).map(([escenario, r]) => ({ escenario, ...r }))}
        descripcion="Comparación de escenarios" nota="estimación condicional, SUPUESTO" />
      {sobre.datos.comparacion && <DescargarCsv tabla="comparacion-pareada"
        filas={[sobre.datos.comparacion]} sha256={sobre.sha256 ?? undefined}
        descripcion="Comparación pareada" nota="estimación condicional, SUPUESTO" />}
      {sobre.datos.comparacion && (
        <>
          <h2>Comparación pareada</h2>
          <p>
            Estimación condicional, USD; mismos bloques y semilla. Ahorro no garantizado. El riesgo
            residual puede ser negativo.
          </p>
          <dl>
            {Object.entries(sobre.datos.comparacion).map(([k, v]) => (
              <div key={k}>
                <dt>{etiqueta(k)}</dt>
                <dd>{numero(v)} USD · estimación condicional</dd>
              </div>
            ))}
          </dl>
        </>
      )}
      {!sobre.datos.resultado_id && (
        <p>Sin días bloqueados; cambia la ventana para simular otra selección.</p>
      )}
      <Procedencia sobre={sobre} />
    </>
  );
}
export function Formulario({
  sobre,
  onSimular,
  params = {},
  onAplicar = () => {},
  busy,
}: {
  sobre: Sobre<Parametros>;
  params?: Partial<Params>;
  onAplicar?: (p: Partial<Params>) => void;
  onSimular: (
    p: Partial<Params>,
    controles: { n_replicas: number; longitud_bloque: number; dias_replay: number; seed: number },
  ) => void;
  busy: boolean;
}) {
  const [errores, setErrores] = useState<string[]>([]);
  return (
    <>
      <p>
        Todos los parámetros de empresa son sintéticos. Estimación
        condicional; no son pérdidas observadas.
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget),
            params: Partial<Params> = {};
          for (const p of sobre.datos.parametros)
            Object.assign(params, {
              [p.nombre]: p.json === "boolean" ? f.has(p.nombre) : Number(f.get(p.nombre)),
            });
          const errors = validar(params, sobre.datos.parametros);
          setErrores(errors);
          if (!errors.length) {
            onAplicar(params);
            if ((e.nativeEvent as SubmitEvent).submitter?.getAttribute("value") === "aplicar") return;
            onSimular(params, {
              n_replicas: Number(f.get("n_replicas")),
              longitud_bloque: Number(f.get("longitud_bloque")),
              dias_replay: Number(f.get("dias_replay")),
              seed: Number(f.get("seed")),
            });
          }
        }}
      >
        <fieldset disabled={busy}>
          <legend>Empresa · SUPUESTO · estimación condicional</legend>
          <div className="controles">
            {sobre.datos.parametros.map((p) => (
              <label key={p.nombre} className={p.json === "boolean" ? "checkbox" : undefined}>
                {etiqueta(p.nombre)}
                <small>Aplicado: {typeof (params[p.nombre] ?? p.default) === "boolean"
                    ? (params[p.nombre] ?? p.default) ? "Sí" : "No"
                    : numero(Number(params[p.nombre] ?? p.default))} ·
                  {params[p.nombre] === undefined ? " valor predeterminado de la API" : " empresa, SUPUESTO"}</small>
                {p.json === "boolean" ? (
                  <input type="checkbox" name={p.nombre} defaultChecked={(params[p.nombre] ?? p.default) === true} />
                ) : (
                  <>
                    <input
                      type="number"
                      name={p.nombre}
                      defaultValue={Number(params[p.nombre] ?? p.default)}
                      min={p.minimo ?? undefined}
                      max={p.maximo_transporte ?? p.maximo ?? undefined}
                      step={p.json === "integer" ? 1 : "any"}
                      required
                    />
                    <small>
                      {p.minimo ?? "sin límite"} a{" "}
                      {p.maximo_transporte ?? p.maximo ?? "sin límite"}
                    </small>
                  </>
                )}
              </label>
            ))}
          </div>
          <div className="controles">
            {[
              { k: "n_replicas", t: "Réplicas (conteo)", v: 1000, max: 20000 },
              { k: "longitud_bloque", t: "Bloque (día)", v: 14, max: 100000 },
              { k: "dias_replay", t: "Replay (día)", v: 90, max: 100000 },
              { k: "seed", t: "Semilla (identificador)", v: 0, max: 4294967295 },
            ].map((c) => (
              <label key={c.k}>
                {c.t}
                <input
                  type="number"
                  name={c.k}
                  min={c.k === "seed" ? 0 : 1}
                  max={c.max}
                  defaultValue={c.v}
                  step="1"
                  required
                />
              </label>
            ))}
          </div>
          <button value="aplicar" disabled={busy}>Aplicar parámetros</button>
          <button disabled={busy}>{busy ? "Simulando…" : "Simular"}</button>
        </fieldset>
        <ul role="alert">
          {errores.map((e) => (
            <li key={e}>{e}</li>
          ))}
        </ul>
      </form>
    </>
  );
}
export function solicitudSimulacion(
  seleccion: Seleccion,
  sha256: string,
  params: Partial<Params>,
  controles: Omit<SolicitudSimulacion, keyof Seleccion | "params">,
) {
  return { ...seleccion, ...controles, sha256, params };
}
export default function Pantalla({
  onResultado,
  params = {},
  onAplicar = () => {},
  seleccion = {},
}: {
  onResultado: (id: string | null) => void;
  params?: Partial<Params>;
  onAplicar?: (p: Partial<Params>) => void;
  seleccion?: Seleccion;
}) {
  const r = useConsulta((s) => api.parametros(s), []);
  const [resultado, setResultado] = useState<Sobre<Simulacion> | null>(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [n, setN] = useState(1000);
  const [avisosError, setAvisosError] = useState<string[]>([]);
  useAvisos(avisosError);
  const encabezado = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (!resultado) return;
    encabezado.current?.focus({ preventScroll: true });
    encabezado.current?.scrollIntoView?.({
      behavior: window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
    });
  }, [resultado]);
  const control = useRef<AbortController | null>(null);
  useEffect(() => () => control.current?.abort(), []);
  async function simular(
    params: Partial<Params>,
    controles: { n_replicas: number; longitud_bloque: number; dias_replay: number; seed: number },
  ) {
    control.current?.abort();
    const c = new AbortController();
    control.current = c;
    setBusy(true);
    setError("");
    setAvisosError([]);
    onResultado(null);
    try {
      const estado = await api.estado(c.signal);
      if (!estado.sha256) throw new ErrorLogiRisk("SNAPSHOT_AUSENTE", "Sin snapshot", 404);
      const res = await api.simular(
        solicitudSimulacion(seleccion, estado.sha256, params, controles),
        c.signal,
      );
      if (!c.signal.aborted) {
        setResultado(res);
        setN(controles.n_replicas);
        onResultado(res.datos.resultado_id);
      }
    } catch (e) {
      if (!c.signal.aborted) {
        setError(mensaje(e));
        setAvisosError(e instanceof ErrorLogiRisk ? (e.sobre?.advertencias ?? []) : []);
      }
    } finally {
      if (!c.signal.aborted) setBusy(false);
    }
  }
  return (
    <>
      <p>
        Selección aplicada en Corredor: desde{" "}
        {fecha(seleccion.desde ?? "2021-01-01T00:00:00-04:00")} hasta{" "}
        {seleccion.hasta ? fecha(seleccion.hasta) : "fin de cobertura"} (fin exclusivo). Clase d:{" "}
        {seleccion.incluir_d ? "incluida" : "excluida"}; buffer {seleccion.buffer_m ?? 1000} m;{" "}
        umbral {numero(seleccion.umbral ?? 0.3)}. La API recorta a cobertura disponible.
      </p>
      <Captions claves={["comparacion"]} />
      {r.data ? (
        <Formulario sobre={r.data} busy={busy} params={params} onAplicar={onAplicar}
          onSimular={(p, c) => void simular(p, c)} />
      ) : (
        <EstadoCarga {...r} />
      )}
      <p role="alert">{error}</p>
      {resultado && (
        <>
          <h2 ref={encabezado} tabIndex={-1}>Resultados de simulación</h2>
          <p role="status">Simulación terminada. Resultados disponibles.</p>
          <p>Resultados de la última simulación; aplicar parámetros no los recalcula.</p>
          <VistaEscenarios sobre={resultado} n={n} />
          {resultado.datos.resultado_id && <Replicas id={resultado.datos.resultado_id} />}
        </>
      )}
    </>
  );
}
