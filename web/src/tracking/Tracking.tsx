import { etiqueta, texto } from "./Tabla";
import type { ReactNode } from "react";
import { humanizar } from "./humanizar";
import { useReloj } from "./useReloj";
import { useActivos } from "./useActivos";
import { useEffect, useMemo, useState } from "react";
import { cargarDatos, mensajeError, muestrasEnInstante } from "./datos";
import type { ConfiguracionTransporte, Datos } from "./datos";
import { TransporteFormulario } from "./TransporteFormulario";
import { Tabla } from "./Tabla";
import { crearModelo, camionesEscena, barrerasCorredor } from "./modelo";
import { limitar, tramoEnKm } from "./geo";
import { numero, hora } from "./formato";
import { Panel } from "./Panel";
import { Controles } from "./Controles";
import Escena from "./escena/Escena";
import { Avisos } from "./Leyenda";
import { ComposicionViaje } from "./ComposicionViaje";
import { Registro } from "./Panel";
import { Parametros, borradorInicial } from "./Parametros";
import type { Borrador } from "./Parametros";
import type { Seleccion, Params } from "../api/types";
import type { SolicitudCorte } from "../api/tracking";
import "./tracking.css";
export default function Tracking({ seleccion = {}, params }: { seleccion?: Seleccion; params?: Partial<Params> }) {
  const [controles, setControles] = useState<Partial<SolicitudCorte>>({});
  const [borrador, setBorrador] = useState<Borrador>(borradorInicial);
  const [hasta, setHasta] = useState<string | undefined>();
  const [configuracion, setConfiguracion] = useState<ConfiguracionTransporte>();
  const clave = JSON.stringify({ seleccion, params, controles, configuracion });
  const [datos, setDatos] = useState<Datos | null>(null),
    [error, setError] = useState(""),
    [cargando, setCargando] = useState(true);
  useEffect(() => {
    const c = new AbortController();
    setCargando(true);
    setDatos(null);
    setError("");
    void cargarDatos(c.signal, seleccion, params, controles, configuracion)
      .then((d) => {
        if (!c.signal.aborted) {
          setDatos(d);
          setHasta(d.corte.cobertura.hasta ?? undefined);
        }
      })
      .catch((e) => {
        if (!c.signal.aborted) setError(mensajeError(e));
      })
      .finally(() => {
        if (!c.signal.aborted) setCargando(false);
      });
    return () => c.abort();
  }, [clave]);
  const formulario = configuracion ? <p>Se usan los últimos parámetros de flota aplicados. Vuelve al tracking de referencia para cambiar cantidad, velocidad, muestreo o semilla. Stock disponible, residual de respaldo de referencia, persistencia y muestra mínima de referencia no intervienen en transporte. El residual de transporte utiliza un mínimo de 10 episodios; sus respaldos se configuran arriba.</p> : (
    <Parametros hasta={hasta} onAplicar={setControles} borrador={borrador} onBorrador={setBorrador} />
  );
  const hayParams = Object.keys(params ?? {}).length > 0;
  return (
    <div className="tracking">
      <h2>Viaje simulado en el corredor</h2>
      <TransporteFormulario aplicar={setConfiguracion} cargando={cargando} />
      {configuracion && <button type="button" disabled={cargando} onClick={() => setConfiguracion(undefined)}>Volver al tracking de referencia</button>}
      {cargando && (
        <p role="status">Consultando geometría, corte y muestras del viaje en la API local…</p>
      )}
      {error && <p role="alert">{error}</p>}
      {!datos && !cargando && formulario}
      {datos &&
        (datos.muestras.length && datos.geometria.geojson.features.length ? (
          <Viaje key={`${datos.inicio}:${datos.configuracion?.politica ?? "referencia"}`} datos={datos} seleccion={seleccion} params={params} controles={controles}
            formulario={formulario} />
        ) : (
          <div>
            <Avisos advertencias={datos.advertencias} />
            <p>
              Sin posiciones o geometría disponibles. Comprueba el snapshot del servidor y pulsa
              Consultar de nuevo.
            </p>
          </div>
        ))}

      <p>Selección: {Object.keys(seleccion).length ? "de Corredor" : "por defecto"};
        {configuracion ? "costos: supuestos de transporte aplicados" : <>empresa: {hayParams ? "de Escenarios" : "por defecto"}</>}.</p>

    </div>
  );
}
function Viaje({ datos, formulario, seleccion, params, controles }: {
  datos: Datos; formulario: ReactNode; seleccion: Seleccion; params?: Partial<Params>;
  controles: Partial<SolicitudCorte>;
}) {
  const {
    scope,
    progreso,
    reproduciendo,
    velocidad,
    entrada,
    cambiarProgreso,
    reproducir,
    pausar,
    cambiarVelocidad,
  } = useReloj();
  const [seleccionado, setSeleccionado] = useState(datos.muestras[0]?.id_camion ?? ""),
    [episodio, setEpisodio] = useState("");
  const modelo = useMemo(() => crearModelo(datos), [datos]);
  const inicio = +new Date(datos.inicio),
    fin = +new Date(datos.fin);
  const instante = inicio + (fin - inicio) * progreso,
    t = new Date(instante).toISOString();
  const muestras = useMemo(
    () => muestrasEnInstante(datos.muestras, instante),
    [datos, instante],
  );
  const camiones = camionesEscena(modelo, muestras);
  const m = muestras.find((p) => p.id_camion === seleccionado);
  const recomendaciones = datos.corte.datos.recomendaciones.filter(
    (r) => r.id_camion === seleccionado,
  );
  const recomendacion =
    recomendaciones.find((r) => String(r.id_episodio) === episodio) ?? recomendaciones[0];
  const referencia = recomendacion?.alternativa_elegida?.geometria_ref;
  const alternativa = useMemo(
    () =>
      limitar(
        datos.configuracion
          ? datos.muestras.filter((m) => m.id_camion === seleccionado && m.ruta_utilizada && m.ruta_utilizada !== "principal").map((m): [number, number] => [m.lon, m.lat])
          : referencia
            ? (datos.corte.datos.alternativas[referencia]?.geometria.coordinates ?? [])
            : [],
      ).map(modelo.local),
    [datos, referencia, modelo, seleccionado],
  );
  const { activos, estadoActivos, horaActivos, avisosActivos } = useActivos(datos.sha, t, datos.efectivos?.incluir_d);
  const barreras =
    horaActivos === t ? barrerasCorredor(modelo, activos, datos.efectivos?.buffer_m ?? 1000) : [];
  const tramo = m ? tramoEnKm(datos.perfil, m.distancia_m / 1000)?.id_tramo : undefined;
  const descripcion = [
    `km ${numero(m ? m.distancia_m / 1000 : 0)}`,
    `tramo ${tramo ?? "sin despacho"}`,
    hora(t),
  ].join(" · ");
  return (
    <div ref={scope}>
      <ComposicionViaje
        escena={
          <Escena
            modelo={modelo}
            camiones={camiones}
            barreras={barreras}
            alternativa={alternativa}
            seleccionado={seleccionado}
            onSeleccion={setSeleccionado}
            reproduciendo={reproduciendo}
            entrada={entrada}
          />
        }
        controles={
          <Controles
            progreso={progreso}
            reproduciendo={reproduciendo}
            velocidad={velocidad}
            descripcion={descripcion}
            onProgreso={cambiarProgreso}
            onReproducir={reproducir}
            onPausar={pausar}
            onReiniciar={() => cambiarProgreso(0)}
            onVelocidad={cambiarVelocidad}
          />
        }
        lectura={<>
          <details><summary>Parámetros del viaje simulado · {datos.efectivos?.n_camiones} camiones ·{" "}
            {datos.efectivos?.velocidad_kmh} km/h · ruido {datos.efectivos?.ruido_m} m · cada{" "}
            {datos.efectivos?.intervalo_s} s · referencia {hora(datos.corte.datos.t)}</summary>
            {formulario}
          </details>
      <label>
        Camión SIMULADO{" "}
        <select value={seleccionado} onChange={(e) => setSeleccionado(e.target.value)}>
          {[...new Set(datos.muestras.map((m) => m.id_camion))].map((id) => (
            <option key={id}>{id}</option>
          ))}
        </select>
      </label>
      {!datos.configuracion && recomendaciones.length > 0 && (
        <label>
          Alternativa del corte por exposición{" "}
          <select
            value={String(recomendacion?.id_episodio ?? "")}
            onChange={(e) => setEpisodio(e.target.value)}
          >
            {recomendaciones.map((r) => (
              <option key={r.id_episodio} value={r.id_episodio}>
                Episodio {r.id_episodio} · {r.origen_alternativa ?? "sin alternativa"}
              </option>
            ))}
          </select>
        </label>
      )}
      {!datos.configuracion && <p>
        Alternativa elegida por la API en el corte:{" "}
        {recomendacion?.alternativa_elegida?.nombre ?? "sin alternativa"} · NO verificada ·
        origen {recomendacion?.origen_alternativa ?? "sin dato"}.
      </p>}
          <Panel
            corte={datos.corte.datos}
            muestras={muestras}
            perfil={datos.perfil}
            t={t}
            seleccionado={seleccionado}
            esquema={datos.corte.esquema}
            sha={datos.sha}
            transporte={Boolean(datos.configuracion)}
          />
          {datos.configuracion && <section aria-label="Resultados de transporte">
            <h3>Comparación de políticas</h3>
            <p>Mismos viajes, costos y episodios históricos. Un menor costo acumulado con viajes pendientes no implica una mejor política.</p>
            <Tabla titulo="Comparación de políticas" filas={datos.comparacion ?? []} ruta="comparacion" esquema={datos.corte.esquema} sha={datos.sha} nota="estimación condicional" />
            <h3>Supuestos de transporte aplicados</h3><Registro valor={datos.configuracion} />
            <Tabla titulo="Viajes de transporte" filas={datos.viajes ?? []} ruta="viajes" esquema={datos.corte.esquema} sha={datos.sha} seleccionado={seleccionado} nota="SIMULADO" />
            <Tabla titulo="Decisiones de transporte" filas={datos.decisiones ?? []} ruta="decisiones" esquema={datos.corte.esquema} sha={datos.sha} seleccionado={seleccionado} nota="estimación condicional" />
          </section>}
        </>}
      />
      <Avisos advertencias={[...datos.advertencias, ...avisosActivos]} />
      <details><summary>Notas y límites del corte</summary>
      <div role="status" className="tracking-estado">
        <p>{estadoActivos}</p>
        <div style={{ visibility: horaActivos === t ? "visible" : "hidden" }}>
          <p>
            {activos.length} activos en Bolivia, {barreras.length} sobre el corredor.
            El resto no se muestra. Buffer de selección: {datos.efectivos?.buffer_m ?? 1000} m;
            umbral {datos.efectivos?.umbral ?? 0.3}; incluir clase d: {datos.efectivos?.incluir_d ? "sí" : "no"}.
            Proyección local aproximada.
          </p>
        </div>
      </div>
      <p>
        {datos.configuracion ? "Transporte simulado" : "Viaje fijo"} desde {hora(datos.inicio)} hasta {hora(datos.fin)}; salidas escalonadas de 60
        s, velocidad SUPUESTO {datos.efectivos?.velocidad_kmh} km/h, ruido {datos.efectivos?.ruido_m} m,
        cadencia {datos.efectivos?.intervalo_s} s, semilla {datos.efectivos?.seed}. Reproducción
        pausada al abrir. Animación interpolada y remuestreada si supera 12000 muestras;
        tablas del corte completas. Un recorrido completo dura 60 s a 1×.
      </p>
      {!datos.configuracion && datos.metodologia && <section aria-label="Supuestos y límites del tracking">
        <p>{humanizar(datos.metodologia.sesgo_residual)}</p><p>{humanizar(datos.metodologia.regla_desvio)}</p>
        {["tracking", "ui_10", "ui_11", "ui_12", "ui_24"].map((k) =>
          <p key={k}>{humanizar(datos.metodologia?.captions[k] ?? "")}</p>)}
      </section>}
      <p>Referencia efectiva: {hora(datos.corte.datos.t)}; flota y apoyo: controles locales aplicados o por defecto.</p>
      {!datos.configuracion && <p>SUPUESTO: el bloqueo persiste con probabilidad 1 hasta la llegada; R medido en t, no en t+ETA</p>}
      <p>Tracking usa buffer general en alertas, mapa y decisión; buffers efectivos del riesgo histórico:
        los buffers por tramo prevalecen. Simplificación: una polilínea única de tracking.</p>
      <p>Corte retrospectivo: la duración final ya es conocida en el snapshot; el residual mostrado es el
        que se habría estimado en t, sin mirar el futuro. Referencia: solo fin &lt; t. Edad del dato negativa
        = consulta posterior al corte; no reconstruye disponibilidad histórica de reportes.</p>
      </details>
      <section aria-label="Valores efectivos en uso"><h3>Valores efectivos en uso</h3>
        <dl className="tracking-efectivos">{Object.entries(datos.efectivos ?? {})
          .filter(([k]) => k !== "params" && (!datos.configuracion || !["stock_disponible_t", "r_respaldo_d", "p_persistencia", "minimo_n"].includes(k))).map(([k, v]) => <div key={k}>
            <dt>{etiqueta(k)}</dt><dd>{texto(v)} <small>({datos.configuracion && ["transporte", "politica", "inicio", "duracion_s", "escalon_s", "t"].includes(k) ? "transporte aplicado" : k in controles ? "controles locales"
              : k in seleccion ? "de Corredor" : "por defecto"})</small></dd>
          </div>)}</dl>
        {!datos.configuracion && <details><summary>Parámetros de empresa en uso</summary>
          <Registro valor={Object.fromEntries(Object.entries(datos.efectivos?.params ?? {})
            .map(([k, v]) => [k, `${texto(v)} (${params && k in params ? "de Escenarios" : "por defecto"})`]))} />
        </details>}
      </section>
      <details>
        <summary>Procedencia del corte</summary>
        <p>
          Snapshot {datos.sha} · catálogo {datos.corte.sha256_catalogo} · ventana histórica{" "}
          {hora(datos.corte.datos.ventana_efectiva.desde)} –{" "}
          {hora(datos.corte.datos.ventana_efectiva.hasta)}.
        </p>
      </details>
    </div>
  );
}
