export interface ControlesProps {
  progreso: number;
  reproduciendo: boolean;
  velocidad: number;
  descripcion: string;
  onProgreso: (n: number) => void;
  onReproducir: () => void;
  onPausar: () => void;
  onReiniciar: () => void;
  onVelocidad: (n: number) => void;
}
export function Controles(p: ControlesProps) {
  return (
    <fieldset className="tracking-controles">
      <legend>Tiempo del viaje SIMULADO</legend>
      <button onClick={p.onReproducir} disabled={p.reproduciendo}>
        Reproducir
      </button>
      <button onClick={p.onPausar} disabled={!p.reproduciendo}>
        Pausar
      </button>
      <button onClick={p.onReiniciar}>Reiniciar</button>
      <label>
        Velocidad de reproducción{" "}
        <select value={p.velocidad} onChange={(e) => p.onVelocidad(Number(e.target.value))}>
          {[0.5, 1, 2, 4].map((n) => (
            <option key={n} value={n}>{`${String(n).replace(".", ",")}×`}</option>
          ))}
        </select>
      </label>
      <label className="tracking-tiempo">
        Instante del viaje{" "}
        <input
          type="range"
          min={0}
          max={1}
          step={0.0001}
          value={p.progreso}
          aria-valuetext={p.descripcion}
          onChange={(e) => p.onProgreso(Number(e.target.value))}
        />
      </label>
      <output>{p.descripcion}</output>
    </fieldset>
  );
}
