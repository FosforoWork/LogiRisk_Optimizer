import type { Punto } from "./geo";
export type ModoCamara = "seguir" | "general";
export const alternarModo = (modo: ModoCamara): ModoCamara =>
  modo === "seguir" ? "general" : "seguir";
export const damping = (dt: number, rapidez = 6) => 1 - Math.exp(-rapidez * Math.max(0, dt));
export function objetivoSeguimiento(p: Punto, rumbo: number, azimut = 0, distancia = 40) {
  return {
    posicion: {
      x: p.x - Math.sin(rumbo + azimut) * distancia,
      y: distancia * 0.7,
      z: p.z - Math.cos(rumbo + azimut) * distancia,
    },
    foco: { x: p.x + Math.sin(rumbo) * 24, y: 1, z: p.z + Math.cos(rumbo) * 24 },
  };
}
export function encuadreGeneral(puntos: Punto[], aspecto = 1, fov = 50) {
  const xs = puntos.map((p) => p.x);
  const zs = puntos.map((p) => p.z);
  const x = (Math.min(...xs) + Math.max(...xs)) / 2 || 0;
  const z = (Math.min(...zs) + Math.max(...zs)) / 2 || 0;
  // Eje largo del corredor horizontal en pantalla, vista cenital sin perspectiva lateral.
  const primero = puntos[0] ?? { x: 0, z: 0 }, ultimo = puntos.at(-1) ?? primero;
  const angulo = Math.atan2(ultimo.z - primero.z, ultimo.x - primero.x);
  const derecha = { x: Math.cos(angulo), z: Math.sin(angulo) };
  const arriba = { x: derecha.z, y: 0, z: -derecha.x };
  const u = puntos.map((p) => (p.x - x) * derecha.x + (p.z - z) * derecha.z);
  const v = puntos.map((p) => (p.x - x) * arriba.x + (p.z - z) * arriba.z);
  const ancho = Math.max(1, Math.max(...u) - Math.min(...u));
  const alto = Math.max(1, Math.max(...v) - Math.min(...v));
  const tangente = Math.tan(fov * Math.PI / 360);
  const distancia = Math.max(ancho / aspecto, alto) / (2 * tangente * 0.9);
  const centroU = (Math.max(...u) + Math.min(...u)) / 2 || 0;
  const centroV = (Math.max(...v) + Math.min(...v)) / 2 || 0;
  const foco = { x: x + centroU * derecha.x + centroV * arriba.x, y: 0,
    z: z + centroU * derecha.z + centroV * arriba.z };
  return { posicion: { ...foco, y: distancia }, foco, arriba, ancho, alto,
    anchoVisible: 2 * distancia * tangente * aspecto, altoVisible: 2 * distancia * tangente };

}
export const rotuloVisible = (a: Punto, b: Punto, radio = 35) =>
  Math.hypot(a.x - b.x, a.z - b.z) < radio;
export const fraccionPantalla = (altura: number, distancia: number, fov = 50) =>
  altura / (2 * distancia * Math.tan((fov * Math.PI) / 360));
