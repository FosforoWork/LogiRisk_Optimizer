import { lazy, Suspense, useEffect, useRef, useState, type ReactNode } from "react";
import { api, ErrorLogiRisk } from "./api/client";
import type { Actualizacion, Estado, Params, Seleccion, Sobre } from "./api/types";
import { fecha } from "./presentation";
import { AvisosPantalla, mensaje, useAvisos } from "./components/Data";
import { AvisoFijo } from "./components/Rotulo";

export const secciones = [
  "Corredor",
  "Escenarios",
  "Replay",
  "Trazas",
  "Tracking",
  "Metodología",
] as const;
type Seccion = (typeof secciones)[number];
const hashes: Record<Seccion, string> = {
  Corredor: "corredor",
  Escenarios: "escenarios",
  Replay: "replay",
  Trazas: "trazas",
  Tracking: "tracking",
  Metodología: "metodologia",
};
export function leerHash(hash: string, actual: Seccion = "Corredor"): Seccion {
  return secciones.find((s) => `#/${hashes[s]}` === hash) ?? actual;
}
export function saltarAlContenido(evento: { preventDefault: () => void }) {
  evento.preventDefault();
  document.getElementById("contenido")?.focus();
}
function AvisosEstado({ textos }: { textos: string[] }) {
  useAvisos(textos);
  return null;
}
export function textoActualizacion(datos: Actualizacion) {
  return `Datos: ${datos.estado}. Snapshot anterior ${
    datos.snapshot_conservado ? "conservado" : "no conservado"
  }.`;
}
const Corredor = lazy(() => import("./screens/Corredor"));
const Escenarios = lazy(() => import("./screens/Escenarios"));
const Replay = lazy(() => import("./screens/Replay"));
const Trazas = lazy(() => import("./screens/Trazas"));
const Metodologia = lazy(() => import("./screens/Metodologia"));
const Tracking3D = lazy(() => import("./tracking/Tracking"));
type Carga = {
  estado: "vacio" | "cargando" | "listo" | "error";
  mensaje: string;
  advertencias?: string[];
};
const inicial: Carga = {
  estado: "vacio",
  mensaje: "Selecciona una sección para consultar los datos locales.",
};
export function Shell({
  seccion,
  estado,
  carga,
  onCargar,
  onActualizar,
  children,
}: {
  seccion: Seccion;
  estado: Sobre<Estado> | null;
  carga: Carga;
  onCargar: () => void;
  onActualizar: () => void;
  children?: ReactNode;
}) {
  return (
    <>
      <a className="saltar" href="#contenido" onClick={saltarAlContenido}>
        Saltar al contenido
      </a>
      <div className="cabecera-fija">
        <header className="barra">
          <div>
            <b>LogiRisk</b>
            <span className="corredor">Santa Cruz – Cochabamba</span>
          </div>
          <span>datos hasta {fecha(estado?.cobertura.hasta ?? null)}</span>
        </header>
        <AvisoFijo />
      </div>
      <div className="estructura">
        <nav aria-label="Secciones principales">
          {secciones.map((s) => (
            <a key={s} href={`#/${hashes[s]}`} aria-current={s === seccion ? "page" : undefined}>
              {s}
            </a>
          ))}
        </nav>
        <main id="contenido" tabIndex={-1}>
          <h1>{seccion}</h1>
          {estado && <details>
            <summary>Estado de los datos</summary>
            <dl>
              <dt>SHA256</dt><dd>{estado.sha256 ?? "Sin dato"}</dd>
              <dt>Tamaño en bytes</dt><dd>{estado.datos.bytes ?? "Sin dato"}</dd>
              <dt>Modificación (Bolivia)</dt><dd>{fecha(estado.datos.modificacion)}</dd>
              <dt>Legible</dt><dd>{estado.datos.legible ? "Sí" : "No"}</dd>
              <dt>Referencia de desvío</dt>
              <dd>{estado.datos.referencia_desvio == null ? "Sin dato"
                : `${(estado.datos.referencia_desvio * 100).toLocaleString("es-BO", { maximumFractionDigits: 2 })} %`}
                {" "}(historia completa, solo clase e; medición histórica). No modifica el prior de 0,12
                automáticamente; no verificada en terreno.</dd>
            </dl>
          </details>}
          <AvisosPantalla key={seccion}>
            {children}
            <AvisosEstado textos={carga.advertencias ?? estado?.advertencias ?? []} />
            <section aria-label={`Estado de ${seccion}`} aria-busy={carga.estado === "cargando"}>
              <p role={carga.estado === "error" ? "alert" : "status"}>{carga.mensaje}</p>
              <div className="acciones">
                <button onClick={onCargar} disabled={carga.estado === "cargando"}>
                  Consultar estado de nuevo
                </button>
                <button
                  onClick={onActualizar}
                  disabled={estado?.datos.solo_lectura || carga.estado === "cargando"}
                >
                  Actualizar datos
                </button>
              </div>
              {estado?.datos.solo_lectura && (
                <p>Snapshot de referencia en solo lectura. Consulta los datos existentes.</p>
              )}
            </section>
          </AvisosPantalla>
        </main>
      </div>
    </>
  );
}
export default function App() {
  const [seccion, setSeccion] = useState<Seccion>(() => leerHash(window.location.hash));
  const [estado, setEstado] = useState<Sobre<Estado> | null>(null);
  const [carga, setCarga] = useState<Carga>(inicial);
  const [revision, setRevision] = useState(0);
  const [resultadoId, setResultadoId] = useState<string | null>(null);
  const [seleccion, setSeleccion] = useState<Seleccion>({});
  const [params, setParams] = useState<Partial<Params>>({});
  const version = useRef<string | null>(null);
  const controlador = useRef<AbortController | null>(null);
  useEffect(() => {
    const cambiar = () => setSeccion((actual) => leerHash(window.location.hash, actual));
    window.addEventListener("hashchange", cambiar);
    return () => window.removeEventListener("hashchange", cambiar);
  }, []);
  async function cargar(_calcular = false, actualizar = false) {
    controlador.current?.abort();
    const controller = new AbortController();
    controlador.current = controller;
    const signal = controller.signal;
    setCarga({
      estado: "cargando",
      mensaje: actualizar ? "Actualizando datos históricos…" : "Consultando la API local…",
    });
    try {
      let actualizacion: Sobre<Actualizacion> | null = null;
      if (actualizar) {
        actualizacion = await api.actualizar(signal);
        setResultadoId(null);
        setRevision((r) => r + 1);
      }
      const e = await api.estado(signal);
      if (signal.aborted) return;
      setEstado(e);
      const sha256 = e.sha256;
      if (version.current !== sha256) setResultadoId(null);
      version.current = sha256;
      if (!signal.aborted)
        setCarga({
          estado: "listo",
          mensaje: actualizacion
            ? textoActualizacion(actualizacion.datos)
            : "Estado local consultado.",
          advertencias: [...e.advertencias, ...(actualizacion?.advertencias ?? [])],
        });
    } catch (error) {
      if (signal.aborted) return;
      if (
        error instanceof ErrorLogiRisk &&
        ["SNAPSHOT_CAMBIO", "RESULTADO_NO_EXISTE", "CATALOGO_CAMBIO"].includes(error.codigo)
      )
        setResultadoId(null);
      setCarga({
        estado: "error",
        mensaje: mensaje(error),
        advertencias: error instanceof ErrorLogiRisk ? error.sobre?.advertencias : [],
      });
    }
  }
  useEffect(() => {
    void cargar();
    return () => controlador.current?.abort();
  }, []);
  return (
    <Shell
      seccion={seccion}
      estado={estado}
      carga={carga}
      onCargar={() => void cargar()}
      onActualizar={() => void cargar(false, true)}
    >
      <Suspense
        fallback={
          <p className="reserva" role="status">
            Cargando pantalla…
          </p>
        }
      >
        <div key={`${seccion}:${revision}`}>
          {seccion === "Corredor" ? (
            <Corredor
              seleccion={seleccion}
              onSeleccion={(q) => {
                setSeleccion(q);
                setResultadoId(null);
              }}
            />
          ) : seccion === "Escenarios" ? (
            <Escenarios seleccion={seleccion} params={params} onAplicar={setParams} onResultado={setResultadoId} />
          ) : seccion === "Replay" ? (
            <Replay id={resultadoId} />
          ) : seccion === "Trazas" ? (
            <Trazas id={resultadoId} />
          ) : seccion === "Metodología" ? (
            <Metodologia />
          ) : (
            <Tracking3D seleccion={seleccion} params={params} />
          )}
        </div>
      </Suspense>
    </Shell>
  );
}
