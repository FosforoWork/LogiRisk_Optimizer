import { humanizar } from "./humanizar";
import type { ReactNode } from "react";
import type { Muestra, Perfil, Tracking } from "../api/tracking";
import { numero, hora } from "./formato";
import { tramoEnKm } from "./geo";
import { Tabla, etiqueta, texto } from "./Tabla";
import type { Sobre } from "../api/types";
export function Registro({ valor }: { valor: unknown }): ReactNode {
  if (valor && typeof valor === "object" && !Array.isArray(valor))
    return <dl>{Object.entries(valor).map(([k, v]) => <div key={k}>
      <dt>{etiqueta(k)}</dt><dd>{texto(v)}</dd></div>)}</dl>;
  return <span>{texto(valor)}</span>;
}
export function Panel({
  corte,
  muestras,
  perfil,
  t,
  seleccionado,
  esquema = {},
  sha,
  transporte = false,
}: {
  corte: Tracking;
  muestras: Muestra[];
  perfil: Perfil[];
  t: string;
  seleccionado: string;
  esquema?: Sobre<unknown>["esquema"];
  sha?: string;
  transporte?: boolean;
}) {
  const m = muestras.find((p) => p.id_camion === seleccionado);
  const tramo = m && tramoEnKm(perfil, m.distancia_m / 1000);
  const metrica = perfil.find((p) => p.id_tramo === tramo?.id_tramo);
  const alertas = corte.alertas;
  if (transporte) return <section aria-label="Lectura del momento">
    <h2>Lectura del momento</h2>
    <h3>Transporte · simulado · {hora(t)}</h3>
    {m ? <p>{seleccionado} · {texto(m.estado)} · recorrido {texto(m.ruta_utilizada ?? "principal")} · espera {numero(m.espera_h, "h")} · costo acumulado {numero(m.costo_acumulado_usd, "USD")} · distancia recorrida {numero((m.distancia_recorrida_m ?? m.distancia_m) / 1000, "km")}</p>
      : <p>Camión aún no despachado.</p>}
    <p>Las posiciones siguientes pertenecen al corte indicado; el frame muestra la trayectoria calculada del mismo viaje.</p>
    <Tabla titulo="Últimas posiciones de la flota" filas={corte.posiciones} ruta="posiciones"
      esquema={esquema} sha={sha} seleccionado={seleccionado} nota="SIMULADO" />
  </section>;
  return (
    <section aria-label="Lectura del momento">
      <h2>Lectura del momento</h2>
      <h3>Viaje fijo · simulado · {hora(t)}</h3>
      {m ? (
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
      )}
      <p>
        Índice de riesgo (medición histórica): {numero(metrica?.indice)} · n{" "}
        {numero(metrica?.n_episodios)} episodios ·{" "}
        {metrica?.n_insuficiente
          ? "n insuficiente: sin índice fiable, gris"
          : "ver muestra y ventana histórica"}
        . Cero no garantiza seguridad.
      </p>
      <section aria-label="Corte de la API">
        <h3>Corte independiente · {hora(corte.t)}</h3>
        <p>Las alertas y decisiones pertenecen al corte, no al frame animado. No se extrapolan durante la animación.</p>
        <Tabla titulo="Últimas posiciones de la flota" filas={corte.posiciones} ruta="posiciones"
          esquema={esquema} sha={sha} seleccionado={seleccionado} nota="SIMULADO" />
        <p>Episodios activos del corte (medición histórica): {corte.activos.length}.</p>
        {!corte.activos.length && <p>Sin episodios activos en la hora de referencia; no se inventan alertas.</p>}
        {!!corte.activos.length && !alertas.length && <p>
          Sin exposición coincidente en la trayectoria restante; hay episodios activos en otras posiciones.</p>}
        <h3>Alertas SIMULADO: exposición coincidente, no causalidad ni bloqueo confirmado</h3>
        <Tabla titulo="Alertas por camión" filas={alertas.map(({ filas_origen: _filas, ...a }) => a)}
          ruta="alertas" esquema={esquema} sha={sha} seleccionado={seleccionado} nota="SIMULADO" />
        <p>SESGO: solo cerrados: sesgo de censura hacia duraciones cortas, sin extrapolar soporte.</p>
        {alertas.map((a, i) => <section key={i}><h4>Trazabilidad · camión {a.id_camion}; episodio {a.id_episodio}</h4>
          <Registro valor={a.filas_origen} /></section>)}
        <h3>Apoyo a decisión · estimación condicional · SUPUESTO; no es una decisión automática</h3>
        <Tabla titulo="Decisiones y punto de decisión" filas={corte.recomendaciones.map((r) => ({
          id_camion: r.id_camion, id_episodio: r.id_episodio, origen_alternativa: r.origen_alternativa,
          ...r.punto_decision,
        }))} ruta="recomendaciones" esquema={esquema} sha={sha} seleccionado={seleccionado}
          nota="estimación condicional, SUPUESTO" />
        {corte.recomendaciones.map((r, i) => <article key={i}
          className={r.id_camion === seleccionado ? "tracking-elegido" : ""}>
          <h4>Camión {r.id_camion}; episodio {r.id_episodio}: {humanizar(r.recomendacion ?? "")}</h4>
          <p>{humanizar(r.motivo ?? "")}</p><p>{humanizar(r.detalle_alternativa ?? "")}</p><p>{humanizar(r.advertencia ?? "")}</p>
          {!r.alternativa_elegida && <p>sin alternativa en catálogo; no se sugiere desvío</p>}
          {r.errores_exclusion.map((e, j) => <p key={j}>{humanizar(e ?? "")}</p>)}
          {r.supuestos.map((e, j) => <p key={j}>{humanizar(e ?? "")}</p>)}
          <Registro valor={{ fuente_R: r.fuente_R, residual: r.residual,
            decision_sensible_a_R: r.decision_sensible_a_R, datos_alternativa: r.datos_alternativa,
            alternativa_elegida: r.alternativa_elegida, distancia_exclusion_m: r.distancia_exclusion_m }} />
          <Tabla titulo={`Términos · ${r.id_camion} · episodio ${r.id_episodio}`} filas={[
            { referencia: "media / respaldo", ...r.terminos },
            { referencia: "P90 / respaldo", ...r.terminos_p90 },
          ]} ruta="recomendaciones.terminos" esquema={esquema} sha={sha} nota="estimación condicional, SUPUESTO" />
          <Tabla titulo={`Sensibilidad · ${r.id_camion} · episodio ${r.id_episodio}`} filas={r.sensibilidad}
            ruta="recomendaciones.sensibilidad" esquema={esquema} sha={sha} nota="estimación condicional, SUPUESTO" />
        </article>)}
        {!corte.recomendaciones.length && <p>Sin recomendación para este corte. No se inventa una alternativa.</p>}
      </section>
    </section>
  );
}
