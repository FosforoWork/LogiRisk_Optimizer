import { useEffect, useRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import { Vector3 } from "three";
import type { Modelo } from "../modelo";
import type { Punto } from "../geo";
import { damping, encuadreGeneral, objetivoSeguimiento } from "../camara";
import type { ModoCamara } from "../camara";
interface Props {
  modelo: Modelo;
  camion: Punto & { rumbo: number };
  modo: ModoCamara;
  azimut: number;
  distancia: number;
  entrada: number;
}
export function CamaraSeguimiento(p: Props) {
  const { invalidate, size } = useThree();
  const foco = useRef(new Vector3());
  const primera = useRef(true);
  useEffect(() => invalidate(), [p, invalidate]);
  useFrame(({ camera }, dt) => {
    const general = encuadreGeneral(
      p.modelo.tramos.flatMap((t) => t.puntos),
      size.width / size.height,
    );
    const seguir = objetivoSeguimiento(p.camion, p.camion.rumbo, p.azimut, p.distancia);
    const mezcla = p.modo === "general" ? 0 : p.entrada;
    const posicion = new Vector3(general.posicion.x, general.posicion.y, general.posicion.z);
    posicion.lerp(new Vector3(seguir.posicion.x, seguir.posicion.y, seguir.posicion.z), mezcla);
    const destino = new Vector3(general.foco.x, general.foco.y, general.foco.z);
    destino.lerp(new Vector3(seguir.foco.x, seguir.foco.y, seguir.foco.z), mezcla);
    const reducir = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    // Un frame tras mucho tiempo pausado no debe saltarse la transición.
    const factor = reducir || primera.current ? 1 : damping(Math.min(dt, 0.05));
    camera.position.lerp(posicion, factor);
    foco.current.lerp(destino, factor);
    const arriba = new Vector3(0, 1, 0).lerp(
      new Vector3(general.arriba.x, 0, general.arriba.z), 1 - mezcla,
    ).normalize();
    camera.up.lerp(arriba, factor).normalize();
    camera.lookAt(foco.current);
    primera.current = false;
    if (
      camera.position.distanceTo(posicion) > 0.01 ||
      foco.current.distanceTo(destino) > 0.01
    ) {
      invalidate();
    }
  });
  return null;
}
