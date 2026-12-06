import { expect, it } from "vitest";
import { renderToString } from "react-dom/server";
import { etiqueta } from "./Tabla";
import { Panel } from "./Panel";
import { Controles } from "./Controles";
import { Fallback2D, LimiteEscena } from "./Fallback";
import type { Tracking, Terminos, Muestra } from "../api/tracking";
const terminos: Terminos = {
  p_persistencia: 1,
  R_d: 2,
  p_ex: 0.12,
  p_blq: 0.1,
  demanda_diaria_t: 4,
  demanda_acumulada_t: 8,
  cobertura_stock_t: 7,
  deficit_esperado_t: 1,
  costo_quiebre_usd_por_t: 100,
  costo_extra_alternativa_usd_por_dia: 10,
  quiebre_evitado_usd: 100,
  costo_desvio_usd: 20,
  quiebre_evitado_esperado_usd: 10.8,
  costo_desvio_esperado_usd: 2.4,
  beneficio_neto_usd: 8.4,
  desviar: true,
};
const muestra: Muestra = {
  id_camion: "SIM-001",
  t: "2026-12-05T12:00:00-04:00",
  distancia_m: 123400,
  velocidad_kmh: 60,
  simulado: true,
  rotulo: "SIMULADO",
  lon: -63,
  lat: -18,
};
const corte: Tracking = {
  t: muestra.t,
  ventana_efectiva: { desde: muestra.t, hasta: muestra.t },
  posiciones: [{ ...muestra, estado: "en ruta", edad_gps_s: 12 }],
  activos: [],
  alertas: [],
  alternativas: {},
  recomendaciones: [
    {
      id_camion: muestra.id_camion,
      id_episodio: 1,
      recomendacion: "<script>externo</script>",
      motivo: "estimación sintética",
      terminos,
      terminos_p90: { ...terminos, R_d: 3 },
      sensibilidad: [terminos],
      supuestos: ["SUPUESTO demanda sintética"],
      tipo: "estimacion_condicional",
      advertencia: "NO verificada",
      origen_alternativa: "exclusion",
      distancia_exclusion_m: 12,
      errores_exclusion: [],
      detalle_alternativa: null,
      datos_alternativa: null,
      punto_decision: { estado: "antes", regla: "regla de prueba", km_decision: 1 },
      residual: null,
      fuente_R: "respaldo SUPUESTO",
      decision_sensible_a_R: true,
      alternativa_elegida: null,
    },
  ],
};
it("panel SSR conserva procedencia, términos, sensibilidad y escape", () => {
  const html = renderToString(
    <Panel
      corte={corte}
      muestras={[muestra]}
      perfil={[]}
      t={muestra.t}
      seleccionado={muestra.id_camion}
    />,
  );
  for (const texto of [
    "SIMULADO",
    "NO verificada",
    "SUPUESTO",
    ...Object.keys(terminos).map(etiqueta),
    "P90 / respaldo",
    "Sensibilidad",
    "origen alternativa",
    "punto de decisión",
    "respaldo SUPUESTO",
    "medición histórica",
    "estimación condicional",
    "Edad GPS (s)",
  ])
    expect(html).toContain(texto);
  expect(html).toContain("&lt;script&gt;");
  expect(html).not.toContain("<script>");
});
it("controles SSR accesibles sin GSAP ni WebGL", () => {
  const noop = () => {};
  const html = renderToString(
    <Controles
      progreso={0.5}
      reproduciendo={false}
      velocidad={1}
      descripcion="km 123,4 · tramo 4 · hora local"
      onProgreso={noop}
      onReproducir={noop}
      onPausar={noop}
      onReiniciar={noop}
      onVelocidad={noop}
    />,
  );
  for (const texto of [
    "SIMULADO",
    'aria-valuetext="km 123,4 · tramo 4 · hora local"',
    "Reproducir",
    "Pausar",
    "Reiniciar",
    "0,5×",
    "4×",
  ])
    expect(html).toContain(texto);
});
it("la transición de error del boundary muestra fallback 2D", () => {
  // React SSR no captura errores de hijos: probamos la transición real de estado y su render.
  const b = new LimiteEscena({ fallback: <Fallback2D />, children: <p>escena</p> });
  b.state = LimiteEscena.getDerivedStateFromError();
  const html = renderToString(b.render());
  for (const texto of ["<svg", "Vista 2D", "SIMULADO", "NO verificada"])
    expect(html).toContain(texto);
  expect(html).not.toContain("<p>escena</p>");
});
it("fallback de error disponible en SSR y panel vacío legible", () => {
  expect(
    renderToString(
      <LimiteEscena falloInicial fallback={<Fallback2D />}>
        <p>escena</p>
      </LimiteEscena>,
    ),
  ).toContain("<svg");
  const html = renderToString(
    <Panel
      corte={{ ...corte, posiciones: [], recomendaciones: [] }}
      muestras={[]}
      perfil={[]}
      t={muestra.t}
      seleccionado="otro"
    />,
  );
  expect(html).toContain("aún no despachado");
  expect(html).toContain("Sin recomendación");
});
it("todas las fuentes Tracking mantienen texto plano", () => {
  const fuentes = import.meta.glob(["./**/*.tsx", "./**/*.ts", "../api/tracking.ts"], {
    query: "?raw",
    import: "default",
    eager: true,
  });
  const prohibido = ["dangerously", "SetInnerHTML"].join("");
  for (const [archivo, texto] of Object.entries(fuentes)) {
    if (!archivo.endsWith(".test.tsx") && !archivo.endsWith(".test.ts"))
      expect(texto, archivo).not.toContain(prohibido);
  }
});
it("panel humaniza identificadores conocidos en notas y registros sin alterar datos de origen", async () => {
  const { humanizar } = await import("./humanizar");
  const tokens = ["usar_alternativa", "p_alternativa_disponible", "p_bloqueo_alternativa",
    "costo_extra_alternativa_usd_por_dia", "demanda_diaria_t", "fecha_fin", "edad_dato_h",
    "tramo_primer_cruce", "asignar_episodios"];
  const original = tokens.join("; ") + " 123.45 scz-cbba-t01 SIM-001";
  const convertido = humanizar(original);
  for (const token of tokens) expect(convertido).not.toContain(token);
  expect(convertido).toContain("123.45 scz-cbba-t01 SIM-001");
  const modificado = { ...corte, recomendaciones: corte.recomendaciones.map((r) => ({ ...r, motivo: original })) };
  const html = renderToString(<Panel corte={modificado} muestras={[muestra]} perfil={[]}
    t={muestra.t} seleccionado="SIM-001" />);
  // Allowlist vacía: ningún identificador conocido debe filtrarse en el texto renderizado.
  for (const token of tokens) expect(html.replace(/<[^>]*>/g, "")).not.toContain(token);
  expect(modificado.recomendaciones[0]?.motivo).toBe(original);
});
