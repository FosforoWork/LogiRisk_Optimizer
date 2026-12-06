import { useGSAP } from "@gsap/react";
import { useRef, type RefObject } from "react";
import { numero } from "../presentation";

export default function Efecto({ raiz, cambio, graficos, destello }: {
  raiz: RefObject<HTMLSpanElement | null>; cambio: string; graficos: boolean; destello: boolean;
}) {
  const scope = useRef<HTMLElement | null>(null);
  scope.current = raiz.current?.parentElement ?? null;
  const { contextSafe } = useGSAP({ scope });
  useGSAP(() => {
    let cancelado = false;
    let limpiar = () => {};
    void import("gsap").then(contextSafe(({ gsap }) => {
      if (cancelado || !scope.current) return;
      gsap.registerPlugin(useGSAP);
      const mm = gsap.matchMedia();
      limpiar = () => mm.revert();
      mm.add({ reduce: "(prefers-reduced-motion: reduce)", normal: "(prefers-reduced-motion: no-preference)" },
        (ctx) => {
          const finalizar = () => scope.current?.querySelectorAll<HTMLElement>(".contador").forEach((celda) => {
            celda.querySelector<HTMLElement>(".contador-visible")!.textContent = numero(Number(celda.dataset.valor), "USD");
          });
          if (ctx.conditions?.reduce) { finalizar(); return; }
          scope.current!.querySelectorAll<HTMLElement>(".contador").forEach((celda) => {
            const visible = celda.querySelector<HTMLElement>(".contador-visible")!;
            const final = Number(celda.dataset.valor);
            const anterior = Number(celda.dataset.previo ?? final);
            if (anterior === final) return;
            const cifra = { valor: anterior };
            gsap.to(cifra, { valor: final, duration: 0.6,
              onUpdate: () => { visible.textContent = numero(cifra.valor, "USD"); },
              onComplete: () => { visible.textContent = numero(final, "USD"); } });
          });
          if (destello) scope.current!.querySelectorAll<HTMLElement>("td[data-cambio='si']").forEach((td) => {
            gsap.fromTo(td, { backgroundColor: "rgba(242,183,5,0.2)" },
              { backgroundColor: "rgba(242,183,5,0)", duration: 0.8, clearProps: "backgroundColor" });
          });
          if (graficos) {
            scope.current!.querySelectorAll<SVGPathElement>(".linea-animada").forEach((linea) => {
              const largo = linea.getTotalLength();
              gsap.fromTo(linea, { strokeDasharray: largo, strokeDashoffset: largo },
                { strokeDashoffset: 0, duration: 0.5, clearProps: "strokeDasharray,strokeDashoffset" });
            });
            gsap.from(".barra-animada", { scaleY: 0, transformOrigin: "50% 100%", duration: 0.5 });
          }
          return finalizar;
        }, scope);
    }));
    return () => { cancelado = true; limpiar(); };
  }, { scope, dependencies: [cambio], revertOnUpdate: true });
  return null;
}
