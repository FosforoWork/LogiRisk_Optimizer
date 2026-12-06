import { expect, it } from "vitest";
import { renderToString } from "react-dom/server";
import { PerspectiveCamera, Vector3 } from "three";
import fixture from "../fixtures/corredor";
import type { Datos } from "./datos";
import { crearModelo } from "./modelo";
import { ANCHO_CAMION, ANCHO_CINTA, generarCinta } from "./cinta";
import { encuadreGeneral, objetivoSeguimiento } from "./camara";
import { AlternativaCanvas } from "./escena/Escena";

it("ancho estilizado 1.8 camiones incluso con muestreo de 10 m", () => {
  expect(ANCHO_CINTA / ANCHO_CAMION).toBeCloseTo(1.8);
  const g = generarCinta([{ x: 0, z: 0 }, { x: 0, z: 0.01 }], ANCHO_CINTA);
  expect(Math.abs(g.vertices[0]! - g.vertices[3]!)).toBeCloseTo(ANCHO_CINTA);
});
it("persecución alineada y alzada, tamaño nominal 10–14% y espacio delantero ≥60%", () => {
  for (const rumbo of [0, 1, Math.PI, -2]) {
    const p = { x: 10, z: 30 };
    const { posicion, foco } = objetivoSeguimiento(p, rumbo);
    const dx = posicion.x - p.x, dz = posicion.z - p.z;
    expect(dx * Math.cos(rumbo) - dz * Math.sin(rumbo)).toBeCloseTo(0);
    expect(dx * Math.sin(rumbo) + dz * Math.cos(rumbo)).toBeCloseTo(-40);
    const camera = new PerspectiveCamera(50, 1.6, 0.1, 3000);
    camera.position.set(posicion.x, posicion.y, posicion.z);
    camera.lookAt(foco.x, foco.y, foco.z);
    camera.updateMatrixWorld();
    const vertices = [-1.3, 1.3].flatMap((x) => [-0.8, 2].flatMap((y) => [-2.8, 3.1].map((z) =>
      new Vector3(x, y, z).applyAxisAngle(new Vector3(0, 1, 0), rumbo)
        .add(new Vector3(p.x, 0.95, p.z)).project(camera).y,
    )));
    const altoReal = (Math.max(...vertices) - Math.min(...vertices)) / 2;
    expect(altoReal).toBeGreaterThanOrEqual(0.10);
    expect(altoReal).toBeLessThanOrEqual(0.14);
    const centro = new Vector3(p.x, 1, p.z).project(camera);
    expect(Math.abs(centro.x)).toBeLessThan(0.001);
    expect((1 - centro.y) / 2).toBeGreaterThanOrEqual(0.6);
  }
});
it("corredor real proyectado ocupa 80–90% del ancho en canvas horizontal", () => {
  const modelo = crearModelo({ geometria: fixture.geometria.datos, perfil: fixture.corredor.datos.perfil } as Datos);
  const puntos = modelo.tramos.flatMap((t) => t.puntos);
  for (const aspecto of [1, 970 / 600, 2]) {
    const ajuste = encuadreGeneral(puntos, aspecto);
    expect(ajuste.ancho / ajuste.anchoVisible).toBeGreaterThanOrEqual(0.8);
    expect(ajuste.ancho / ajuste.anchoVisible).toBeLessThanOrEqual(0.900001);
    expect(ajuste.alto / ajuste.altoVisible).toBeLessThanOrEqual(0.900001);
  }
});
it("alternativa interna de Canvas es neutra, sin anunciar fallo ni fallback 2D", () => {
  const html = renderToString(<AlternativaCanvas />);
  expect(html).toContain("Escena 3D del viaje simulado");
  expect(html).not.toMatch(/role="status"|tracking-fallback|WebGL no disponible|contexto perdido/);
});
