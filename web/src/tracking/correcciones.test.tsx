import { expect, it } from "vitest";
import { renderToString } from "react-dom/server";
import { Vector3 } from "three";
import fixture from "../fixtures/corredor";
import { generarCinta } from "./cinta";
import { barrerasCorredor, crearModelo } from "./modelo";
import { posicionEnPolilinea } from "./geo";
import { barreraVisible } from "./proximidad";
import { deduplicarAvisos } from "./Leyenda";
import { Camion } from "./escena/Camion";
import type { Datos } from "./datos";
import type { Episodio, Sobre, Pagina } from "../api/types";
const episodio: Episodio = {
  id_episodio: 1340, latitud: -17.78, longitud: -63.18,
  inicio: "2026-12-05T00:00:00-04:00", fin: "2026-12-06T00:00:00-04:00",
  abierto: true, n_filas: 1, duracion_d: 1, clase: "e",
};
it("respuesta nacional paginada sin asignación: dentro, fuera y borde inclusivo; proyecta a cinta", () => {
  const modelo = {
    local: ([x, z]: [number, number]) => ({ x, z }),
    tramos: [{ asignacion: [{ x: 0, z: 0 }, { x: 10, z: 0 }] }],
  } as ReturnType<typeof crearModelo>;
  const respuesta: Sobre<Pagina<Episodio>> = {
    sha256: "a".repeat(64), cobertura: { desde: null, hasta: null }, esquema: {},
    advertencias: ["exposición coincidente, no bloqueo confirmado"],
    datos: { filas: [0.5, 1, 1.001].map((latitud) => ({ ...episodio, longitud: 5, latitud })),
      total: 3, limit: 1000, offset: 0, hay_mas: false },
  };
  expect(barrerasCorredor(modelo, respuesta.datos.filas)).toEqual([{ x: 5, z: 0 }, { x: 5, z: 0 }]);
  expect(barrerasCorredor(modelo, respuesta.datos.filas, 400)).toEqual([]);
  expect(barreraVisible({ x: 0, z: 0 }, [{ x: 13, z: 0 }])).toBe(false);
  expect(barreraVisible({ x: 0, z: 0 }, [{ x: 14, z: 0 }])).toBe(true);
});
it("tira en giro 150°: pares esperados, mitra limitada, triángulos sin inversión y normales +Y", () => {
  const angulo = Math.PI * 150 / 180;
  const g = generarCinta([{ x: 0, z: 0 }, { x: 100, z: 0 },
    { x: 100 + 100 * Math.cos(angulo), z: 100 * Math.sin(angulo) }], 7);
  expect(g.vertices).toHaveLength(18);
  expect(g.indices).toHaveLength(12);
  expect(g.normales).toEqual(Array.from({ length: 6 }, () => [0, 1, 0]).flat());
  const puntos = Array.from({ length: 6 }, (_, i) => new Vector3(...g.vertices.slice(i * 3, i * 3 + 3) as [number, number, number]));
  expect(puntos[2]!.distanceTo(new Vector3(100, 0.15, 0))).toBeLessThanOrEqual(7.000001);
  for (let i = 0; i < g.indices.length; i += 3) {
    const [a, b, c] = g.indices.slice(i, i + 3).map((j) => puntos[j]!);
    expect(b!.clone().sub(a!).cross(c!.clone().sub(a!)).y).toBeGreaterThan(0);
  }
  // Los dos bordes no se cruzan: cada quad conserva ambos triángulos con área positiva.
  expect(generarCinta([{ x: 0, z: 0 }, { x: 0, z: 0 }], 7).indices).toEqual([]);
});
it("frente local +z rota a tangente +x y la cabina permanece delante de la caja", () => {
  const rumbo = posicionEnPolilinea([{ x: 0, z: 0 }, { x: 1000, z: 0 }], 0.5).rumbo;
  const frente = new Vector3(0, 0, 1).applyAxisAngle(new Vector3(0, 1, 0), rumbo);
  expect(frente.x).toBeCloseTo(1);
  expect(frente.z).toBeCloseTo(0);
  const html = renderToString(<Camion camion={{ ...episodio, id_camion: "SIM", t: episodio.inicio,
    distancia_m: 0, velocidad_kmh: 60, simulado: true, rotulo: "SIMULADO", lon: 0, lat: 0,
    x: 0, z: 0, rumbo }} elegido entrada={1} onSeleccion={() => {}} />);
  expect(html).toContain('position="0,0.7,2.2"');
  expect(html).toContain('position="0,1,-0.8"');
});
it.each([1, 100, 200, 317, 400])("tangente real en km %s coincide con rumbo y con cinta", (km) => {
  const datos = { geometria: fixture.geometria.datos, perfil: fixture.corredor.datos.perfil } as Datos;
  const modelo = crearModelo(datos), p = modelo.posicion(km), q = modelo.posicion(km + 0.00001);
  const l = Math.hypot(q.x - p.x, q.z - p.z);
  expect(l).toBeGreaterThan(0);
  expect(Math.sin(p.rumbo)).toBeCloseTo((q.x - p.x) / l, 5);
  expect(Math.cos(p.rumbo)).toBeCloseTo((q.z - p.z) / l, 5);
});
it("avisos normalizados por puntuación, acentos e inclusión conservan el más completo", () => {
  expect(deduplicarAvisos(["Exposición coincidente!", "EXPOSICION coincidente, no bloqueo confirmado.",
    "exposición coincidente", "API: fecha_fin es cota superior."])).toEqual([
    "EXPOSICION coincidente, no bloqueo confirmado.", "API: fecha_fin es cota superior.",
  ]);
});
