export function numero(n: number | null | undefined, unidad = "") {
  return n == null || !Number.isFinite(n)
    ? "sin dato"
    : `${new Intl.NumberFormat("es-BO", { maximumFractionDigits: 1 }).format(n)}${unidad ? ` ${unidad}` : ""}`;
}
export function hora(t: string) {
  const fecha = new Date(t);
  return Number.isNaN(+fecha)
    ? "hora no disponible"
    : new Intl.DateTimeFormat("es-BO", {
        timeZone: "America/La_Paz",
        dateStyle: "short",
        timeStyle: "medium",
      }).format(fecha) + " Bolivia";
}
