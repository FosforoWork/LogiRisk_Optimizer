import { cercano } from "./proximidad";
import type { Episodio } from "../api/types";
import type { Datos } from "./datos";
import type { Muestra } from "../api/tracking";
import { limitar, proyectar, longitudes, posicionEnPolilinea, colorRiesgo } from "./geo";
import type { Punto } from "./geo";
export function crearModelo(datos: Datos) {
  const features = datos.geometria.geojson.features;
  const todas = features.flatMap((f) => f.geometry.coordinates);
  const ancla = todas[0] ?? [0, 0];
  const puntos = todas.map((c) => proyectar(c, ancla));
  const centro = {
    x: (Math.min(...puntos.map((p) => p.x)) + Math.max(...puntos.map((p) => p.x))) / 2 || 0,
    z: (Math.min(...puntos.map((p) => p.z)) + Math.max(...puntos.map((p) => p.z))) / 2 || 0,
  };
  const local = (c: [number, number]) => {
    const p = proyectar(c, ancla);
    return { x: (p.x - centro.x) / 1000, z: (p.z - centro.z) / 1000 };
  };
  const tramos = features.map((f) => {
    const perfil = datos.perfil.find((p) => p.id_tramo === f.properties.id_tramo);
    const linea = limitar(
      f.geometry.coordinates,
      Math.max(2, Math.floor(1490 / Math.max(1, features.length))),
    ).map(local);
    return {
      id: f.properties.id_tramo,
      puntos: linea,
      asignacion: f.geometry.coordinates.map(local),
      acumulada: longitudes(linea),
      perfil,
      color: colorRiesgo(perfil?.indice ?? null, perfil?.n_insuficiente ?? true),
    };
  });
  const posicion = (km: number) => {
    const tramo =
      tramos.find((t) => t.perfil && km >= t.perfil.km_inicio && km < t.perfil.km_fin) ??
      (km <= 0 ? tramos[0] : tramos.at(-1));
    if (!tramo) return { x: 0, z: 0, rumbo: 0 };
    const p = tramo.perfil;
    const fraccion =
      p && p.km_fin > p.km_inicio
        ? Math.max(0, Math.min(1, (km - p.km_inicio) / (p.km_fin - p.km_inicio)))
        : 0;
    // La unidad de escena es km proyectado. posicionEnPolilinea recibe km sobre unidades métricas.
    return posicionEnPolilinea(
      tramo.puntos,
      (fraccion * (tramo.acumulada.at(-1) ?? 0)) / 1000,
      tramo.acumulada,
    );
  };
  return { tramos, local, posicion, centro, ancla };
}
export type Modelo = ReturnType<typeof crearModelo>;
export function camionesEscena(modelo: Modelo, muestras: Muestra[]) {
  return muestras.map((m) => ({
    ...m,
    ...modelo.posicion(m.distancia_m / 1000),
    ...(m.estado !== undefined ? modelo.local([m.lon, m.lat]) : {}),
  }));
}
export function episodiosEnInstante(datos: Datos, t: string) {
  // Solo se conocen activos del corte; nunca reconstruimos episodios ausentes.
  return datos.corte.datos.activos.filter(
    (e) =>
      +new Date(e.inicio) <= +new Date(t) && (e.abierto || +new Date(e.fin) > +new Date(t)),
  );
}
export type CamionEscena = Muestra & Punto & { rumbo: number };

/** El endpoint nacional no incluye id_tramo: distancia en km de escena, buffer en metros. */
export function barrerasCorredor(modelo: Modelo, activos: Episodio[], bufferM = 1000) {
  return activos.flatMap((e) => {
    const p = modelo.local([e.longitud, e.latitud]);
    const candidatos = modelo.tramos.map((t) => cercano(p, t.asignacion));
    const mejor = candidatos.sort((a, b) => a.distancia - b.distancia)[0];
    return mejor && mejor.distancia * 1000 <= bufferM + 1e-6 ? [mejor.punto] : [];
  });
}
