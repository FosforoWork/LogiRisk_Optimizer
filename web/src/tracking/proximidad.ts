import type { Punto } from "./geo";
export function cercano(p: Punto, linea: Punto[]) {
  let punto: Punto = linea[0] ?? { x: 0, z: 0 };
  let distancia = linea.length ? Math.hypot(p.x - punto.x, p.z - punto.z) : Infinity;
  for (let i = 1; i < linea.length; i++) {
    const a = linea[i - 1]!, b = linea[i]!;
    const dx = b.x - a.x, dz = b.z - a.z;
    const l2 = dx * dx + dz * dz;
    const f = l2 ? Math.max(0, Math.min(1, ((p.x - a.x) * dx + (p.z - a.z) * dz) / l2)) : 0;
    const q = { x: a.x + dx * f, z: a.z + dz * f };
    const d = Math.hypot(p.x - q.x, p.z - q.z);
    if (d < distancia) { distancia = d; punto = q; }
  }
  return { punto, distancia };
}
export function barreraVisible(p: Punto, camiones: Punto[], minimo = 14) {
  return camiones.every((c) => Math.hypot(c.x - p.x, c.z - p.z) >= minimo);
}
