export function Rotulo({ tipo }: { tipo: "SUPUESTO" | "SIMULADO" | "NO verificada" }) {
  return <strong className="rotulo">{tipo}</strong>;
}
export function AvisoFijo() {
  return (
    <aside className="aviso" aria-label="Aviso permanente de honestidad">
      <span>
        Parámetros <Rotulo tipo="SUPUESTO" />
      </span>
      <span>
        Flota <strong>SIMULADA</strong>
      </span>
      <span>
        Ruta <Rotulo tipo="NO verificada" /> en mapa; extremos aproximados
      </span>
    </aside>
  );
}
