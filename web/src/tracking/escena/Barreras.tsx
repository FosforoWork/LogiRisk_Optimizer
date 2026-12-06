import type { Punto } from "../geo";
import { rotuloVisible } from "../camara";
import { Rotulo3D } from "./Rotulo3D";
export function Barreras({ barreras, elegido }: { barreras: Punto[]; elegido: Punto }) {
  return (
    <>
      {barreras.map((p, i) => (
        <group key={i} position={[p.x, 0, p.z]}>
          <mesh position={[0, 2.5, 0]}>
            <boxGeometry args={[9, 5, 1]} />
            <meshStandardMaterial color="#F2B705" />
          </mesh>
          {[-3, 0, 3].map((x) => (
            <mesh key={x} position={[x, 2.5, 0.6]} rotation={[0, 0, -0.4]}>
              <boxGeometry args={[1.2, 5, 0.2]} />
              <meshBasicMaterial color="#080e12" />
            </mesh>
          ))}
          {rotuloVisible(p, elegido) && (
            <Rotulo3D texto="exposición coincidente" posicion={[0, 8, 0]} />
          )}
        </group>
      ))}
    </>
  );
}
