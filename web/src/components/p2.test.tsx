import { beforeEach, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import css from "../styles.css?raw";
import movimiento from "./Movimiento.tsx?raw";
import efecto from "./MovimientoEfecto.tsx?raw";
import corredor from "../fixtures/corredor";
import { MapaCorredor } from "../screens/Corredor";
import type { Corredor, Geometria } from "../api/types";
import { numero } from "../presentation";
import { CifraAnimada, Movimiento } from "./Movimiento";

// Vitest omite CSS incluso con ?raw; se conserva la interfaz raw leyendo el archivo real.
vi.mock("../styles.css?raw", async () => {
  // @ts-expect-error El runner dispone de Node; el proyecto solo declara tipos del cliente.
  const { readFileSync } = await import("node:fs");
  return { default: readFileSync(new URL("../styles.css", import.meta.url), "utf8") };
});
const control = vi.hoisted(() => ({ reduce: false, tweens: [] as Record<string, unknown>[], reverted: false, media: 0 }));
vi.mock("@gsap/react", () => ({ useGSAP: (fn: unknown) => {
  if (typeof fn === "function") fn();
  return { contextSafe: (f: unknown) => f };
} }));
vi.mock("gsap", () => ({ gsap: {
  registerPlugin: vi.fn(),
  matchMedia: () => ({
    revert: () => { control.reverted = true; },
    add: (_queries: unknown, fn: (ctx: unknown) => void) => { control.media++; fn({ conditions: { reduce: control.reduce } }); },
  }),
  to: (_target: unknown, vars: Record<string, unknown>) => { control.tweens.push(vars); },
  fromTo: vi.fn(), from: vi.fn(),
} }));
import Efecto from "./MovimientoEfecto";
beforeEach(() => { control.reduce = false; control.tweens = []; control.media = 0; });

it("conserva el foco global y rechaza anular outline sin sustituto en la misma regla", () => {
  expect(css).toMatch(/:focus-visible\s*\{[^}]*outline\s*:/);
  for (const regla of css.match(/[^{}]+\{[^{}]*\}/g) ?? []) {
    if (/outline\s*:\s*(?:none|0)(?:\s*[;!}])/i.test(regla)) {
      expect(regla).toMatch(/(?:box-shadow\s*:|outline\s*:\s*[1-9])/);
    }
  }
  expect(css).toMatch(/details\s*>\s*summary\s*\{[^}]*min-height:\s*44px/);
});

it("las etiquetas completas del mapa caben en el viewBox con margen conservador de 16 px por carácter", () => {
  const html = renderToStaticMarkup(<MapaCorredor corredor={corredor.corredor.datos as Corredor}
    geometria={corredor.geometria.datos as unknown as Geometria} selected="" select={() => {}} />);
  const textos = [...html.matchAll(/<text x="([\d.]+)" y="([\d.]+)"[^>]*text-anchor="(start|end)">([^<]+)</g)];
  expect(textos).toHaveLength(2);
  for (const [, x, y, anchor, texto] of textos) {
    const ancho = texto!.length * 16;
    const izquierda = Number(x) - (anchor === "end" ? ancho : 0);
    expect(izquierda).toBeGreaterThanOrEqual(0);
    expect(izquierda + ancho).toBeLessThanOrEqual(800);
    expect(Number(y) - 24).toBeGreaterThanOrEqual(0);
    expect(Number(y) + 8).toBeLessThanOrEqual(360);
  }
  expect(html).toContain('paint-order="stroke"');
});

it("la primera carga no monta efectos y siempre entrega el valor accesible final en es-BO", () => {
  const html = renderToStaticMarkup(<><Movimiento cambio="inicial" /><CifraAnimada valor={1234.56} /></>);
  expect(html).toContain(`class="solo-lector">${numero(1234.56, "USD")}</span>`);
  expect(html).toContain('aria-hidden="true"');
  expect(html).not.toContain('aria-live');
  expect(html).not.toContain('Suspense');
});

it.each([true, false])("reduce=%s conserva final accesible y solo anima texto oculto a lectores", async (reduce) => {
  control.reduce = reduce;
  const visible = { textContent: numero(1234.56, "USD") };
  const accesible = { textContent: numero(1234.56, "USD") };
  const celda = { dataset: { valor: "1234.56", previo: "100" }, querySelector: () => visible };
  const scope = { querySelectorAll: (selector: string) => selector === ".contador" ? [celda] : [] };
  renderToStaticMarkup(<Efecto raiz={{ current: { parentElement: scope } as unknown as HTMLSpanElement }}
    cambio="nuevo" graficos={false} destello={false} />);
  await vi.waitFor(() => expect(control.media).toBe(1));
  expect(control.tweens.length).toBe(reduce ? 0 : 1);
  if (!reduce) {
    (control.tweens[0]!.onUpdate as () => void)();
    expect(visible.textContent).toBe(numero(100, "USD"));
    expect(accesible.textContent).toBe(numero(1234.56, "USD"));
    (control.tweens[0]!.onComplete as () => void)();
  }
  expect(visible.textContent).toBe(numero(1234.56, "USD"));
  expect(efecto).toContain('limpiar();');
});

it("GSAP y su hook solo se importan dentro del módulo diferido, excluido Tracking", () => {
  const fuentes = import.meta.glob("../**/*.{ts,tsx}", { query: "?raw", import: "default", eager: true });
  for (const [ruta, fuente] of Object.entries(fuentes)) {
    if (ruta.includes("/tracking/") || ruta.endsWith("MovimientoEfecto.tsx")) continue;
    expect(String(fuente)).not.toMatch(/import\s+[^;\n]+\s+from\s+["'](?:gsap|@gsap\/react)["']/);
  }
  expect(movimiento).toContain('import("./MovimientoEfecto")');
  expect(efecto).toContain('import("gsap")');
  expect(efecto).not.toMatch(/from\s+["']gsap["']/);
});
