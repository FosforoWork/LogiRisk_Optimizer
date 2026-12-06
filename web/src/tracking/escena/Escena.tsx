import { barreraVisible } from "../proximidad";
import { Cinta, Carretera } from "./Cinta";
import { Camion } from "./Camion";
import { Rotulo3D } from "./Rotulo3D";
import { Barreras } from "./Barreras";
import { useEffect, useRef, useState } from "react";
import { Canvas, useThree } from "@react-three/fiber";
import type { Modelo, CamionEscena } from "../modelo";
import type { Punto } from "../geo";
import { CamaraSeguimiento } from "./CamaraSeguimiento";
import { ANCHO_CINTA } from "../cinta";
import { alternarModo, encuadreGeneral, rotuloVisible } from "../camara";
import type { ModoCamara } from "../camara";
import { Fallback2D, LimiteEscena } from "../Fallback";

export default function Escena({
  modelo,
  camiones,
  barreras,
  alternativa,
  seleccionado,
  onSeleccion,
  reproduciendo,
  entrada,
}: {
  modelo: Modelo;
  camiones: CamionEscena[];
  barreras: Punto[];
  alternativa: Punto[];
  seleccionado: string;
  onSeleccion: (id: string) => void;
  reproduciendo: boolean;
  entrada: number;
}) {
  const [perdido, setPerdido] = useState(false);
  const [azimut, setAzimut] = useState(0),
    [distancia, setDistancia] = useState(40);
  const [modo, setModo] = useState<ModoCamara>("seguir");
  const elegido = camiones.find((c) => c.id_camion === seleccionado) ?? modelo.posicion(0);
  const arrastre = useRef<number | null>(null);
  const [disponible] = useState(() => {
    try {
      const c = document.createElement("canvas");
      const gl = c.getContext("webgl2");
      if (!gl) return false;
      gl.getExtension("WEBGL_lose_context")?.loseContext();
      return true;
    } catch {
      return false;
    }
  });
  const fallback = (
    <Fallback2D
      modelo={modelo}
      camiones={camiones}
      barreras={barreras}
      alternativa={alternativa}
    />
  );
  const zoom = (delta: number) => setDistancia((d) => Math.max(36, Math.min(48, d + delta)));
  const ultimo = useRef<(() => void) | null>(null);
  useEffect(() => () => ultimo.current?.(), []);
  if (perdido || !disponible) return fallback;
  return (
    <LimiteEscena fallback={fallback}>
      <div
        className="tracking-escena"
        role="img"
        aria-label="Tracking 3D SIMULADO. Ruta plana NO verificada, escala estilizada. Flechas para girar; más y menos para acercar."
        tabIndex={0}
        onKeyDown={(e) => {
          if (e.key === "Escape") {
            setAzimut(0);
            setDistancia(40);
            setModo("seguir");
          }
          if (e.key.toLowerCase() === "v") setModo(alternarModo(modo));
          if (
            ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "+", "-", "="].includes(e.key)
          ) {
            e.preventDefault();
            if (e.key === "ArrowLeft" || e.key === "ArrowRight")
              setAzimut((a) => a + (e.key === "ArrowLeft" ? -0.15 : 0.15));
            else zoom(["+", "=", "ArrowUp"].includes(e.key) ? -2 : 2);
          }
        }}
        onPointerDown={(e) => {
          if ((e.target as HTMLElement).closest("button")) return;
          arrastre.current = e.clientX;
          e.currentTarget.setPointerCapture(e.pointerId);
        }}
        onPointerUp={() => {
          arrastre.current = null;
        }}
        onPointerCancel={() => {
          arrastre.current = null;
        }}
        onPointerMove={(e) => {
          if (arrastre.current !== null) {
            const delta = e.clientX - arrastre.current;
            arrastre.current = e.clientX;
            setAzimut((a) => a + delta * 0.008);
          }
        }}
        onWheel={(e) => zoom(e.deltaY * 0.1)}
      >
        <Canvas
          dpr={[1, 2]}
          frameloop={reproduciendo || entrada < 1 ? "always" : "demand"}
          camera={{ near: 0.1, far: 3000, fov: 50 }}
          onCreated={({ gl }) => {
            const canvas = gl.domElement;
            const perder = (e: Event) => {
              e.preventDefault();
              setPerdido(true);
            };
            canvas.addEventListener("webglcontextlost", perder);
            ultimo.current = () => canvas.removeEventListener("webglcontextlost", perder);
          }}
          fallback={<AlternativaCanvas />}
        >
          <color attach="background" args={["#14202A"]} />
          <ambientLight intensity={0.7} />
          <directionalLight position={[100, 200, 100]} intensity={1} />
          <CamaraSeguimiento
            modelo={modelo}
            camion={elegido}
            modo={modo}
            azimut={azimut}
            distancia={distancia}
            entrada={entrada}
          />
          <fog attach="fog" args={["#14202A", 90, modo === "general" ? 1800 : 320]} />
          <gridHelper args={[1600, 160, "#344954", "#23343f"]} position={[0, 0.02, 0]} />
          <mesh rotation={[-Math.PI / 2, 0, 0]}>
            <planeGeometry args={[1500, 1500]} />
            <meshStandardMaterial color="#14202A" />
          </mesh>
          <Corredor modelo={modelo} general={modo === "general"} />
          {alternativa.length > 1 && (
            <>
              <Cinta puntos={alternativa} color="#2BB5A0" ancho={4} />
              {rotuloVisible(alternativa[0]!, elegido) && (
                <Rotulo3D
                  texto="Alternativa del corte"
                  posicion={[alternativa[0]!.x, 6, alternativa[0]!.z]}
                />
              )}
            </>
          )}
          <Barreras barreras={barreras.filter((p) => barreraVisible(p, camiones))} elegido={elegido} />
          {camiones.map((c) => (
            <group key={c.id_camion}>
              <Camion
                camion={c}
                elegido={c.id_camion === seleccionado}
                entrada={entrada}
                onSeleccion={() => onSeleccion(c.id_camion)}
              />
              {entrada >= 0.7 && c.id_camion === seleccionado && (
                <Rotulo3D texto={`${c.id_camion} SIMULADO`} posicion={[c.x, 9, c.z]} />
              )}
            </group>
          ))}
        </Canvas>
        <button className="tracking-modo" onClick={() => setModo(alternarModo(modo))}>
          {modo === "seguir" ? "Vista general" : "Seguir camión"}
        </button>
        <p className="tracking-leyenda">
          Arrastra para girar · rueda / + / − para zoom · flechas para cámara · V cambia vista · Escape restablece seguimiento.
          Selección alternativa disponible también fuera de la escena.
        </p>
      </div>
    </LimiteEscena>
  );
}

export function AlternativaCanvas() {
  return <span>Escena 3D del viaje simulado; alternativa textual en 'Lectura del momento'</span>;
}

function Corredor({ modelo, general }: { modelo: Modelo; general: boolean }) {
  const { size } = useThree();
  const ajuste = encuadreGeneral(modelo.tramos.flatMap((t) => t.puntos), size.width / size.height);
  const ancho = general ? Math.max(ANCHO_CINTA, ajuste.anchoVisible * 6 / size.width) : ANCHO_CINTA;
  return modelo.tramos.map((t, i) => (
    <Carretera key={t.id} puntos={t.puntos} color={t.color} ancho={ancho} altura={0.15 + i * 0.002} />
  ));
}
