import type { CamionEscena } from "../modelo";
import { ESCALA_CAMION } from "../cinta";
export function Camion({
  camion,
  elegido,
  entrada,
  onSeleccion,
}: {
  camion: CamionEscena;
  elegido: boolean;
  entrada: number;
  onSeleccion: () => void;
}) {
  return (
    <group
      position={[camion.x, 0.95, camion.z]}
      rotation={[0, camion.rumbo, 0]}
      scale={ESCALA_CAMION * Math.max(0.001, (entrada - 0.7) / 0.3)}
      onClick={(e) => {
        e.stopPropagation();
        onSeleccion();
      }}
    >
      <mesh position={[0, 1, -0.8]}>
        <boxGeometry args={[2, 2, 4]} />
        <meshStandardMaterial color={elegido ? "#F2B705" : "#EEF1EC"} />
      </mesh>
      <mesh position={[0, 0.7, 2.2]}>
        <boxGeometry args={[2, 1.6, 1.8]} />
        <meshStandardMaterial color="#2BB5A0" />
      </mesh>
      {[-1.1, 1.1].flatMap((x) =>
        [-2, 1.9].map((z) => (
          <mesh key={`${x}-${z}`} position={[x, -0.25, z]} rotation={[0, 0, Math.PI / 2]}>
            <cylinderGeometry args={[0.55, 0.55, 0.4, 8]} />
            <meshStandardMaterial color="#080e12" />
          </mesh>
        )),
      )}
      <mesh position={[0, -0.4, -5]}>
        <boxGeometry args={[0.7, 0.05, 3]} />
        <meshBasicMaterial color="#9AA7A0" transparent opacity={0.25} />
      </mesh>
    </group>
  );
}
