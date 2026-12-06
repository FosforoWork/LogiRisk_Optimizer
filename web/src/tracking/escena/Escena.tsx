import { useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import type { Modelo, CamionEscena } from '../modelo';
import type { Punto } from '../geo';
import { tamanoBarrera } from '../geo';
import { Fallback2D, LimiteEscena } from '../Fallback';

function Cinta({ puntos, color, ancho = 1.4 }: { puntos: Punto[]; color: string; ancho?: number }) {
  const geometria = useMemo(() => {
    const izq: THREE.Vector2[] = [], der: THREE.Vector2[] = [];
    puntos.forEach((p, i) => {
      const a = puntos[Math.max(0, i - 1)]!, b = puntos[Math.min(puntos.length - 1, i + 1)]!;
      const l = Math.hypot(b.x - a.x, b.z - a.z) || 1;
      const dx = -(b.z - a.z) / l * ancho / 2, dz = (b.x - a.x) / l * ancho / 2;
      izq.push(new THREE.Vector2(p.x + dx, -p.z - dz)); der.push(new THREE.Vector2(p.x - dx, -p.z + dz));
    });
    const shape = new THREE.Shape([...izq, ...der.reverse()]);
    return new THREE.ExtrudeGeometry(shape, { depth: .25, bevelEnabled: false, steps: 1 });
  }, [puntos, ancho]);
  useEffect(() => () => geometria.dispose(), [geometria]);
  return <mesh geometry={geometria} rotation={[-Math.PI / 2, 0, 0]} position={[0, .1, 0]}><meshStandardMaterial color={color} roughness={1} /></mesh>;
}
function Rotulo3D({ texto, posicion }: { texto: string; posicion: [number, number, number] }) {
  const textura = useMemo(() => {
    const canvas = document.createElement('canvas'); canvas.width = 1024; canvas.height = 128;
    const ctx = canvas.getContext('2d');
    if (ctx) { ctx.fillStyle = '#14202A'; ctx.fillRect(0, 0, 1024, 128); ctx.fillStyle = '#EEF1EC'; ctx.font = '40px sans-serif'; ctx.fillText(texto, 16, 80, 992); }
    return new THREE.CanvasTexture(canvas);
  }, [texto]);
  useEffect(() => () => textura.dispose(), [textura]);
  return <sprite position={posicion} scale={[34, 4.25, 1]}><spriteMaterial map={textura} depthTest={false} /></sprite>;
}
function Camion({ camion, elegido, entrada, onSeleccion }: { camion: CamionEscena; elegido: boolean; entrada: number; onSeleccion: () => void }) {
  return <group position={[camion.x, .8, camion.z]} rotation={[0, camion.rumbo, 0]} scale={Math.max(.001, (entrada - .7) / .3)} onClick={e => { e.stopPropagation(); onSeleccion(); }}>
    <mesh position={[0, 1, -.8]}><boxGeometry args={[2, 2, 4]} /><meshStandardMaterial color={elegido ? '#F2B705' : '#EEF1EC'} /></mesh>
    <mesh position={[0, .7, 2.2]}><boxGeometry args={[2, 1.6, 1.8]} /><meshStandardMaterial color="#2BB5A0" /></mesh>
    {[-1.1, 1.1].flatMap(x => [-2, 1.9].map(z => <mesh key={`${x}-${z}`} position={[x, -.25, z]} rotation={[0, 0, Math.PI / 2]}><cylinderGeometry args={[.55, .55, .4, 8]} /><meshStandardMaterial color="#080e12" /></mesh>))}
    <mesh position={[0, -.4, -5]}><boxGeometry args={[.7, .05, 3]} /><meshBasicMaterial color="#9AA7A0" transparent opacity={.25} /></mesh>
  </group>;
}
function Camara({ azimut, distancia, entrada, inicio }: { azimut: number; distancia: number; entrada: number; inicio: Punto }) {
  const { invalidate } = useThree();
  useEffect(() => invalidate(), [azimut, distancia, entrada, invalidate]);
  useFrame(({ camera }) => {
    const foco = new THREE.Vector3(inicio.x * entrada, 0, inicio.z * entrada);
    camera.position.set(foco.x + Math.sin(azimut) * distancia, distancia * .85, foco.z + Math.cos(azimut) * distancia);
    camera.lookAt(foco);
  });
  return null;
}
export default function Escena({ modelo, camiones, barreras, alternativa, seleccionado, onSeleccion, reproduciendo, entrada }: { modelo: Modelo; camiones: CamionEscena[]; barreras: Punto[]; alternativa: Punto[]; seleccionado: string; onSeleccion: (id: string) => void; reproduciendo: boolean; entrada: number }) {
  const [perdido, setPerdido] = useState(false);
  const [azimut, setAzimut] = useState(.7), [distancia, setDistancia] = useState(230);
  const arrastre = useRef<number | null>(null);
  const [disponible] = useState(() => { try { const c = document.createElement('canvas'); const gl = c.getContext('webgl2'); if (!gl) return false; gl.getExtension('WEBGL_lose_context')?.loseContext(); return true; } catch { return false; } });
  const fallback = <Fallback2D modelo={modelo} camiones={camiones} barreras={barreras} alternativa={alternativa} />;
  const zoom = (delta: number) => setDistancia(d => Math.max(20, Math.min(650, d + delta)));
  const ultimo = useRef<(() => void) | null>(null);
  useEffect(() => () => ultimo.current?.(), []);
  if (perdido || !disponible) return fallback;
  return <LimiteEscena fallback={fallback}><div className="tracking-escena" role="img" aria-label="Tracking 3D SIMULADO. Ruta plana NO verificada, escala estilizada. Flechas para girar; más y menos para acercar." tabIndex={0}
    onKeyDown={e => { if (['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', '+', '-', '='].includes(e.key)) { e.preventDefault(); if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') setAzimut(a => a + (e.key === 'ArrowLeft' ? -.15 : .15)); else zoom(['+', '=', 'ArrowUp'].includes(e.key) ? -15 : 15); } }}
    onPointerDown={e => { arrastre.current = e.clientX; e.currentTarget.setPointerCapture(e.pointerId); }} onPointerUp={() => { arrastre.current = null; }} onPointerCancel={() => { arrastre.current = null; }}
    onPointerMove={e => { if (arrastre.current !== null) { const delta = e.clientX - arrastre.current; arrastre.current = e.clientX; setAzimut(a => a + delta * .008); } }} onWheel={e => zoom(e.deltaY * .1)}>
    <Canvas dpr={[1, 2]} frameloop={reproduciendo || entrada < 1 ? 'always' : 'demand'} camera={{ near: .1, far: 3000, fov: 50 }} onCreated={({ gl }) => {
      const canvas = gl.domElement;
      const perder = (e: Event) => { e.preventDefault(); setPerdido(true); };
      canvas.addEventListener('webglcontextlost', perder);
      ultimo.current = () => canvas.removeEventListener('webglcontextlost', perder);
    }} fallback={fallback}>
      <color attach="background" args={['#14202A']} /><ambientLight intensity={1.4} /><directionalLight position={[100, 200, 100]} intensity={2} />
      <Camara azimut={azimut} distancia={distancia + (1 - entrada) * 80} entrada={entrada} inicio={modelo.posicion(0)} />
      <mesh rotation={[-Math.PI / 2, 0, 0]}><planeGeometry args={[1500, 1500]} /><meshStandardMaterial color="#14202A" /></mesh>
      {modelo.tramos.map(t => <Cinta key={t.id} puntos={t.puntos} color={t.color} />)}
      {alternativa.length > 1 && <><Cinta puntos={alternativa} color="#2BB5A0" ancho={.8} /><Rotulo3D texto="Alternativa NO verificada" posicion={[alternativa[Math.floor(alternativa.length / 2)]!.x, 6, alternativa[Math.floor(alternativa.length / 2)]!.z]} /></>}
      {barreras.map((p, i) => <group key={i} position={[p.x, 0, p.z]}><mesh position={[0, 1, 0]}><boxGeometry args={[tamanoBarrera(1000) / 8, 1.8, .5]} /><meshStandardMaterial color="#F2B705" /></mesh><Rotulo3D texto="exposición coincidente" posicion={[0, 6, 0]} /></group>)}
      {camiones.map(c => <group key={c.id_camion}><Camion camion={c} elegido={c.id_camion === seleccionado} entrada={entrada} onSeleccion={() => onSeleccion(c.id_camion)} />{entrada >= .7 && <Rotulo3D texto={`${c.id_camion} SIMULADO`} posicion={[c.x, 7, c.z]} />}</group>)}
    </Canvas><p className="tracking-leyenda">Arrastra para girar · rueda / + / − para zoom · flechas para cámara. Selección alternativa disponible también fuera de la escena.</p>
  </div></LimiteEscena>;
}
