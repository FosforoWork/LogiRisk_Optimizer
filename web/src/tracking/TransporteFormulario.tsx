import { useState } from "react";
import type { FormEvent } from "react";
import type { ConfiguracionTransporte } from "./datos";

export function TransporteFormulario({ aplicar, cargando }: {
  aplicar: (configuracion: ConfiguracionTransporte) => void;
  cargando: boolean;
}) {
  const [error, setError] = useState("");
  function enviar(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const datos = new FormData(event.currentTarget);
    const valor = (nombre: string) => Number(datos.get(nombre));
    const media = valor("media"), p90 = valor("p90");
    if (p90 < media) { setError("La duración adversa debe ser mayor o igual a la media."); return; }
    setError("");
    aplicar({
      transporte: {
        costo_km_usd: valor("km"), costo_espera_usd_h: valor("espera"),
        penalizacion_retraso_usd_h: valor("penalizacion"),
        plazo_entrega_h: datos.get("plazo") ? valor("plazo") : null,
        residual_media_h: media, residual_p90_h: p90, reevaluacion_h: 1,
      },
      horizonte_h: valor("horizonte"),
      politica: datos.get("politica") === "esperar" ? "esperar" : "ahorro_estable",
    });
  }
  return <form onSubmit={enviar}>
    <fieldset disabled={cargando}>
      <legend>Transporte · supuestos editables</legend>
      <p>Introduce los costos para simular esperas y desvíos. Antes de aplicar se muestra el recorrido sintético anterior. Alternativas no verificadas.</p>
      <label>Costo de circulación (USD/km) <input name="km" type="number" min="0" step="any" required /></label>
      <label>Costo de espera (USD/h) <input name="espera" type="number" min="0" step="any" required /></label>
      <label>Penalización por retraso (USD/h) <input name="penalizacion" type="number" min="0" step="any" defaultValue="0" required /></label>
      <label>Plazo desde salida (h, opcional) <input name="plazo" type="number" min="0" step="any" /></label>
      <label>Residual de respaldo medio (h) <input name="media" type="number" min="0" step="any" defaultValue="24" required /></label>
      <label>Residual de respaldo adverso (h) <input name="p90" type="number" min="0" step="any" defaultValue="48" required /></label>
      <label>Ventana histórica (h) <input name="horizonte" type="number" min="1" max="720" defaultValue="72" required /></label>
      <label>Política <select name="politica" defaultValue="ahorro_estable">
        <option value="ahorro_estable">Desviar con ahorro estable en media y P90</option>
        <option value="esperar">Esperar en la principal</option>
      </select></label>
      <button type="submit">Simular transporte</button>
      {error && <p role="alert">{error}</p>}
    </fieldset>
  </form>;
}
