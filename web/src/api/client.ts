import type * as T from "./types";

type Query = Record<string, string | number | boolean | null | undefined>;
export class ErrorLogiRisk extends Error {
  constructor(
    public readonly codigo: string,
    mensaje: string,
    public readonly status: number,
    public readonly sobre: T.SobreError | null = null,
  ) {
    super(mensaje);
    this.name = "ErrorLogiRisk";
  }
}
function esObjeto(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null;
}
function esError(v: unknown): v is T.SobreError {
  return (
    esObjeto(v) &&
    esObjeto(v.error) &&
    typeof v.error.codigo === "string" &&
    typeof v.error.mensaje === "string"
  );
}
export class Cliente {
  constructor(private readonly transporte: typeof fetch = (...args) => fetch(...args)) {}
  private async pedir<Datos>(
    ruta: string,
    signal?: AbortSignal,
    cuerpo?: object,
    query: Query = {},
  ): Promise<T.Sobre<Datos>> {
    const params = new URLSearchParams();
    for (const [k, v] of Object.entries(query))
      if (v !== undefined && v !== null) params.set(k, String(v));
    const url = `/api/v1${ruta}${params.size ? `?${params}` : ""}`;
    try {
      const response = await this.transporte(url, {
        signal,
        method: cuerpo ? "POST" : "GET",
        headers: cuerpo ? { "Content-Type": "application/json", "X-LogiRisk-Client": "local" } : {},
        ...(cuerpo ? { body: JSON.stringify(cuerpo) } : {}),
      });
      let data: unknown;
      try {
        data = await response.json();
      } catch {
        throw new ErrorLogiRisk("RESPUESTA_INVALIDA", "Respuesta local no JSON.", response.status);
      }
      if (esError(data))
        throw new ErrorLogiRisk(data.error.codigo, data.error.mensaje, response.status, data);
      if (!response.ok)
        throw new ErrorLogiRisk("HTTP", "No se pudo completar la solicitud.", response.status);
      if (
        !esObjeto(data) ||
        !("datos" in data) ||
        !esObjeto(data.cobertura) ||
        !Array.isArray(data.advertencias)
      )
        throw new ErrorLogiRisk(
          "RESPUESTA_INVALIDA",
          "La respuesta local no tiene el formato esperado.",
          response.status,
        );
      // Los campos de dominio se tipan manualmente; no se sustituye la validación del servidor.
      return data as unknown as T.Sobre<Datos>;
    } catch (error) {
      if (signal?.aborted || (error instanceof Error && error.name === "AbortError")) throw error;
      if (error instanceof ErrorLogiRisk) throw error;
      throw new ErrorLogiRisk(
        "CONEXION",
        "No se pudo leer la API local. Comprueba que esté iniciada.",
        0,
      );
    }
  }
  estado = (s?: AbortSignal) => this.pedir<T.Estado>("/estado", s);
  actualizar = (s?: AbortSignal) => this.pedir<T.Actualizacion>("/datos/actualizar", s, {});
  corredor = (q: T.Seleccion = {}, s?: AbortSignal) =>
    this.pedir<T.Corredor>("/corredor", s, undefined, { ...q });
  geometria = (
    q: {
      uso?: "mapa" | "3d";
      tolerancia_m?: number;
      sha256_catalogo?: string;
      ruta_id?: string;
    } = {},
    s?: AbortSignal,
  ) => this.pedir<T.Geometria>("/corredor/geometria", s, undefined, q);
  episodios = (q: T.Seleccion & { limit?: number; offset?: number } = {}, s?: AbortSignal) =>
    this.pedir<T.Episodios>("/episodios", s, undefined, { ...q });
  activos = (
    q: { t: string; incluir_d?: boolean; sha256?: string; limit?: number; offset?: number },
    s?: AbortSignal,
  ) => this.pedir<T.Pagina<T.Episodio>>("/episodios/activos", s, undefined, q);
  origenes = (
    id: number,
    q: { sha256: string; incluir_d?: boolean; limit?: number; offset?: number },
    s?: AbortSignal,
  ) => this.pedir<T.Pagina<T.Origen>>(`/episodios/${id}/origenes`, s, undefined, q);
  parametros = (s?: AbortSignal) => this.pedir<T.Parametros>("/simulacion/parametros", s);
  metodologia = (s?: AbortSignal) => this.pedir<T.Metodologia>("/metodologia", s);
  simular = (c: T.SolicitudSimulacion, s?: AbortSignal) =>
    this.pedir<T.Simulacion>("/simulaciones", s, c);
  replicas = (
    id: string,
    escenario: T.Escenario,
    q: { limit?: number; offset?: number } = {},
    s?: AbortSignal,
  ) =>
    this.pedir<T.Pagina<T.Replica>>(
      `/simulaciones/${encodeURIComponent(id)}/replicas`,
      s,
      undefined,
      { escenario, ...q },
    );
  async todasReplicas(
    id: string, escenario: T.Escenario, signal: AbortSignal,
    progreso: (texto: string) => void = () => {},
  ) {
    const primera = await this.replicas(id, escenario, { limit: 1000 }, signal);
    const filas = [...primera.datos.filas];
    while (filas.length < primera.datos.total) {
      progreso(`${filas.length} de ${primera.datos.total} réplicas`);
      const pagina = await this.replicas(id, escenario, { offset: filas.length, limit: 1000 }, signal);
      if (!pagina.datos.filas.length) throw new Error("Página vacía");
      filas.push(...pagina.datos.filas);
    }
    progreso("");
    return { ...primera, datos: { ...primera.datos, filas, hay_mas: false } };
  }
  replay = (id: string, s?: AbortSignal) =>
    this.pedir<T.Replay>(`/simulaciones/${encodeURIComponent(id)}/replay`, s);
  diario = (
    id: string, escenario: T.Escenario,
    q: { limit?: number; offset?: number } = {}, signal?: AbortSignal,
  ) => this.pedir<T.DiarioReplay>(
    `/simulaciones/${encodeURIComponent(id)}/replay/diario`, signal, undefined, { escenario, ...q },
  );
  async todoDiario(id: string, escenario: T.Escenario, signal?: AbortSignal) {
    const primera = await this.diario(id, escenario, { limit: 1000 }, signal);
    const diario = [...primera.datos.diario];
    if (!diario.length && primera.datos.total > 0) throw new Error("Página diaria vacía");
    while (diario.length < primera.datos.total) {
      const pagina = await this.diario(id, escenario, { limit: 1000, offset: diario.length }, signal);
      if (!pagina.datos.diario.length) throw new Error("Página diaria vacía");
      diario.push(...pagina.datos.diario);
    }
    return { ...primera, datos: { ...primera.datos, diario, offset: 0, hay_mas: false } };
  }
  trazas = (id: string, q: { limit?: number; offset?: number } = {}, s?: AbortSignal) =>
    this.pedir<T.Trazas>(`/simulaciones/${encodeURIComponent(id)}/trazas`, s, undefined, q);
  async todasTrazas(id: string, signal?: AbortSignal) {
    const primera = await this.trazas(id, { limit: 1000 }, signal);
    const quiebres = [...primera.datos.quiebres];
    while (quiebres.length < primera.datos.total) {
      const pagina = await this.trazas(id, { offset: quiebres.length, limit: 1000 }, signal);
      if (!pagina.datos.quiebres.length) throw new Error("Página de trazas vacía");
      quiebres.push(...pagina.datos.quiebres);
    }
    return { ...primera, datos: { ...primera.datos, quiebres, offset: 0, hay_mas: false } };
  }
  cadena = (
    id: string,
    id_quiebre: string,
    q: { limit?: number; offset?: number } = {},
    s?: AbortSignal,
  ) =>
    this.pedir<T.Cadena>(`/simulaciones/${encodeURIComponent(id)}/trazas`, s, undefined, {
      ...q,
      id_quiebre,
    });
  trazasOrigenes = (id: string, q: { limit?: number; offset?: number } = {}, s?: AbortSignal) =>
    this.pedir<T.Pagina<T.OrigenTraza>>(
      `/simulaciones/${encodeURIComponent(id)}/trazas/origenes`,
      s,
      undefined,
      q,
    );
  tracking = (c: T.SolicitudCorte, s?: AbortSignal) =>
    this.pedir<T.Tracking>("/tracking/corte", s, c);
  posiciones = (c: T.SolicitudPosiciones, s?: AbortSignal) =>
    this.pedir<T.Posiciones>("/tracking/posiciones", s, c);
}
export const api = new Cliente();
