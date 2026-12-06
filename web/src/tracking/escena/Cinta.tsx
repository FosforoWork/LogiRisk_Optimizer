import { useEffect, useMemo } from "react";
import * as THREE from "three";
import type { Punto } from "../geo";
import { ANCHO_CINTA, generarCinta } from "../cinta";
export function Cinta({ puntos, color, ancho = ANCHO_CINTA, altura = 0.15 }: {
  puntos: Punto[];
  color: string;
  ancho?: number;
  altura?: number;
}) {
  const geometria = useMemo(() => {
    const { vertices, indices, normales } = generarCinta(puntos, ancho, altura);
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.Float32BufferAttribute(vertices, 3));
    geometry.setAttribute("normal", new THREE.Float32BufferAttribute(normales, 3));
    geometry.setIndex(indices);
    return geometry;
  }, [puntos, ancho, altura]);
  useEffect(() => () => geometria.dispose(), [geometria]);
  return (
    <mesh geometry={geometria}>
      <meshBasicMaterial color={color} toneMapped={false} polygonOffset polygonOffsetFactor={-1} polygonOffsetUnits={-1} />
    </mesh>
  );
}

// Bordes claros y eje tenue dejan visible el relleno de riesgo.
export function Carretera({ puntos, color, ancho, altura }: {
  puntos: Punto[]; color: string; ancho: number; altura: number;
}) {
  return <>
    <Cinta puntos={puntos} color="#81939b" ancho={ancho * 1.06} altura={altura} />
    <Cinta puntos={puntos} color={color} ancho={ancho} altura={altura + 0.01} />
    <Cinta puntos={puntos} color="#a7b4ad" ancho={ancho * 0.025} altura={altura + 0.02} />
  </>;
}
