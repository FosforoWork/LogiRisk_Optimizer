import { useEffect, useMemo } from "react";
import * as THREE from "three";
export function Rotulo3D({
  texto,
  posicion,
}: {
  texto: string;
  posicion: [number, number, number];
}) {
  const textura = useMemo(() => {
    const canvas = document.createElement("canvas");
    canvas.width = 1024;
    canvas.height = 128;
    const ctx = canvas.getContext("2d");
    if (ctx) {
      ctx.clearRect(0, 0, 1024, 128);
      ctx.strokeStyle = "#080e12";
      ctx.lineWidth = 9;
      ctx.fillStyle = "#EEF1EC";
      ctx.font = "72px sans-serif";
      ctx.strokeText(texto, 16, 80, 992);
      ctx.fillText(texto, 16, 80, 992);
    }
    const texture = new THREE.CanvasTexture(canvas);
    texture.colorSpace = THREE.SRGBColorSpace;
    return texture;
  }, [texto]);
  useEffect(() => () => textura.dispose(), [textura]);
  return (
    <sprite position={posicion} scale={[24, 3, 1]}>
      <spriteMaterial map={textura} transparent sizeAttenuation depthTest={false} />
    </sprite>
  );
}
