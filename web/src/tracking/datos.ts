import { api, ErrorLogiRisk } from "../api/client";
import type { Sobre, Tracking, Muestra, Perfil, Geometria, Posiciones, TransporteParams } from "../api/tracking";
export interface ConfiguracionTransporte {
  transporte: TransporteParams;
  politica: "ahorro_estable" | "esperar";
  horizonte_h: number;
}
export interface Datos {
  configuracion?: ConfiguracionTransporte;
  comparacion?: Posiciones["comparacion"];
  viajes?: Record<string, unknown>[];
  decisiones?: Record<string, unknown>[];
  corte: Sobre<Tracking>;
  muestras: Muestra[];
  perfil: Perfil[];
  geometria: Geometria;
  advertencias: string[];
  inicio: string;
  fin: string;
  sha: string;
}
export async function cargarDatos(signal: AbortSignal, configuracion?: ConfiguracionTransporte): Promise<Datos> {
  const estado = await api.estado(signal);
  if (!estado.sha256 || !estado.datos.legible || !estado.cobertura.hasta)
    throw new Error(
      "Sin snapshot legible. Configura un snapshot local en el servidor y pulsa Consultar de nuevo.",
    );
  const sha = estado.sha256;
  const inicioTransporte = configuracion
    ? new Date(+new Date(estado.cobertura.hasta) - configuracion.horizonte_h * 3600000).toISOString()
    : undefined;
  const opciones = configuracion ? {
    transporte: configuracion.transporte, politica: configuracion.politica,
    intervalo_s: 120, inicio: inicioTransporte, duracion_s: configuracion.horizonte_h * 3600, escalon_s: 60,
  } : {};
  const [corte, corredor, geometria] = await Promise.all([
    api.tracking({ sha256: sha, ruido_m: 0, ...opciones, ...(configuracion ? { t: estado.cobertura.hasta } : {}) }, signal),
    api.corredor({ sha256: sha }, signal),
    api.geometria({ uso: "3d", tolerancia_m: 10 }, signal),
  ]);
  if (
    corte.sha256_catalogo !== geometria.sha256_catalogo ||
    corte.sha256_catalogo !== corredor.sha256_catalogo ||
    [corte, corredor, geometria].some((s) => s.sha256 !== sha)
  )
    throw new Error("Cambió el snapshot o catálogo. Pulsa Consultar de nuevo.");
  const muestras: Muestra[] = [];
  const avisos = [
    ...estado.advertencias,
    ...corte.advertencias,
    ...corredor.advertencias,
    ...geometria.advertencias,
  ];
  let pagina: Sobre<Posiciones>;
  do {
    pagina = await api.posiciones(
      {
        sha256: sha,
        inicio: corte.datos.t,
        ...opciones,
        ruido_m: 0,
        intervalo_s: 120,
        limit: 1000,
        offset: muestras.length,
      },
      signal,
    );
    if (pagina.sha256 !== sha || pagina.sha256_catalogo !== corte.sha256_catalogo)
      throw new Error("Cambió el snapshot o catálogo. Pulsa Consultar de nuevo.");
    muestras.push(...pagina.datos.filas);
    avisos.push(...pagina.advertencias);
    if (pagina.datos.hay_mas && !pagina.datos.filas.length)
      throw new Error("Página de posiciones incompleta. Pulsa Consultar de nuevo.");
  } while (pagina.datos.hay_mas);
  muestras.sort((a, b) => +new Date(a.t) - +new Date(b.t));
  return {
    configuracion,
    comparacion: pagina.datos.comparacion,
    viajes: pagina.datos.viajes,
    decisiones: pagina.datos.decisiones,
    corte,
    muestras,
    perfil: corredor.datos.perfil,
    geometria: geometria.datos,
    advertencias: [...new Set(avisos)],
    inicio: pagina.datos.inicio,
    fin: muestras.at(-1)?.t ?? pagina.datos.inicio,
    sha,
  };
}
export function mensajeError(error: unknown) {
  if (error instanceof ErrorLogiRisk)
    return (
      {
        409: "Cambió el snapshot o catálogo. Pulsa Consultar de nuevo.",
        413: "La selección excede el presupuesto del servidor. Reduce la flota o la ventana en la API local y vuelve a consultar.",
        422: "Selección no válida o historia insuficiente. Comprueba cobertura y parámetros del servidor y vuelve a consultar.",
        503: "Tracking no disponible. Comprueba el snapshot y catálogo del servidor y pulsa Consultar de nuevo.",
      }[error.status] ?? `${error.message} Comprueba la API local y pulsa Consultar de nuevo.`
    );
  return error instanceof Error
    ? error.message
    : "No se pudo consultar. Comprueba la API local y pulsa Consultar de nuevo.";
}
/** Interpolación de muestras de un viaje fijo; nunca sustituye posiciones del corte. */
export function muestrasEnInstante(muestras: Muestra[], t: number): Muestra[] {
  const ids = [...new Set(muestras.map((m) => m.id_camion))];
  return ids.flatMap((id) => {
    const filas = muestras.filter((m) => m.id_camion === id);
    if (!filas.length || +new Date(filas[0]!.t) > t) return [];
    const j = filas.findIndex((m) => +new Date(m.t) >= t);
    if (j < 0) return [filas.at(-1)!];
    const b = filas[j]!,
      a = filas[Math.max(0, j - 1)]!;
    const f = a === b ? 0 : (t - +new Date(a.t)) / (+new Date(b.t) - +new Date(a.t));
    if (a === b || f >= 1) return [b];
    return [{
      ...a,
      distancia_m: a.distancia_m + (b.distancia_m - a.distancia_m) * f,
      ...(a.estado !== undefined ? {
        lon: a.lon + (b.lon - a.lon) * f,
        lat: a.lat + (b.lat - a.lat) * f,
        costo_acumulado_usd: a.costo_acumulado_usd === undefined || b.costo_acumulado_usd === undefined
          ? a.costo_acumulado_usd : a.costo_acumulado_usd + (b.costo_acumulado_usd - a.costo_acumulado_usd) * f,
        espera_h: a.espera_h === undefined || b.espera_h === undefined
          ? a.espera_h : a.espera_h + (b.espera_h - a.espera_h) * f,
      } : {}),
    }];
  });
}
