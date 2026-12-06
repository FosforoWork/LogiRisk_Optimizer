import { expect, it } from "vitest";
import { renderToString } from "react-dom/server";
import appFuente from "../App.tsx?raw";
import rotuloFuente from "./Rotulo.tsx?raw";
import { AvisoFijo } from "./Rotulo";
import { Shell, secciones } from "../App";
it("conserva rótulos de honestidad", () => {
  const html = renderToString(<AvisoFijo />);
  for (const t of ["SUPUESTO", "SIMULADA", "NO verificada", "extremos aproximados"])
    expect(html).toContain(t);
});
it.each(secciones)("mantiene aviso y escapa texto en %s", (seccion) => {
  const html = renderToString(
    <Shell
      seccion={seccion}
      estado={null}
      carga={{ estado: "error", mensaje: "<script>externo</script>" }}
      onCargar={() => {}}
      onActualizar={() => {}}
    />,
  );
  for (const t of ["SUPUESTO", "SIMULADA", "NO verificada"]) expect(html).toContain(t);
  expect(html).toContain("&lt;script&gt;");
  expect(html).not.toContain("<script>");
});
it("no inserta HTML en el shell", () => {
  for (const fuente of [appFuente, rotuloFuente])
    expect(fuente).not.toContain("dangerouslySet" + "InnerHTML");
});
