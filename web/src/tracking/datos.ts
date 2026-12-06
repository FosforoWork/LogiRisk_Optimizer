import { DEFAULTS } from "./Parametros";
import type { Seleccion, Params, Metodologia } from "../api/types";
import type { SolicitudCorte } from "../api/tracking";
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
  metodologia?: Metodologia;
  efectivos?: SolicitudCorte;
}
export async function cargarDatos(
  signal: AbortSignal, seleccion: Seleccion = {}, params?: Partial<Params>,
  controles: Partial<SolicitudCorte> = {}, configuracion?: ConfiguracionTransporte,
): Promise<Datos> {
  const estado = await api.estado(signal);
  if (!estado.sha256 || !estado.datos.legible || !estado.cobertura.hasta)
    throw new Error(
      "Sin snapshot legible. Configura un snapshot local en el servidor y pulsa Consultar de nuevo.",
    );
  const sha = estado.sha256;
  const catalogoParams = await api.parametros(signal);
  const empresa = { ...Object.fromEntries(catalogoParams.datos.parametros.map((p) => [p.nombre, p.default])), ...params };
  const base = {
    ruta_id: "scz-cbba", desde: "2021-01-01T00:00:00-04:00", incluir_d: false, buffer_m: 1000, umbral: 0.3,
    ...seleccion, params: empresa, ...DEFAULTS, ...controles, sha256: sha,
  };
  // Corte y posiciones comparten salida, horizonte, cadencia y flota.
  const referencia = base.t ?? estado.cobertura.hasta;
  const opciones = configuracion ? {
    transporte: configuracion.transporte, politica: configuracion.politica,
    inicio: controles.inicio ?? new Date(+new Date(referencia) - configuracion.horizonte_h * 3600000).toISOString(),
    duracion_s: configuracion.horizonte_h * 3600,
    ...(controles.escalon_s !== undefined ? { escalon_s: controles.escalon_s } : {}),
  } : {};
  const efectivos = { ...base, ...opciones, ...(configuracion ? { t: referencia } : {}) };
  const { n_camiones, velocidad_kmh, ruido_m, intervalo_s, seed } = efectivos;
  const flota = {
    ruta_id: efectivos.ruta_id, desde: efectivos.desde, hasta: efectivos.hasta,
    incluir_d: efectivos.incluir_d, buffer_m: efectivos.buffer_m, umbral: efectivos.umbral,
    sha256: sha, params: empresa, n_camiones, velocidad_kmh, ruido_m, intervalo_s, seed,
  };
  const [metodologia, corte, corredor, geometria] = await Promise.all([
    api.metodologia(signal),
    api.tracking(efectivos, signal),
    api.corredor({ ...seleccion, sha256: sha }, signal),
    api.geometria({ uso: "3d", tolerancia_m: 10, ruta_id: seleccion.ruta_id }, signal),
  ]);
  if (
    corte.sha256_catalogo !== geometria.sha256_catalogo ||
    corte.sha256_catalogo !== corredor.sha256_catalogo ||
    // /metodologia no depende del snapshot: su sha256 es null por diseño y no se compara.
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
        ...flota,
        inicio: corte.datos.t,
        ...opciones,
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
    efectivos,
    metodologia: metodologia.datos,
    muestras: remuestrear(muestras),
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
        413: "La selección excede el presupuesto del servidor. Reduce la flota o aumenta el intervalo GPS " +
          "(tope 500000 muestras) y vuelve a consultar.",
        422: "Selección no válida, historia insuficiente o presupuesto de 500000 muestras excedido. " +
          "Comprueba cobertura y parámetros del servidor y vuelve a consultar.",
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

/** Solo la animación se reduce; el corte y sus tablas conservan todas las filas. */
export function remuestrear(muestras: Muestra[]): Muestra[] {
  if (muestras.length <= 12000) return muestras;
  const grupos = new Map<string, Muestra[]>();
  for (const m of muestras) {
    const grupo = grupos.get(m.id_camion) ?? [];
    grupo.push(m);
    grupos.set(m.id_camion, grupo);
  }
  const paso = Math.ceil(muestras.length / 12000);
  return [...grupos.values()].flatMap((grupo) => {
    const obligatorios = new Set([0, grupo.length - 1]);
    for (let i = 1; i < grupo.length; i++) {
      const a = grupo[i - 1]!, b = grupo[i]!;
      if (a.estado !== b.estado || a.ruta_utilizada !== b.ruta_utilizada || a.velocidad_kmh !== b.velocidad_kmh) {
        obligatorios.add(i - 1);
        obligatorios.add(i);
      }
    }
    // El límite es visual: los límites de eventos tienen prioridad sobre él.
    return grupo.filter((_, i) => i % paso === 0 || obligatorios.has(i));
  }).sort((a, b) => +new Date(a.t) - +new Date(b.t));
}
