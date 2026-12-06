import type { Coordenada, Perfil } from "../api/tracking";
export interface Punto {
  x: number;
  z: number;
}
const R = 6371008.8;
/** Proyección equirectangular local en metros; z positivo hacia el sur. */
export function proyectar([lon, lat]: Coordenada, [lon0, lat0]: Coordenada): Punto {
  return {
    x: ((R * (lon - lon0) * Math.PI) / 180) * Math.cos((lat0 * Math.PI) / 180),
    z: (-R * (lat - lat0) * Math.PI) / 180,
  };
}
export function longitudes(puntos: Punto[]): number[] {
  return puntos
    .map((p, i) => (i ? Math.hypot(p.x - puntos[i - 1]!.x, p.z - puntos[i - 1]!.z) : 0))
    .reduce<number[]>((a, d) => [...a, (a.at(-1) ?? 0) + d], []);
}
export function posicionEnPolilinea(
  puntos: Punto[],
  km: number,
  acumulada = longitudes(puntos),
): Punto & { rumbo: number } {
  if (!puntos.length) return { x: 0, z: 0, rumbo: 0 };
  const distancia = Math.max(
    0,
    Math.min(Number.isFinite(km) ? km * 1000 : 0, acumulada.at(-1) ?? 0),
  );
  let i = 1;
  while (i < puntos.length - 1 && acumulada[i]! < distancia) i++;
  const a = puntos[Math.max(0, i - 1)]!,
    b = puntos[i] ?? a;
  const longitud = (acumulada[i] ?? 0) - (acumulada[i - 1] ?? 0);
  const f = longitud > 0 ? (distancia - acumulada[i - 1]!) / longitud : 0;
  return {
    x: a.x + (b.x - a.x) * f,
    z: a.z + (b.z - a.z) * f,
    rumbo: Math.atan2(b.x - a.x, b.z - a.z),
  };
}
export function tramoEnKm(
  perfil: Pick<Perfil, "km_inicio" | "km_fin" | "id_tramo">[],
  km: number,
) {
  if (!perfil.length || !Number.isFinite(km)) return undefined;
  return perfil.find(
    (p, i) =>
      km >= p.km_inicio && (km < p.km_fin || (i === perfil.length - 1 && km <= p.km_fin)),
  );
}
export function tamanoBarrera(bufferM: number) {
  return Math.max(8, Math.min(30, Math.sqrt(Math.max(0, bufferM))));
}
export function colorRiesgo(indice: number | null, insuficiente: boolean): string {
  if (insuficiente || indice === null) return "#9AA7A0";
  const f = Math.max(0, Math.min(1, indice));
  const a = f < 0.5 ? [43, 181, 160] : [242, 183, 5];
  const b = f < 0.5 ? [242, 183, 5] : [214, 73, 51];
  const t = f < 0.5 ? f * 2 : (f - 0.5) * 2;
  return (
    "#" +
    a
      .map((v, i) =>
        Math.round(v + (b[i]! - v) * t)
          .toString(16)
          .padStart(2, "0"),
      )
      .join("")
  );
}
export function limitar<T>(puntos: T[], maximo = 1500): T[] {
  if (puntos.length <= maximo) return puntos;
  return Array.from(
    { length: maximo },
    (_, i) => puntos[Math.round((i * (puntos.length - 1)) / (maximo - 1))]!,
  );
}
