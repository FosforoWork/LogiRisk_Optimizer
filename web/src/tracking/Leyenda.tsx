import { humanizar } from "./humanizar";
export function FranjaAvisos() {
  return (
    <aside className="tracking-franja">
      <strong>SIMULADO</strong>
      <span>ruta NO verificada</span>
      <span>escala estilizada, sin elevación</span>
    </aside>
  );
}
export function Avisos({ advertencias }: { advertencias: string[] }) {
  const textos = deduplicarAvisos(advertencias);
  const critico = textos.some((t) => /crític|critico|error|inválid|invalido/i.test(t));
  return (
    <details open={critico}>
      <summary>Avisos y límites</summary>
      <ul>
        {textos.map((t) => (
          <li key={t}>{humanizar(t)}</li>
        ))}
      </ul>
    </details>
  );
}
export function Leyenda() {
  return (
    <div className="tracking-riesgo" aria-label="Leyenda de riesgo histórico">
      {["Bajo", "Medio", "Alto", "n insuficiente / sin índice"].map((t, i) => (
        <span key={t}>
          <i className={`riesgo-${i}`} aria-hidden="true" />
          {t}
        </span>
      ))}
    </div>
  );
}

export function deduplicarAvisos(avisos: string[]) {
  const normal = (s: string) => s.toLowerCase().normalize("NFD")
    .replace(/\p{M}/gu, "").replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  const salida: string[] = [];
  for (const texto of avisos.map((t) => t.trim()).filter(Boolean)) {
    const clave = normal(texto);
    if (salida.some((t) => normal(t).includes(clave))) continue;
    for (let i = salida.length - 1; i >= 0; i--) {
      if (clave.includes(normal(salida[i]!))) salida.splice(i, 1);
    }
    salida.push(texto);
  }
  return salida;
}
