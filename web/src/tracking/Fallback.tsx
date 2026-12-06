import { Component } from "react";
import type { ReactNode } from "react";
import type { Modelo, CamionEscena } from "./modelo";
import type { Punto } from "./geo";
export function Fallback2D({
  modelo,
  camiones,
  barreras = [],
  alternativa = [],
}: {
  modelo?: Modelo;
  camiones?: CamionEscena[];
  barreras?: Punto[];
  alternativa?: Punto[];
}) {
  const puntos = [
    ...(modelo?.tramos.flatMap((t) => t.puntos) ?? [
      { x: 0, z: 0 },
      { x: 100, z: 20 },
    ]),
    ...alternativa,
    ...barreras,
  ];
  const x = Math.min(...puntos.map((p) => p.x)),
    z = Math.min(...puntos.map((p) => p.z));
  const w = Math.max(10, Math.max(...puntos.map((p) => p.x)) - x),
    h = Math.max(10, Math.max(...puntos.map((p) => p.z)) - z);
  const path = (ps: Punto[]) => ps.map((p) => `${p.x},${p.z}`).join(" ");
  return (
    <div className="tracking-fallback">
      <p role="status">
        Vista 2D esquemática. WebGL no disponible o contexto perdido. El panel y los controles
        siguen disponibles; recarga la página para reintentar 3D.
      </p>
      <svg
        role="img"
        aria-label="Esquema 2D del viaje SIMULADO, ruta NO verificada, exposición coincidente y escala estilizada"
        viewBox={`${x - 10} ${z - 10} ${w + 20} ${h + 20}`}
        style={{ width: "100%", height: 360, background: "#14202A" }}
      >
        {modelo ? (
          modelo.tramos.map((t) => (
            <polyline
              key={t.id}
              points={path(t.puntos)}
              fill="none"
              stroke={t.color}
              strokeWidth={1.5}
            />
          ))
        ) : (
          <polyline points={path(puntos)} fill="none" stroke="#9AA7A0" />
        )}
        {alternativa.length > 1 && (
          <polyline
            points={path(alternativa)}
            fill="none"
            stroke="#2BB5A0"
            strokeDasharray="3 2"
          >
            <title>Alternativa NO verificada</title>
          </polyline>
        )}
        {barreras.map((p, i) => (
          <circle key={i} cx={p.x} cy={p.z} r={2} fill="#F2B705">
            <title>exposición coincidente</title>
          </circle>
        ))}
        {camiones?.map((m) => (
          <rect key={m.id_camion} x={m.x - 2} y={m.z - 1} width={4} height={2} fill="#EEF1EC">
            <title>{m.id_camion} SIMULADO</title>
          </rect>
        ))}
      </svg>
    </div>
  );
}
export class LimiteEscena extends Component<
  { children?: ReactNode; fallback: ReactNode; falloInicial?: boolean },
  { fallo: boolean }
> {
  state = { fallo: this.props.falloInicial ?? false };
  static getDerivedStateFromError() {
    return { fallo: true };
  }
  render() {
    return this.state.fallo ? this.props.fallback : this.props.children;
  }
}
