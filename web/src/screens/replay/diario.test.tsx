import { beforeEach, expect, it, vi } from "vitest";
import { renderToStaticMarkup as render } from "react-dom/server";
import type { DiarioReplay, Escenario, Replay, Sobre } from "../../api/types";
import { diarioFixture } from "../../fixtures/diario";
import simulacion from "../../fixtures/simulacion";
import { numero } from "../../presentation";

const control = vi.hoisted(() => ({
  estado: undefined as string | number | undefined,
  seleccion: undefined as string | undefined,
  error: "", carga: false, escenario: "2" as Escenario,
  deps: [] as unknown[],
}));
vi.mock("react", async (importar) => {
  const real = await importar<typeof import("react")>();
  return { ...real, useState: (inicial: unknown) => {
    const valor = inicial;
    if (typeof inicial === 'string') return [control.seleccion ?? inicial, (v: string) => { control.seleccion = v; }];
    return [control.estado ?? valor, (v: unknown) => {
      control.estado = typeof v === "function" ? v(control.estado ?? valor) : v;
    }];
  } };
});
vi.mock("../../components/Data", async (importar) => {
  const real = await importar<typeof import("../../components/Data")>();
  return { ...real, useConsulta: (_cargar: unknown, deps: unknown[]) => {
    control.deps = deps;
    return { data: control.carga || control.error ? null : diarioFixture[(deps[1] as Escenario) ?? control.escenario],
      error: control.error, reintentar: vi.fn() };
  } };
});
import { Diario, VistaDiario } from "./Diario";
import { VistaReplay, TablaTrayectorias } from "../Replay";
const replay = simulacion.replay as Sobre<Replay>;
beforeEach(() => { control.estado = undefined; control.seleccion = undefined; control.error = ""; control.carga = false; });

it.each([
  ['1', 136.5, 0, 12, 7], ['2', 3856.5, 31, 5, 7], ['3', 3191.5, 24, 5, 14],
] as const)("escenario %s conserva cifras reales y días consecutivos", (escenario, costo, quiebres, arribos, inicial) => {
  const datos = diarioFixture[escenario].datos as DiarioReplay;
  expect(datos.diario.map((f) => f.dia)).toEqual(Array.from({ length: 90 }, (_, i) => i));
  const total = datos.diario.reduce((s, f) => s + f.costo_usd, 0);
  expect(total).toBe(costo);
  expect(replay.datos.escenarios[escenario].replicas[0]?.costo_usd).toBe(total);
  expect(datos.diario.filter((f) => f.faltante_t > 0)).toHaveLength(quiebres);
  expect(datos.diario.filter((f) => f.arribo_t > 0)).toHaveLength(arribos);
  expect(datos.inventario_inicial_t).toBe(inicial);
  if (escenario === '3') expect(datos.diario.some((f) => f.uso_alternativa)).toBe(false);
  control.escenario = escenario;
  const html = render(<Diario id="resultado" escenario={escenario} />);
  expect(control.deps).toEqual(['resultado', escenario]);
  expect(html).toContain(`class="solo-lector">${numero(costo, 'USD')}</span>`);
  expect(render(<TablaTrayectorias replay={replay.datos} />)).toContain(numero(costo, 'USD'));
  expect(html).toContain(`Inventario inicial: ${inicial} t`);
  expect(html).toContain(`Reposiciones recibidas: ${arribos}`);
  expect(html).toContain(`Días de quiebre: ${quiebres}`);
  expect(html).toContain(escenario === '1' ? 'no aplicada' : 'Bloqueo aplicado');
  expect(html).toContain(escenario === '1' ? '#1B2A33' : '#F2B705');
  expect(html.match(/role="img"/g)).toHaveLength(3);
  expect(html.match(/<tbody>.*?<\/tbody>/g)?.[0]?.match(/<tr>/g)).toHaveLength(25);
  const texto = html.replace(/<[^>]*>/g, '');
  expect(texto).not.toMatch(/\b[a-z]+_[a-z_]+\b|-0/);
  expect(texto).not.toContain('no están disponibles en la API');
});

it("Mostrar más y menos cambian el tramo de 25 a 50 y vuelven a 25", () => {
  // Inspección de los handlers React sin DOM ni sockets.
  const props = { datos: diarioFixture['2'].datos as DiarioReplay, escenario: '2' as const };
  // El render servidor prepara hooks; el mock conserva el estado entre renders.
  render(<VistaDiario {...props} />);
  function botones(nodo: unknown): { props: { children: string; onClick: () => void } }[] {
    if (!nodo || typeof nodo !== 'object') return [];
    const el = nodo as { type?: unknown; props?: { children?: unknown } };
    if (el.type === 'button') return [el as ReturnType<typeof botones>[number]];
    const hijos = el.props?.children;
    return (Array.isArray(hijos) ? hijos : [hijos]).flatMap(botones);
  }
  // VistaDiario usa únicamente useState, sustituido por el mock anterior.
  const acciones = botones(VistaDiario(props));
  acciones.find((b) => b.props.children === 'Mostrar más')?.props.onClick();
  const html = render(<VistaDiario {...props} />);
  expect(html.match(/<tbody>.*?<\/tbody>/g)?.[0]?.match(/<tr>/g)).toHaveLength(50);
  botones(VistaDiario(props)).find((b) => b.props.children === 'Mostrar menos')?.props.onClick();
  expect(render(<VistaDiario {...props} />).match(/<tbody>.*?<\/tbody>/g)?.[0]?.match(/<tr>/g)).toHaveLength(25);
});

it("la carga y el error diario conservan selector y tabla de trayectorias", () => {
  for (const error of ['', 'Fallo local']) {
    control.carga = true; control.error = error;
    const html = render(<VistaReplay id="id" sobre={replay} />);
    expect(html).toContain('<select');
    expect(html).toContain('Trayectoria única por escenario');
    expect(html).toContain(error ? 'role="alert"' : 'role="status"');
    expect(html).toContain(error || 'Consultando datos locales');
  }
});
it("normaliza cero negativo en el formateador y en Déficit pico", () => {
  expect(numero(-0, 't')).toBe('0');
  const copia = structuredClone(replay.datos);
  copia.escenarios['1'].replicas[0]!.deficit_pico_t = -0;
  expect(render(<TablaTrayectorias replay={copia} />)).not.toContain('-0');
});
it("las notas externas se escapan", () => {
  const datos = { ...diarioFixture['2'].datos, notas: ['<script>alert(1)</script>'] } as DiarioReplay;
  expect(render(<VistaDiario datos={datos} escenario="2" />)).toContain('&lt;script&gt;');
});

it("el selector empieza en 2 y permite elegir las tres trayectorias", () => {
  function seleccionar(nodo: unknown): ((e: { target: { value: string } }) => void) | undefined {
    if (!nodo || typeof nodo !== 'object') return;
    const el = nodo as { type?: string; props?: { children?: unknown; onChange?: ReturnType<typeof seleccionar> } };
    if (el.type === 'select') return el.props?.onChange;
    const hijos = el.props?.children;
    for (const hijo of Array.isArray(hijos) ? hijos : [hijos]) {
      const fn = seleccionar(hijo);
      if (fn) return fn;
    }
  }
  expect(render(<VistaReplay id="id" sobre={replay} />)).toContain('value="2" selected');
  for (const esc of ['1', '2', '3'] as const) {
    seleccionar(VistaReplay({ id: 'id', sobre: replay }))?.({ target: { value: esc } });
    const html = render(<VistaReplay id="id" sobre={replay} />);
    expect(html).toContain(`value="${esc}" selected`);
    expect(html).toContain(`class="solo-lector">${numero(replay.datos.escenarios[esc].replicas[0]!.costo_usd, 'USD')}</span>`);
    expect(control.deps).toEqual(['id', esc]);
  }
});
