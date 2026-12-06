import type { Punto } from "./geo";
// Unidades estilizadas compartidas por geometría, cámara y pruebas.
export const ESCALA_CAMION = 1;
export const ANCHO_CAMION = 2.6 * ESCALA_CAMION;
export const ANCHO_CINTA = ANCHO_CAMION * 1.8;
/** Mitra limitada a dos semianchos; el muestreo corto no reduce el ancho. */
export function generarCinta(entrada: Punto[], ancho: number, altura = 0.15) {
  const puntos = entrada.filter((p, i) => !i || Math.hypot(p.x - entrada[i - 1]!.x, p.z - entrada[i - 1]!.z) > 1e-8);
  const vertices: number[] = [], indices: number[] = [], normales: number[] = [];
  const direcciones = puntos.slice(1).map((p, i) => {
    const a = puntos[i]!, longitud = Math.hypot(p.x - a.x, p.z - a.z);
    return { x: (p.x - a.x) / longitud, z: (p.z - a.z) / longitud, longitud };
  });
  if (!direcciones.length) return { vertices, indices, normales };
  puntos.forEach((p, i) => {
    const a = direcciones[Math.max(0, i - 1)]!, b = direcciones[Math.min(i, direcciones.length - 1)]!;
    const nx = -a.z - b.z, nz = a.x + b.x, l = Math.hypot(nx, nz);
    const x = l > 1e-8 ? nx / l : -b.z, z = l > 1e-8 ? nz / l : b.x;
    const coseno = Math.max(1e-8, x * -b.z + z * b.x);
    const offset = Math.min(ancho / 2 / coseno, ancho);
    vertices.push(p.x + x * offset, altura, p.z + z * offset, p.x - x * offset, altura, p.z - z * offset);
    normales.push(0, 1, 0, 0, 1, 0);
    if (i) {
      const n = i * 2;
      indices.push(n - 2, n, n - 1, n - 1, n, n + 1);
    }
  });
  return { vertices, indices, normales };
}
