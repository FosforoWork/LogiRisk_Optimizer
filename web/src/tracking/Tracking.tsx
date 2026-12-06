import { useReloj } from "./useReloj";
import { useActivos } from "./useActivos";
import { useEffect, useMemo, useState } from "react";
import { cargarDatos, mensajeError, muestrasEnInstante } from "./datos";
import { TransporteFormulario } from "./TransporteFormulario";
import { Registro } from "./Panel";
import type { ConfiguracionTransporte, Datos } from "./datos";
import { crearModelo, camionesEscena, barrerasCorredor } from "./modelo";
import { limitar, tramoEnKm } from "./geo";
import { numero, hora } from "./formato";
import { Panel } from "./Panel";
import { Controles } from "./Controles";
import Escena from "./escena/Escena";
import { Avisos } from "./Leyenda";
import { ComposicionViaje } from "./ComposicionViaje";
import "./tracking.css";
export default function Tracking() {
  const [datos, setDatos] = useState<Datos | null>(null),
    [error, setError] = useState(""),
    [cargando, setCargando] = useState(true),
    [configuracion, setConfiguracion] = useState<ConfiguracionTransporte>();
  useEffect(() => {
    const c = new AbortController();
    setCargando(true);
    setDatos(null);
    setError("");
    void cargarDatos(c.signal, configuracion)
      .then((d) => {
        if (!c.signal.aborted) setDatos(d);
      })
      .catch((e) => {
        if (!c.signal.aborted) setError(mensajeError(e));
      })
      .finally(() => {
        if (!c.signal.aborted) setCargando(false);
      });
    return () => c.abort();
  }, [configuracion]);
  return (
    <div className="tracking">
      <h2>Viaje simulado en el corredor</h2>
      <TransporteFormulario aplicar={setConfiguracion} cargando={cargando} />
      {cargando && (
        <p role="status">Consultando geometría, corte y muestras del viaje en la API local…</p>
      )}
      {error && <p role="alert">{error}</p>}
      {datos &&
        (datos.muestras.length && datos.geometria.geojson.features.length ? (
          <Viaje key={`${datos.inicio}:${datos.configuracion?.politica ?? "sintetico"}`} datos={datos} />
        ) : (
          <div>
            <Avisos advertencias={datos.advertencias} />
            <p>
              Sin posiciones o geometría disponibles. Comprueba el snapshot del servidor y pulsa
              Consultar de nuevo.
            </p>
          </div>
        ))}
    </div>
  );
}
function Viaje({ datos }: { datos: Datos }) {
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
  const { activos, estadoActivos, horaActivos, avisosActivos } = useActivos(datos.sha, t);
  const barreras =
    horaActivos === t ? barrerasCorredor(modelo, activos) : [];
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
        lectura={
          <Panel
            corte={datos.corte.datos}
            muestras={muestras}
            perfil={datos.perfil}
            t={t}
            seleccionado={seleccionado}
            transporte={Boolean(datos.configuracion)}
          />
        }
      />
      <Avisos advertencias={[...datos.advertencias, ...avisosActivos]} />
      <div role="status" className="tracking-estado">
        <p>{estadoActivos}</p>
        <div style={{ visibility: horaActivos === t ? "visible" : "hidden" }}>
          <p>
            {activos.length} activos en Bolivia, {barreras.length} sobre el corredor.
            El resto no se muestra. Buffer de selección: 1000 m; proyección local aproximada.
          </p>
        </div>
      </div>
      <p>
        {datos.configuracion ? "Transporte simulado" : "Viaje fijo"} desde {hora(datos.inicio)} hasta {hora(datos.fin)}; salidas escalonadas de 60
        s, velocidad SUPUESTO 60 km/h, ruido 0 m, cadencia 120 s, semilla 0. Reproducción
        pausada al abrir. Un recorrido completo dura 60 s a 1×.
      </p>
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
      {datos.configuracion && <details><summary>Viajes y decisiones de transporte</summary>
        <p>Estimación condicional. Los pendientes al cierre no se cuentan como entregados. La comparación entre políticas requiere conservar la misma ventana y costos.</p>
        <h3>Comparación de políticas</h3>
        <p>Mismos viajes, costos y episodios históricos. Un menor costo acumulado con viajes pendientes no implica una mejor política.</p>
        <Registro valor={datos.comparacion ?? []} />
        <h3>Supuestos aplicados</h3><Registro valor={datos.configuracion} />
        <h3>Viajes</h3><Registro valor={datos.viajes ?? []} />
        <h3>Decisiones</h3><Registro valor={datos.decisiones ?? []} />
      </details>}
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
