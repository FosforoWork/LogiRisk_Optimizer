import { createContext, useContext, useEffect, useId, useState } from "react";
import type { Sobre } from "../api/types";
import { ErrorLogiRisk } from "../api/client";
import { fecha } from "../presentation";
export function Procedencia({ sobre }: { sobre: Sobre<unknown> }) {
  useAvisos(sobre.advertencias);
  if (!sobre.cobertura.desde || !sobre.cobertura.hasta) return null;
  return (
    <footer className="procedencia">
      <p>
        Cobertura: {fecha(sobre.cobertura.desde)} a {fecha(sobre.cobertura.hasta)} · sha256{" "}
        {sobre.sha256?.slice(0, 12) ?? "no aplica"}
        {sobre.sha256_catalogo ? ` · catálogo ${sobre.sha256_catalogo.slice(0, 12)}` : ""}
      </p>
    </footer>
  );
}
const textosError: Record<string, string> = {
  SNAPSHOT_AUSENTE: "Sin snapshot. Pulsa Actualizar datos",
  SNAPSHOT_INVALIDO: "Snapshot ilegible. Actualiza los datos y vuelve a consultar.",
  CATALOGO_INVALIDO: "Catálogo inválido. Genera el catálogo local y vuelve a consultar.",
  RESULTADO_NO_EXISTE: "El resultado expiró. Vuelve a Escenarios y pulsa Simular.",
  SNAPSHOT_CAMBIO: "Cambió el snapshot. Consulta el estado y vuelve a simular.",
  CATALOGO_CAMBIO: "Cambió el catálogo. Consulta el estado y vuelve a simular.",
  SOLO_LECTURA: "Snapshot de referencia en solo lectura; consulta los datos existentes.",
  ACTUALIZACION_EN_CURSO: "Actualización en curso. Espera y consulta el estado.",
  ENTRADA_EXCESIVA: "Presupuesto excedido. Reduce réplicas u horizonte en Escenarios.",
  RESPUESTA_EXCESIVA: "Respuesta excesiva. Reduce el tamaño de página o la selección.",
  VENTANA_INVALIDA: "Ventana inválida o sin cobertura. Revisa Desde y Hasta en Corredor.",
  HISTORIA_INSUFICIENTE: "Historia insuficiente. Reduce bloque y días de replay en Escenarios.",
  PARAMETROS_INVALIDOS: "Parámetros inválidos. Revisa los rangos del formulario de esta pantalla.",
  COMPUTO_OCUPADO: "Cómputo ocupado. Espera y vuelve a intentar.",
  CALCULO_NO_DISPONIBLE: "Cálculo no disponible. Reintenta la consulta de esta pantalla.",
  ACTUALIZACION_FALLIDA: "Sin red o actualización fallida.",
};
export function mensaje(error: unknown) {
  if (error instanceof ErrorLogiRisk) {
    const texto = textosError[error.codigo];
    if (texto) {
      const datos = error.sobre?.datos;
      const conservado =
        datos && typeof datos === "object" && !Array.isArray(datos)
          ? datos.snapshot_conservado
          : undefined;
      return (
        texto +
        (typeof conservado === "boolean"
          ? ` Snapshot anterior ${conservado ? "conservado" : "no disponible"}.`
          : "")
      );
    }
  }
  return "No se pudo consultar la API local. Comprueba el servicio y pulsa Reintentar.";
}
export function deduplicarAvisos(grupos: readonly (readonly string[])[]) {
  return [...new Set(grupos.flat())];
}
const ContextoAvisos = createContext<((id: string, textos: string[] | null) => void) | null>(null);
export function Avisos({ textos }: { textos: string[] }) {
  const unicos = deduplicarAvisos([textos]);
  return unicos.length ? (
    <details open className="avisos-limites">
      <summary>Avisos y límites</summary>
      <ul>
        {unicos.map((texto) => (
          <li key={texto}>{texto.replaceAll("_", " ")}</li>
        ))}
      </ul>
    </details>
  ) : null;
}
export function AvisosPantalla({ children }: { children: React.ReactNode }) {
  const [grupos, setGrupos] = useState<Record<string, string[]>>({});
  const [registrar] = useState(() => (id: string, textos: string[] | null) => {
    setGrupos((previo) => {
      const nuevo = { ...previo };
      if (textos) nuevo[id] = textos;
      else delete nuevo[id];
      return nuevo;
    });
  });
  return (
    <ContextoAvisos.Provider value={registrar}>
      {children}
      <Avisos textos={deduplicarAvisos(Object.values(grupos))} />
    </ContextoAvisos.Provider>
  );
}
export function useAvisos(textos: string[]) {
  const registrar = useContext(ContextoAvisos);
  const id = useId();
  const clave = JSON.stringify(textos);
  useEffect(() => {
    registrar?.(id, JSON.parse(clave));
    return () => registrar?.(id, null);
  }, [registrar, id, clave]);
}
export function useConsulta<T>(cargar: (signal: AbortSignal) => Promise<T>, deps: unknown[]) {
  const [avisos, setAvisos] = useState<string[]>([]);
  useAvisos(avisos);
  const [data, setData] = useState<T | null>(null),
    [error, setError] = useState(""),
    [intento, setIntento] = useState(0);
  useEffect(() => {
    const c = new AbortController();
    setData(null);
    setError("");
    setAvisos([]);
    void cargar(c.signal)
      .then((d) => {
        if (!c.signal.aborted) {
          setData(d);
          setAvisos(avisosRespuesta(d));
        }
      })
      .catch((e) => {
        if (!c.signal.aborted) {
          setError(mensaje(e));
          setAvisos(e instanceof ErrorLogiRisk ? (e.sobre?.advertencias ?? []) : []);
        }
      });
    return () => c.abort();
  }, [...deps, intento]);
  return { data, error, reintentar: () => setIntento((i) => i + 1) };
}
export function EstadoCarga({ error, reintentar }: { error: string; reintentar: () => void }) {
  return (
    <div className="reserva" aria-busy={!error}>
      <p role={error ? "alert" : "status"}>{error || "Consultando datos locales…"}</p>
      {error && <button onClick={reintentar}>Reintentar</button>}
    </div>
  );
}
export function Paginacion({
  offset,
  total,
  hayMas,
  cambiar,
}: {
  offset: number;
  total: number;
  hayMas: boolean;
  cambiar: (n: number) => void;
}) {
  return (
    <div className="acciones">
      <button disabled={!offset} onClick={() => cambiar(Math.max(0, offset - 200))}>
        Anterior
      </button>
      <span>{total ? `Filas desde ${offset + 1} · total ${total}` : "Sin filas"}</span>
      <button disabled={!hayMas} onClick={() => cambiar(offset + 200)}>
        Siguiente
      </button>
    </div>
  );
}

export function avisosRespuesta(respuesta: unknown): string[] {
  if (!respuesta || typeof respuesta !== "object") return [];
  if ("advertencias" in respuesta && Array.isArray(respuesta.advertencias)) {
    return respuesta.advertencias.filter((texto): texto is string => typeof texto === "string");
  }
  // Algunas consultas agrupan sobres (corredor/geometría, replay/trazas).
  return deduplicarAvisos(
    Object.values(respuesta).map((valor) => {
      if (valor && typeof valor === "object" && "advertencias" in valor)
        return avisosRespuesta(valor);
      return [];
    }),
  );
}
