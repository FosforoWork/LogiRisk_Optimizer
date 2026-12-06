import { expect, it } from "vitest";
import {
  proyectar,
  longitudes,
  posicionEnPolilinea,
  tramoEnKm,
  tamanoBarrera,
  colorRiesgo,
  limitar,
} from "./geo";
import { numero, hora } from "./formato";
const linea = [
  { x: 0, z: 0 },
  { x: 1000, z: 0 },
  { x: 1000, z: 1000 },
];
it("proyecta un ancla conocida y corrige longitud por coseno de latitud", () => {
  expect(proyectar([-63, -18], [-63, -18])).toEqual({ x: 0, z: -0 });
  expect(proyectar([-62, -18], [-63, -18]).x).toBeCloseTo(105752.8, 0);
  expect(proyectar([-63, -17], [-63, -18]).z).toBeCloseTo(-111195.08, 1);
});
it("longitud acumulada monótona con duplicados", () => {
  expect(longitudes([...linea, linea[2]!])).toEqual([0, 1000, 2000, 2000]);
});
it.each([
  [-1, 0, 0],
  [0, 0, 0],
  [0.5, 500, 0],
  [1, 1000, 0],
  [1.5, 1000, 500],
  [2, 1000, 1000],
  [99, 1000, 1000],
])("posición km %s", (km, x, z) => {
  expect(posicionEnPolilinea(linea, km)).toMatchObject({ x, z });
});
it("rumbo tangente y degeneradas sin NaN", () => {
  expect(posicionEnPolilinea(linea, 0.5).rumbo).toBeCloseTo(Math.PI / 2);
  expect(posicionEnPolilinea([], 10)).toEqual({ x: 0, z: 0, rumbo: 0 });
  expect(
    posicionEnPolilinea(
      [
        { x: 2, z: 3 },
        { x: 2, z: 3 },
      ],
      10,
    ),
  ).toEqual({ x: 2, z: 3, rumbo: 0 });
  expect(posicionEnPolilinea([{ x: 2, z: 3 }], 10)).toEqual({ x: 2, z: 3, rumbo: 0 });
});
it("lookup por intervalo semiabierto incluye el destino", () => {
  const perfil = [
    { id_tramo: "a", km_inicio: 0, km_fin: 1 },
    { id_tramo: "b", km_inicio: 1, km_fin: 2 },
  ];
  expect(tramoEnKm(perfil, 1)?.id_tramo).toBe("b");
  expect(tramoEnKm(perfil, 2)?.id_tramo).toBe("b");
  expect(tramoEnKm(perfil, -1)).toBeUndefined();
  expect(tramoEnKm(perfil, 3)).toBeUndefined();
  expect(tramoEnKm([], 0)).toBeUndefined();
});
it("riesgo gris con n insuficiente incluso índice alto y límites visuales", () => {
  expect(colorRiesgo(1, true)).toBe("#9AA7A0");
  expect(colorRiesgo(null, false)).toBe("#9AA7A0");
  expect(colorRiesgo(0, false)).toBe("#2bb5a0");
  expect(colorRiesgo(0.5, false)).toBe("#f2b705");
  expect(colorRiesgo(1, false)).toBe("#d64933");
  expect(tamanoBarrera(-1)).toBe(8);
  expect(tamanoBarrera(1e9)).toBe(30);
  const limitada = limitar(Array.from({ length: 6688 }, (_, i) => i));
  expect(limitada).toHaveLength(1500);
  expect(limitada[0]).toBe(0);
  expect(limitada.at(-1)).toBe(6687);
});
it("formato es-BO, null y hora fija Bolivia", () => {
  expect(numero(123.45, "km")).toBe("123,5 km");
  expect(numero(null)).toBe("sin dato");
  expect(numero(NaN)).toBe("sin dato");
  expect(hora("2026-12-05T12:00:00Z")).toContain("8:00:00");
  expect(hora("inválida")).toBe("hora no disponible");
});
