import type { ReactNode } from "react";
import { FranjaAvisos, Leyenda } from "./Leyenda";
export function ComposicionViaje({
  escena,
  controles,
  lectura,
}: {
  escena: ReactNode;
  controles: ReactNode;
  lectura: ReactNode;
}) {
  return (
    <>
      <div className="tracking-marco">
        <FranjaAvisos />
        {escena}
      </div>
      {controles}
      <Leyenda />
      {lectura}
    </>
  );
}
