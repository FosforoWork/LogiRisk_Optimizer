import { afterEach, expect, it, vi } from "vitest";
import { renderToString } from "react-dom/server";
import c from "../fixtures/corredor";
import s from "../fixtures/simulacion";
import type { Cadena, Corredor, Geometria, Metodologia, Replay, Sobre, Trazas } from "../api/types";
import { leerHash, saltarAlContenido, textoActualizacion } from "../App";
import { ErrorLogiRisk } from "../api/client";
import { Avisos, deduplicarAvisos, EstadoCarga, mensaje } from "../components/Data";
import { fecha, numero, porcentaje } from "../presentation";
import PantallaCorredor, { PerfilSvg, escalaPerfil, VistaCorredor } from "./Corredor";
import PantallaEscenarios, { Formulario, solicitudSimulacion, VistaEscenarios } from "./Escenarios";
import PantallaReplay, { VistaReplay } from "./Replay";
import PantallaTrazas, { PaginaCadena, VistaTrazas } from "./Trazas";
import PantallaMetodologia, { VistaMetodologia } from "./Metodologia";

const corredor = c.corredor as Sobre<Corredor>;
const geometria = c.geometria as unknown as Sobre<Geometria>;
const replay = s.replay as Sobre<Replay>;
const trazas = s.trazas as Sobre<Trazas>;
const render = renderToString;
afterEach(() => vi.unstubAllGlobals());
it("el hash desconocido conserva la sección y el enlace enfoca sin navegar", () => {
  expect(leerHash("#/replay")).toBe("Replay");
  expect(leerHash("#contenido", "Escenarios")).toBe("Escenarios");
  expect(leerHash("#/inexistente", "Trazas")).toBe("Trazas");
  const focus = vi.fn();
  const getElementById = vi.fn(() => ({ focus }));
  vi.stubGlobal("document", { getElementById });
  const preventDefault = vi.fn();
  saltarAlContenido({ preventDefault });
  expect(preventDefault).toHaveBeenCalledOnce();
  expect(getElementById).toHaveBeenCalledWith("contenido");
  expect(focus).toHaveBeenCalledOnce();
});
it("Replay usa la réplica única y comparación; no vuelve a resúmenes Monte Carlo", () => {
  const copy = structuredClone(replay);
  copy.datos.escenarios["2"].replicas[0] = {
    costo_usd: 987.654,
    dias_quiebre: 37,
    deficit_pico_t: 12.345,
    unidades_faltantes: 90,
  };
  const html = render(<VistaReplay sobre={copy} />);
  expect(html).toContain("987,65");
  expect(html).toContain("12,345");
  expect(html).toContain("37");
  expect(html).toContain("Riesgo residual");
  expect(html).toContain("semilla fija 0, no disponibilidad observada");
  expect(html).not.toMatch(/esperado|P95|Probabilidad/i);
});
it("Replay vacío por página parcial lo advierte", () => {
  expect(render(<VistaReplay sobre={replay} incompleto />)).toContain("primera página");
  expect(render(<VistaReplay sobre={replay} />)).toContain("Sin quiebres del escenario");
});
it("envía la selección de Corredor y el formulario propone 1000 réplicas", () => {
  const seleccion = {
    desde: "2023-01-01T00:00:00-04:00",
    incluir_d: true,
    buffer_m: 500,
    umbral: 0.2,
  };
  const cuerpo = solicitudSimulacion(seleccion, "a".repeat(64), {}, { n_replicas: 1000 });
  expect(cuerpo).toMatchObject(seleccion);
  expect(cuerpo.sha256).toBe("a".repeat(64));
  const html = render(<Formulario sobre={s.parametros as any} busy={false} onSimular={() => {}} />);
  expect(html).toMatch(/name="n_replicas"[^>]*value="1000"/);
});
it.each([
  ["SNAPSHOT_AUSENTE", "Sin snapshot. Pulsa Actualizar datos"],
  ["SNAPSHOT_INVALIDO", "Snapshot ilegible"],
  ["CATALOGO_INVALIDO", "Genera el catálogo"],
  ["SNAPSHOT_CAMBIO", "Cambió el snapshot"],
  ["CATALOGO_CAMBIO", "Cambió el catálogo"],
  ["SOLO_LECTURA", "solo lectura"],
  ["ACTUALIZACION_EN_CURSO", "en curso"],
  ["ENTRADA_EXCESIVA", "Reduce réplicas"],
  ["RESPUESTA_EXCESIVA", "tamaño de página"],
  ["VENTANA_INVALIDA", "Corredor"],
  ["HISTORIA_INSUFICIENTE", "Reduce bloque"],
  ["PARAMETROS_INVALIDOS", "rangos del formulario"],
  ["COMPUTO_OCUPADO", "Cómputo ocupado"],
  ["CALCULO_NO_DISPONIBLE", "Cálculo no disponible"],
  ["RESULTADO_NO_EXISTE", "expiró"],
])("mapea %s por código aunque el HTTP no coincida", (codigo, texto) => {
  expect(mensaje(new ErrorLogiRisk(codigo, "mensaje genérico", 500))).toContain(texto);
});
it("conserva estado real de actualización y conservación incluso con 502", () => {
  for (const estado of ["al día", "actualizado", "hay cambios", "sin red"] as const) {
    expect(
      textoActualizacion({
        estado,
        snapshot_conservado: true,
        descargado: false,
        solo_lectura: false,
        hash_remoto: null,
      }),
    ).toContain(estado);
  }
  expect(
    mensaje(
      new ErrorLogiRisk("ACTUALIZACION_FALLIDA", "genérico", 502, {
        sha256: null,
        cobertura: { desde: null, hasta: null },
        esquema: {},
        advertencias: [],
        datos: { estado: "sin red", snapshot_conservado: true },
        error: { codigo: "ACTUALIZACION_FALLIDA", mensaje: "genérico" },
      }),
    ),
  ).toContain("Snapshot anterior conservado");
});
it("formatea por unidad y nunca redondea un no nulo a cero", () => {
  expect(numero(1.23456, "km")).toBe("1,235");
  expect(numero(1.23456, "m")).toBe("1,2");
  expect(numero(1.23456, "USD")).toBe("1,23");
  expect(numero(1.23456, "t")).toBe("1,235");
  expect(numero(0.004)).not.toBe("0");
  expect(porcentaje(0.004)).toBe("0,4 %");
  expect(numero(0.00000001, "fraccion")).toContain("e-");
  expect(numero(0)).toBe("0");
  expect(numero(null)).toBe("Sin dato");
});
it("medianoche no da un falso positivo con 10:00", () => {
  const hora = (valor: string) => fecha(valor).split(",").at(-1)?.trim();
  expect(hora("2026-12-05T04:00:00Z")).toMatch(/^0?0:00$/);
  expect(hora("2026-12-05T14:00:00Z")).toBe("10:00");
  expect(hora("2026-12-05T14:00:00Z")).not.toMatch(/^0?0:00$/);
});
it("fusiona avisos de respuestas en una única lista por texto", () => {
  const textos = deduplicarAvisos([["SUPUESTO", "fecha_fin"], ["SUPUESTO", "ruta"], ["ruta"]]);
  expect(textos).toEqual(["SUPUESTO", "fecha_fin", "ruta"]);
  const html = render(<Avisos textos={textos} />);
  expect(html.match(/<details/g)).toHaveLength(1);
  expect(html.match(/SUPUESTO/g)).toHaveLength(1);
  expect(html).toContain("Avisos y límites");
});
it("escala el perfil al máximo real y conserva gris y patrón", () => {
  const perfil = structuredClone(corredor.datos.perfil).slice(0, 2);
  perfil[0]!.indice = 0.01;
  perfil[1]!.indice = 0.06;
  perfil[1]!.n_insuficiente = true;
  expect(escalaPerfil(perfil)).toBe(0.06);
  const html = render(<PerfilSvg perfil={perfil} />);
  expect(html).toContain('height="130"');
  expect(html).toContain('stroke-dasharray="6 4"');
  expect(html).toContain('fill="#9AA7A0"');
  expect(html).toContain("0,06");
  expect(escalaPerfil([])).toBe(0);
});
it("el mapa expone grupo y botones; ruta sin metadatos falla a NO verificada", () => {
  const copy = structuredClone(corredor);
  delete (copy.datos.ruta as Partial<Corredor["ruta"]>).verificada;
  const html = render(<VistaCorredor sobre={copy} geometria={geometria} />);
  expect(html).toMatch(/<svg[^>]*role="group"[^>]*aria-label=/);
  expect(html).toMatch(/<polyline[^>]*role="button"[^>]*tabindex="0"/);
  expect(html).toContain("NO verificada");
  expect(html).not.toContain("Gris #");
  expect(html).toContain(copy.datos.ruta.fuente_geometria);
});
it("cada tabla causal pagina con su propio total y hay_mas", () => {
  const sobre: Sobre<Cadena> = {
    ...trazas,
    datos: {
      limites: "Límite",
      quiebre: { filas: [], total: 1, offset: 0, limit: 200, hay_mas: false },
      eventos: { filas: [], total: 2, offset: 0, limit: 200, hay_mas: false },
      filas: { filas: [], total: 600, offset: 200, limit: 200, hay_mas: true },
    },
  };
  const q = render(<PaginaCadena sobre={sobre} tabla="quiebre" cambiar={() => {}} />);
  const f = render(<PaginaCadena sobre={sobre} tabla="filas" cambiar={() => {}} />);
  expect(q).toMatch(/disabled="">Siguiente/);
  expect(q).toContain("total 1");
  expect(f).toContain("Filas desde 201");
  expect(f).not.toMatch(/disabled="">Siguiente/);
  expect(f).toContain("solo");
});
it("Metodología muestra captions como texto plano", () => {
  const sobre: Sobre<Metodologia> = {
    ...trazas,
    datos: {
      secciones: [],
      banner_tracking: "",
      rotulo_flota: "",
      regla_desvio: "",
      sesgo_residual: "",
      captions: {
        indice: "<b>Índice</b>",
        comparacion: "Residual puede ser negativo",
      },
    },
  };
  const html = render(<VistaMetodologia sobre={sobre} />);
  expect(html).toContain("&lt;b&gt;Índice&lt;/b&gt;");
  expect(html).toContain("Residual puede ser negativo");
  expect(html).toContain("Sin secciones");
});
it("las cinco pantallas renderizan carga sin ejecutar efectos en SSR", () => {
  for (const vista of [
    <PantallaCorredor />,
    <PantallaEscenarios onResultado={() => {}} />,
    <PantallaReplay id="id" />,
    <PantallaTrazas id="id" />,
    <PantallaMetodologia />,
  ]) {
    expect(render(vista)).toContain("Consultando datos locales");
  }
});
it("estados vacíos y errores ofrecen una acción", () => {
  expect(render(<PantallaReplay id={null} />)).toContain("simula en Escenarios");
  expect(render(<PantallaTrazas id={null} />)).toContain("simula en Escenarios");
  const copy = structuredClone(trazas);
  copy.datos.quiebres = [];
  expect(render(<VistaTrazas sobre={copy} />)).toContain("Sin quiebres");
  const sinDias = {
    ...s.simulacion,
    datos: { resultado_id: null, estado: "sin_dias_bloqueados", escenarios: {}, comparacion: null },
  } as Sobre<import("../api/types").Simulacion>;
  expect(render(<VistaEscenarios sobre={sinDias} n={1000} />)).toContain("Sin días bloqueados");
  const sinAsignaciones = structuredClone(corredor);
  sinAsignaciones.datos.asignaciones = [];
  expect(render(<VistaCorredor sobre={sinAsignaciones} geometria={geometria} />)).toContain(
    "Sin episodios",
  );
  for (const pantalla of ["Corredor", "Escenarios", "Replay", "Trazas", "Metodología"]) {
    const html = render(<EstadoCarga error={`Error de ${pantalla}`} reintentar={() => {}} />);
    expect(html).toContain('role="alert"');
    expect(html).toContain("Reintentar");
  }
});

it("fusiona sobres agrupados sin confundir las tablas de datos con advertencias", async () => {
  const { avisosRespuesta } = await import("../components/Data");
  expect(
    avisosRespuesta({
      c: { advertencias: ["uno", "dos"] },
      g: {
        advertencias: ["dos", "tres"],
        datos: { texto: "no es aviso" },
      },
    }),
  ).toEqual(["uno", "dos", "tres"]);
});
