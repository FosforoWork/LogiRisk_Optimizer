import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { numero } from "../presentation";
const Efecto = lazy(() => import("./MovimientoEfecto"));

export function Movimiento({ cambio, graficos = false, destello = false }: {
  cambio: string; graficos?: boolean; destello?: boolean;
}) {
  const nodo = useRef<HTMLSpanElement>(null);
  const previo = useRef(cambio);
  const celdas = useRef<string[]>([]);
  const cifras = useRef<string[]>([]);
  const [activo, activar] = useState(false);
  useEffect(() => {
    const tabla = nodo.current?.parentElement;
    tabla?.querySelectorAll<HTMLElement>("td").forEach((td, i) => {
      td.dataset.cambio = celdas.current[i] !== undefined && celdas.current[i] !== td.textContent ? "si" : "no";
      celdas.current[i] = td.textContent ?? "";
    });
    tabla?.querySelectorAll<HTMLElement>(".contador").forEach((span, i) => {
      span.dataset.previo = cifras.current[i] ?? span.dataset.valor!;
      cifras.current[i] = span.dataset.valor!;
    });
    if (previo.current !== cambio) activar(true);
    previo.current = cambio;
  }, [cambio]);
  return <span ref={nodo} hidden>
    {activo && <Suspense fallback={null}><Efecto raiz={nodo} cambio={cambio}
      graficos={graficos} destello={destello} /></Suspense>}
  </span>;
}

export function CifraAnimada({ valor }: { valor: number }) {
  return <span className="contador" data-valor={valor}>
    <span aria-hidden="true" className="contador-visible">{numero(valor, "USD")}</span>
    <span className="solo-lector">{numero(valor, "USD")}</span>
  </span>;
}
