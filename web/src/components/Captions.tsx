import { api } from "../api/client";
import { EstadoCarga, useConsulta } from "./Data";
export function Captions({ claves }: { claves: string[] }) {
  const r = useConsulta((s) => api.metodologia(s), []);
  return r.data ? (
    <>
      {claves.map((clave) => (
        <p key={clave}>{r.data!.datos.captions[clave]?.replaceAll("_", " ")}</p>
      ))}

    </>
  ) : (
    <EstadoCarga {...r} />
  );
}
