import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { Episodio } from "../api/types";
import { mensajeError } from "./datos";
export function useActivos(sha: string, t: string, incluirD = false) {
  const [activos, setActivos] = useState<Episodio[]>([]),
    [estadoActivos, setEstadoActivos] = useState("Consultando episodios activos…");
  const [horaActivos, setHoraActivos] = useState(""),
    [avisosActivos, setAvisosActivos] = useState<string[]>([]);
  useEffect(() => {
    const c = new AbortController();
    setAvisosActivos([]);
    setActivos([]);
    setEstadoActivos("Consultando episodios activos del instante elegido…");
    const timer = setTimeout(() => {
      void (async () => {
        const filas: Episodio[] = [],
          avisos: string[] = [];
        let hayMas = true;
        while (hayMas) {
          const r = await api.activos(
            { t, incluir_d: incluirD, sha256: sha, limit: 1000, offset: filas.length },
            c.signal,
          );
          if (r.sha256 !== sha)
            throw new Error("Cambió el snapshot. Pulsa Consultar de nuevo.");
          filas.push(...r.datos.filas);
          avisos.push(...r.advertencias);
          hayMas = r.datos.hay_mas;
          if (hayMas && !r.datos.filas.length)
            throw new Error("Página incompleta. Pulsa Consultar de nuevo.");
        }
        if (!c.signal.aborted) {
          setActivos(filas);
          setHoraActivos(t);
          setAvisosActivos([...new Set(avisos)]);
          setEstadoActivos("Consulta de activos del instante elegido completada (medición histórica).");
        }
      })().catch((e) => {
        if (!c.signal.aborted) setEstadoActivos(mensajeError(e));
      });
    }, 250);
    return () => {
      clearTimeout(timer);
      c.abort();
    };
  }, [sha, t, incluirD]);
  return { activos, estadoActivos, horaActivos, avisosActivos };
}
