import type { ReactNode } from "react";
import type { Muestra, Perfil, Tracking } from "../api/tracking";
import { numero, hora } from "./formato";
import { tramoEnKm } from "./geo";
const unidades: Record<string, string> = {
  p_persistencia: "adimensional",
  R_d: "días",
  p_ex: "adimensional",
  p_blq: "adimensional",
  demanda_diaria_t: "t/día",
  demanda_acumulada_t: "t",
  cobertura_stock_t: "t",
  deficit_esperado_t: "t",
  costo_quiebre_usd_por_t: "USD/t",
  costo_extra_alternativa_usd_por_dia: "USD/día",
  quiebre_evitado_usd: "USD",
  costo_desvio_usd: "USD",
  quiebre_evitado_esperado_usd: "USD",
  costo_desvio_esperado_usd: "USD",
  beneficio_neto_usd: "USD",
};
/** Todo el registro es auditable, incluidos retornos tempranos y nuevos campos. Texto plano. */
export function Registro({ valor }: { valor: unknown }): ReactNode {
  if (valor == null) return <span>sin dato</span>;
  if (Array.isArray(valor))
    return valor.length ? (
      <ol>
        {valor.map((v, i) => (
          <li key={i}>
            <Registro valor={v} />
          </li>
        ))}
      </ol>
    ) : (
      <span>sin entradas</span>
    );
  if (typeof valor === "object")
    return (
      <dl>
        {Object.entries(valor).map(([k, v]) => (
          <div key={k}>
            <dt>
              {k}
              {unidades[k] ? ` (${unidades[k]})` : ""}
            </dt>
            <dd>
              <Registro valor={v} />
            </dd>
          </div>
        ))}
      </dl>
    );
  return (
    <span>
      {typeof valor === "number"
        ? new Intl.NumberFormat("es-BO", { maximumSignificantDigits: 17 }).format(valor)
        : typeof valor === "boolean"
          ? valor
            ? "sí"
            : "no"
          : String(valor)}
    </span>
  );
}
export function Panel({
  corte,
  muestras,
  perfil,
  t,
  seleccionado,
  transporte = false,
}: {
  corte: Tracking;
  muestras: Muestra[];
  perfil: Perfil[];
  t: string;
  seleccionado: string;
  transporte?: boolean;
}) {
  const m = muestras.find((p) => p.id_camion === seleccionado);
  const tramo = m && tramoEnKm(perfil, m.distancia_m / 1000);
  const metrica = perfil.find((p) => p.id_tramo === tramo?.id_tramo);
  const alertas = corte.alertas.filter((a) => a.id_camion === seleccionado);
  return (
    <section aria-label="Lectura del momento">
      <h2>Lectura del momento</h2>
      <h3>{transporte ? "Transporte" : "Viaje fijo"} · simulado · {hora(t)}</h3>
      {transporte && !m && <p>Camión aún no despachado.</p>}
      {transporte && m && <p>{m.estado} · recorrido {m.ruta_utilizada ?? "principal"} · espera {numero(m.espera_h, "h")} · costo acumulado {numero(m.costo_acumulado_usd, "USD")} · distancia recorrida {numero((m.distancia_recorrida_m ?? m.distancia_m) / 1000, "km")}</p>}
      {!transporte && (m ? (
        <p>
          {seleccionado} · km {numero(m.distancia_m / 1000)} · tramo{" "}
          {tramo?.id_tramo ?? "sin tramo"} · velocidad SUPUESTO{" "}
          {numero(m.velocidad_kmh, "km/h")}. ETA al destino (estimación condicional, velocidad
          constante):{" "}
          {numero(
            m.velocidad_kmh > 0
              ? (Math.max(0, (perfil.at(-1)?.km_fin ?? 0) - m.distancia_m / 1000) /
                  m.velocidad_kmh) *
                  60
              : null,
            "min",
          )}
          .
        </p>
      ) : (
        <p>Camión aún no despachado. Avanza el control de tiempo o elige otro camión.</p>
      ))}
      {!transporte && <p>
        Índice de riesgo (medición histórica): {numero(metrica?.indice)} · n{" "}
        {numero(metrica?.n_episodios)} episodios ·{" "}
        {metrica?.n_insuficiente
          ? "n insuficiente: sin índice fiable, gris"
          : "ver muestra y ventana histórica"}
        . Cero no garantiza seguridad.
      </p>}
      {!transporte && <details>
        <summary>Corte de la API: alertas, residual y recomendación</summary>
        <h3>Corte independiente · {hora(corte.t)}</h3>
        <p>
          Las alertas, residuales y recomendaciones siguientes pertenecen exclusivamente a este
          corte de la API. Sus posiciones se recalculan con otro origen de viaje: no son alertas
          del frame animado. No se extrapolan decisiones durante la animación.
        </p>
        {corte.posiciones
          .filter((p) => p.id_camion === seleccionado)
          .map((p) => (
            <p key={p.id_camion}>
              Posición del corte SIMULADO: km {numero(p.distancia_m / 1000)} · {p.estado} · edad
              GPS {numero(p.edad_gps_s, "s")} · muestra {hora(p.t)}.
            </p>
          ))}
        <p>
          Episodios activos del corte (medición histórica): {numero(corte.activos.length)}.
          Exposiciones restantes para este camión: {numero(alertas.length)}.
        </p>
        {!alertas.length && (
          <p>Sin exposición restante en el corte; no implica carretera libre.</p>
        )}
        {alertas.map((a) => (
          <article key={a.id_episodio}>
            <h4>exposición coincidente · episodio {a.id_episodio}</h4>
            <p>
              Primer cruce km {numero(a.km_ruta_cruce)} · tramo {a.tramo_primer_cruce} ·
              distancia restante {numero(a.km_al_cruce, "km")} · ETA {numero(a.eta_min, "min")}{" "}
              (simulado). Índice {numero(a.indice)} ·{" "}
              {a.n_insuficiente ? "n insuficiente" : a.severidad} (medición histórica).
            </p>
            <p>
              Edad del dato de bloqueo {numero(a.edad_dato_h, "h")} · {a.edad_dato_declarada} ·
              consulta máxima {a.fecha_consulta_max ? hora(a.fecha_consulta_max) : "sin dato"}.
            </p>
            <p>
              Residual (estimación condicional): {a.residual_estado} · media{" "}
              {numero(a.residual_esperado_d, "días")} · mediana{" "}
              {numero(a.residual_mediana_d, "días")} · P90 {numero(a.residual_p90_d, "días")} ·
              n {numero(a.residual_n)} / cerrados {numero(a.residual_n_cerrados)}. Solo
              cerrados: sesgo de censura hacia duraciones cortas, sin extrapolar soporte.
            </p>
            <details>
              <summary>Filas de origen · medición histórica</summary>
              <Registro valor={a.filas_origen} />
            </details>
          </article>
        ))}
        <h3>Apoyo de desvío · estimación condicional · SUPUESTO</h3>
        <p>
          No ejecuta un desvío. Beneficio neto = p_ex × (1 − p_blq) × quiebre_evitado ×
          p_persistencia − p_ex × costo_desvio. Índice alternativo usado por identidad, sin
          calibración. Todos los términos, media/P90, sensibilidad, fuente de R, procedencia y
          punto de decisión se conservan abajo.
        </p>
        {corte.recomendaciones
          .filter((r) => r.id_camion === seleccionado)
          .map((r) => (
            <article key={r.id_episodio}>
              <h4>{r.recomendacion}</h4>
              <p>{r.motivo}</p>
              <p>
                Alternativa NO verificada · origen {r.origen_alternativa ?? "sin alternativa"}
              </p>
              <Registro valor={r} />
            </article>
          ))}
        {!corte.recomendaciones.some((r) => r.id_camion === seleccionado) && (
          <p>Sin recomendación para este camión en el corte. No se inventa una alternativa.</p>
        )}
      </details>}
    </section>
  );
}
