import { useRef, useState } from "react";
import gsap from "gsap";
import { useGSAP } from "@gsap/react";
if (typeof window !== "undefined") gsap.registerPlugin(useGSAP);
export function useReloj() {
  const scope = useRef<HTMLDivElement>(null),
    cursor = useRef({ p: 0 }),
    entradaCursor = useRef({ p: 0 });
  const timeline = useRef<gsap.core.Timeline | null>(null);
  const [progreso, setProgreso] = useState(0),
    [reproduciendo, setReproduciendo] = useState(false),
    [velocidad, setVelocidad] = useState(1),
    [entrada, setEntrada] = useState(1);
  const { contextSafe } = useGSAP(
    () => {
      timeline.current = gsap
        .timeline({ paused: true, onComplete: () => setReproduciendo(false) })
        .to(cursor.current, {
          p: 1,
          duration: 60,
          ease: "none",
          onUpdate: () => setProgreso(cursor.current.p),
        });
      const mm = gsap.matchMedia();
      mm.add(
        {
          reducir: "(prefers-reduced-motion: reduce)",
          animar: "(prefers-reduced-motion: no-preference)",
        },
        (context) => {
          timeline.current?.pause();
          setReproduciendo(false);
          if (context.conditions?.reducir) {
            entradaCursor.current.p = 1;
            setEntrada(1);
          } else {
            entradaCursor.current.p = 0;
            setEntrada(0);
            gsap
              .timeline()
              .to(entradaCursor.current, {
                p: 0.7,
                duration: 1,
                onUpdate: () => setEntrada(entradaCursor.current.p),
              })
              .to(entradaCursor.current, {
                p: 1,
                duration: 0.4,
                onUpdate: () => setEntrada(entradaCursor.current.p),
              });
          }
        },
      );
      return () => {
        mm.revert();
        timeline.current = null;
      };
    },
    { scope },
  );
  const cambiarProgreso = contextSafe((p: number) => {
    timeline.current?.pause().progress(p);
    cursor.current.p = p;
    setProgreso(p);
    setReproduciendo(false);
  });
  const reproducir = contextSafe(() => {
    if (progreso >= 1) timeline.current?.progress(0);
    timeline.current?.play();
    setReproduciendo(true);
  });
  const pausar = contextSafe(() => {
    timeline.current?.pause();
    setReproduciendo(false);
  });
  const cambiarVelocidad = contextSafe((v: number) => {
    timeline.current?.timeScale(v);
    setVelocidad(v);
  });
  return {
    scope,
    progreso,
    reproduciendo,
    velocidad,
    entrada,
    cambiarProgreso,
    reproducir,
    pausar,
    cambiarVelocidad,
  };
}
