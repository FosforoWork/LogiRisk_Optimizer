import { beforeEach, expect, it, vi } from "vitest";
import { renderToStaticMarkup as render } from "react-dom/server";
import type { ReactElement } from "react";
import type { Corredor, Geometria, Parametros, Sobre, Trazas, Params, Estado } from "../api/types";
import fixture from "../fixtures/corredor";
import { numero } from "../presentation";
const control = vi.hoisted(() => ({
  estados: [] as unknown[], cursor: 0, descarga: vi.fn(),
}));
vi.mock("react", async (importar) => {
  const real = await importar<typeof import("react")>();
  return { ...real, useEffect: () => {}, useRef: (v: unknown) => ({ current: v }), useState: (inicial: unknown) => {
    const i = control.cursor++;
    if (!(i in control.estados)) control.estados[i] = typeof inicial === "function" ? inicial() : inicial;
    return [control.estados[i], (v: unknown) => {
      control.estados[i] = typeof v === "function" ? v(control.estados[i]) : v;
    }];
  } };
});
vi.mock("../export/csv", async (importar) => ({
  ...await importar<typeof import("../export/csv")>(), descargar: control.descarga,
}));
import App, { Shell } from "../App";
import { VistaCorredor } from "./Corredor";
import { Formulario, VistaEscenarios } from "./Escenarios";
import { VistaReplay } from "./Replay";
import { VistaDiario } from "./replay/Diario";
import { diarioFixture } from "../fixtures/diario";
import { PaginaCadena } from "./Trazas";
import { VistaTrazas } from "./Trazas";
import { DescargarCsv } from "../components/DescargarCsv";
import simulacion from "../fixtures/simulacion";
import type { Cadena, DiarioReplay, Replay, Simulacion } from "../api/types";

type Nodo = ReactElement<Record<string, unknown>>;
function buscar(n: unknown, predicado: (n: Nodo) => boolean): Nodo[] {
  if (Array.isArray(n)) return n.flatMap((h) => buscar(h, predicado));
  if (!n || typeof n !== "object" || !("props" in n)) return [];
  const nodo = n as Nodo;
  return [...(predicado(nodo) ? [nodo] : []), ...buscar(nodo.props.children, predicado)];
}
beforeEach(() => { control.estados = []; control.cursor = 0; control.descarga.mockClear(); });
const c = fixture.corredor as Sobre<Corredor>;
const g = fixture.geometria as unknown as Sobre<Geometria>;
it("Corredor conserva cifras reales, nuevas tablas, barras accesibles y crítico explícito", () => {
  const html = render(<VistaCorredor sobre={c} geometria={g} />);
  for (const titulo of ["Corredor", "Pooling a ruta cuando n&lt;30", "Alertas de rutas",
    "Viaje de referencia por tramo", "◆ crítico"]) expect(html).toContain(titulo);
  expect(html.match(/role="img"/g)).toHaveLength(3);
  for (const m of c.datos.estacionalidad) expect(html).toContain(numero(m.n));
  expect(html).toContain(numero(c.datos.rutas[0]!.n_episodios));
  expect(html.replace(/<[^>]*>/g, "")).not.toMatch(/\b[a-z]+_[a-z_]+\b|\b-0\b/);
});
it("cada exportación de Corredor conserva todas las filas cargadas", () => {
  const nodo = VistaCorredor({ sobre: c, geometria: g });
  const directos = buscar(nodo, (n) => n.type === DescargarCsv);
  expect(directos.map((n) => (n.props.filas as object[]).length))
    .toEqual([c.datos.tramos.length, c.datos.estacionalidad.length]);
  const tablas = buscar(nodo, (n) => typeof n.props.titulo === "string");
  expect(tablas.map((n) => (n.props.filas as object[]).length))
    .toEqual([c.datos.rutas.length, c.datos.pooling.length, c.datos.viaje.por_tramo.length, 0, 0]);
});
it("CSV descarga el número completo de filas y tiene nombre accesible", () => {
  const filas = Array.from({ length: 60 }, (_, dia) => ({ dia }));
  const boton = buscar(DescargarCsv({ tabla: "diario", filas, descripcion: "Diario completo" }),
    (n) => n.type === "button")[0]!;
  expect(boton.props["aria-label"]).toBe("Descargar CSV: Diario completo");
  (boton.props.onClick as () => void)();
  const csv = control.descarga.mock.calls[0]![1] as string;
  expect(csv.trim().split("\r\n")).toHaveLength(61);
});
const parametros: Sobre<Parametros> = { ...c, datos: { parametros: [{
  nombre: "demanda_diaria_t", default: 2, json: "number", unidad: "t", tipo: "estimacion_condicional",
  rotulo: "SUPUESTO", minimo: 0, maximo: null, maximo_transporte: null,
}] } };
it("Aplicar guarda sin simular; Simular también aplica; editar no invoca acciones", () => {
  const aplicar = vi.fn(), simular = vi.fn();
  const nodo = Formulario({ sobre: parametros, busy: false, onAplicar: aplicar, onSimular: simular });
  expect(aplicar).not.toHaveBeenCalled();
  const form = buscar(nodo, (n) => n.type === "form")[0]!;
  class Datos {
    get(k: string) { return k === "demanda_diaria_t" ? "7" : "1"; }
    has() { return false; }
  }
  vi.stubGlobal("FormData", Datos);
  const enviar = (value: string) => (form.props.onSubmit as (e: unknown) => void)({
    preventDefault() {}, currentTarget: {}, nativeEvent: { submitter: { getAttribute: () => value } },
  });
  enviar("aplicar");
  expect(aplicar).toHaveBeenLastCalledWith({ demanda_diaria_t: 7 });
  expect(simular).not.toHaveBeenCalled();
  enviar("");
  expect(aplicar).toHaveBeenCalledTimes(2);
  expect(simular).toHaveBeenCalledTimes(1);
  vi.unstubAllGlobals();
});
it("App conserva aplicados al navegar y pasa selección y parámetros a Tracking", () => {
  vi.stubGlobal("window", { location: { hash: "#/escenarios" } });
  const app = () => { control.cursor = 0; return App(); };
  let arbol = app();
  const esc = buscar(arbol, (n) => typeof n.props.onAplicar === "function")[0]!;
  (esc.props.onAplicar as (p: Partial<Params>) => void)({ demanda_diaria_t: 7 });
  control.estados[0] = "Corredor";
  arbol = app();
  const corredor = buscar(arbol, (n) => typeof n.props.onSeleccion === "function")[0]!;
  (corredor.props.onSeleccion as (q: object) => void)({ buffer_m: 80 });
  control.estados[0] = "Tracking";
  arbol = app();
  expect(buscar(arbol, (n) => !!n.props.params)[0]!.props)
    .toMatchObject({ params: { demanda_diaria_t: 7 }, seleccion: { buffer_m: 80 } });
  control.estados[0] = "Escenarios";
  expect(buscar(app(), (n) => typeof n.props.onAplicar === "function")[0]!.props.params)
    .toEqual({ demanda_diaria_t: 7 });
  vi.unstubAllGlobals();
});
it("estado muestra hash, bytes, Bolivia, legibilidad y referencia", () => {
  const estado: Sobre<Estado> = { ...c, datos: {
    disponible: true, legible: true, solo_lectura: true, bytes: 123456, modificacion: "2026-12-06T03:00:00Z",
    referencia_desvio: 0.17, fuente: "local", estado: "listo",
  } };
  const html = render(<Shell seccion="Corredor" estado={estado} carga={{ estado: "listo", mensaje: "" }}
    onCargar={() => {}} onActualizar={() => {}} />);
  for (const texto of ["Estado de los datos", c.sha256!, "123456", "Bolivia", "5/12/26", "Sí", "17 %", "No modifica el prior de 0,12", "no verificada en terreno"])
    expect(html).toContain(texto);
});
it("Trazas separa medición de supuestos sin identificadores de transporte visibles", () => {
  const sobre: Sobre<Trazas> = { ...c, datos: {
    quiebres: [], total: 0, offset: 0, limit: 200, hay_mas: false, limites: "",
  } };
  const html = render(<VistaTrazas sobre={sobre} />);
  expect(html).toContain("Medición: evento, tramo, día histórico, duración (h).");
  expect(html).toContain("SUPUESTO: faltante y costo.");
  expect(html).toContain('aria-label="Descargar CSV: Quiebres y atribuciones completos"');
});
it("comparación exporta todos los escenarios", () => {
  const nodo = VistaEscenarios({ sobre: simulacion.simulacion as Sobre<Simulacion>, n: 1000 });
  const botones = buscar(nodo, (n) => n.type === DescargarCsv);
  expect((botones[0]!.props.filas as object[]).length).toBe(3);
});

it("CSV de Replay, diario y orígenes usa filas cargadas completas, sin limitar a 25", () => {
  const replay = simulacion.replay as Sobre<Replay>;
  const trayectorias = buscar(VistaReplay({ sobre: replay }), (n) => n.type === DescargarCsv);
  expect((trayectorias[0]!.props.filas as object[]).length).toBe(3);
  const datos = diarioFixture["2"].datos as DiarioReplay;
  const diarios = buscar(VistaDiario({ datos, escenario: "2" }), (n) => n.type === DescargarCsv);
  expect((diarios[0]!.props.filas as object[]).length).toBe(90);
  const filas = Array.from({ length: 60 }, (_, id_episodio) => ({ id_episodio }));
  const cadena = { ...c, datos: { filas: { filas, total: 60, limit: 200, offset: 0, hay_mas: false },
    limites: "" } } as unknown as Sobre<Cadena>;
  const origenes = buscar(PaginaCadena({ sobre: cadena, tabla: "filas", cambiar: () => {} }),
    (n) => n.type === DescargarCsv);
  expect(origenes[0]!.props.filas).toBe(filas);
});
