import { api } from "../api/client";
import type { Metodologia, Sobre } from "../api/types";
import { EstadoCarga, Procedencia, useConsulta } from "../components/Data";
export function VistaMetodologia({ sobre }: { sobre: Sobre<Metodologia> }) {
  return (
    <>
      {sobre.datos.secciones.map((s) => (
        <section key={s.id}>
          <h2>{s.titulo.replaceAll("_", " ")}</h2>
          <p className="texto-plano">{s.texto.replaceAll("_", " ")}</p>
        </section>
      ))}
      <h2>Captions y límites de interpretación</h2>
      {[...new Set(Object.values(sobre.datos.captions))].map((texto) => (
        <p key={texto}>{texto.replaceAll("_", " ")}</p>
      ))}
      {!sobre.datos.secciones.length && <p>Sin secciones de metodología disponibles.</p>}
      <Procedencia sobre={sobre} />
    </>
  );
}
export default function Pantalla() {
  const r = useConsulta((s) => api.metodologia(s), []);
  return r.data ? <VistaMetodologia sobre={r.data} /> : <EstadoCarga {...r} />;
}
