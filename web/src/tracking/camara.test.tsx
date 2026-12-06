import { expect, it } from "vitest";
import { renderToString } from "react-dom/server";
import {
  alternarModo,
  damping,
  encuadreGeneral,
  fraccionPantalla,
  objetivoSeguimiento,
  rotuloVisible,
} from "./camara";
import { Avisos, FranjaAvisos, Leyenda } from "./Leyenda";
import { ComposicionViaje } from "./ComposicionViaje";

it("persigue detrás y arriba, orientado al rumbo; mira hacia delante", () => {
  for (const rumbo of [0, Math.PI / 2, Math.PI, -1]) {
    const p = { x: 35, z: -80 };
    const { posicion, foco } = objetivoSeguimiento(p, rumbo);
    const adelante = { x: Math.sin(rumbo), z: Math.cos(rumbo) };
    expect((posicion.x - p.x) * adelante.x + (posicion.z - p.z) * adelante.z).toBeLessThan(0);
    expect(posicion.y).toBeGreaterThan(0);
    expect((foco.x - p.x) * adelante.x + (foco.z - p.z) * adelante.z).toBeGreaterThan(0);
  }
});
it("damping converge y no depende de la frecuencia de frames", () => {
  const integrar = (dt: number, n: number) => {
    let x = 0;
    for (let i = 0; i < n; i++) x += (100 - x) * damping(dt);
    return x;
  };
  expect(integrar(1 / 30, 30)).toBeCloseTo(integrar(1 / 144, 144), 10);
  expect(integrar(1 / 60, 60)).toBeGreaterThan(99);
  expect(integrar(1 / 60, 60)).toBeLessThan(100);
  expect(damping(0)).toBe(0);
});
it("encuadre contiene la polilínea incluso en formato vertical", () => {
  const puntos = [
    { x: -240, z: -80 },
    { x: 190, z: 100 },
    { x: 0, z: 10 },
  ];
  for (const aspecto of [0.5, 1, 2]) {
    const { posicion, foco } = encuadreGeneral(puntos, aspecto);
    const ajuste = encuadreGeneral(puntos, aspecto);
    expect(ajuste.ancho / ajuste.anchoVisible).toBeLessThanOrEqual(0.900001);
    expect(ajuste.alto / ajuste.altoVisible).toBeLessThanOrEqual(0.900001);
    expect(Math.max(ajuste.ancho / ajuste.anchoVisible, ajuste.alto / ajuste.altoVisible)).toBeCloseTo(0.9);
    expect(posicion.y).toBeGreaterThan(foco.y);
  }
});
it("alternancia reversible, visibilidad local y camión de al menos 8% del canvas", () => {
  expect(alternarModo("seguir")).toBe("general");
  expect(alternarModo(alternarModo("seguir"))).toBe("seguir");
  expect(rotuloVisible({ x: 0, z: 0 }, { x: 10, z: 10 })).toBe(true);
  expect(rotuloVisible({ x: 0, z: 0 }, { x: 36, z: 0 })).toBe(false);
  expect(fraccionPantalla(4, Math.hypot(40, 28))).toBeGreaterThanOrEqual(0.08);
});
it("SSR coloca escena, controles y lectura en orden y mantiene una franja", () => {
  const html = renderToString(
    <ComposicionViaje
      escena={<div>CANVAS</div>}
      controles={<div>CONTROLES</div>}
      lectura={<h2>Lectura del momento</h2>}
    />,
  );
  expect(html.indexOf("CANVAS")).toBeLessThan(html.indexOf("CONTROLES"));
  expect(html.indexOf("CONTROLES")).toBeLessThan(html.indexOf("Lectura del momento"));
  const franja = renderToString(<FranjaAvisos />);
  for (const texto of ["SIMULADO", "NO verificada", "escala estilizada"]) {
    expect(franja.split(texto)).toHaveLength(2);
  }
});
it("un detalle cerrado deduplica avisos y abre ante críticos; leyenda sin hex", () => {
  const html = renderToString(<Avisos advertencias={["aviso API", "aviso API"]} />);
  expect(html.match(/<details/g)).toHaveLength(1);
  expect(html).not.toContain("open=");
  expect(html.match(/aviso API/g)).toHaveLength(1);
  expect(renderToString(<Avisos advertencias={["Error crítico de la API"]} />)).toContain(
    "open=",
  );
  expect(renderToString(<Leyenda />)).not.toMatch(/#[\da-f]{6}/i);
});
