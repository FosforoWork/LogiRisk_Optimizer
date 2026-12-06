import { DescargarCsv } from "../../components/DescargarCsv";
import { CifraAnimada, Movimiento } from "../../components/Movimiento";
import { useRef, useState } from "react";
import { api } from "../../api/client";
import type { DiarioReplay, Escenario, FilaDiario } from "../../api/types";
import { EstadoCarga, useConsulta } from "../../components/Data";
import { cifraEje, fecha, marcas, numero } from "../../presentation";

export function Diario({ id, escenario }: { id: string; escenario: Escenario }) {
  const r = useConsulta((signal) => api.todoDiario(id, escenario, signal), [id, escenario]);
  const anterior = useRef<{ datos: DiarioReplay; escenario: Escenario; id: string; sha256: string | null } | null>(null);
  const vigente = r.data && String(r.data.datos.escenario) === escenario;
  if (vigente && r.data) anterior.current = { datos: r.data.datos, escenario, id, sha256: r.data.sha256 };
  const vista = anterior.current?.id === id ? anterior.current : null;
  return <>
    {!vigente && <EstadoCarga {...r} />}
    {vista && <div hidden={!vigente}><VistaDiario datos={vista.datos} escenario={vista.escenario} sha256={vista.sha256} /></div>}
  </>;
}

const nombres: Record<string, string> = {
  inventario_t: "inventario", pedido_liberado_t: "pedido liberado", arribo_t: "arribo",
  bloqueado_historico: "exposición histórica", bloqueo_aplicado: "bloqueo aplicado",
  uso_alternativa: "uso de alternativa",
};
export function notaLegible(nota: string) {
  return nota.replace(/\b[a-z]+_[a-z_]+\b/g, (clave) => nombres[clave] ?? clave.replaceAll("_", " "));
}

export function VistaDiario({ datos, escenario, sha256 }: {
  datos: DiarioReplay; escenario: Escenario; sha256?: string | null;
}) {
  const [limite, setLimite] = useState(25);
  const filas = datos.diario;
  const minimo = filas.reduce<FilaDiario | null>((a, b) => !a || b.inventario_t < a.inventario_t ? b : a, null);
  const suma = (campo: keyof FilaDiario) => filas.reduce((s, f) => s + Number(f[campo]), 0);
  const recibidas = filas.filter((f) => f.arribo_t > 0).length;
  const notas = [...new Set(datos.notas.map(notaLegible))];
  return <section aria-label="Trayectoria diaria">
    <Movimiento cambio={escenario} graficos />
    <h2>Trayectoria diaria · estimación condicional</h2>
    <p>Inventario inicial: {numero(datos.inventario_inicial_t, "t")} t. Inventario mínimo: {numero(minimo?.inventario_t, "t")} t
      {minimo && <> el día {numero(minimo.dia)} ({fecha(minimo.dia_historico)})</>}.</p>
    <p>Reposiciones recibidas: {numero(recibidas)} · Total recibido: {numero(suma("arribo_t"), "t")} t.
      Días de quiebre: {numero(filas.filter((f) => f.faltante_t > 0).length)}.</p>
    <dl aria-label="Desglose de costo · USD · estimación condicional">
      {([['Quiebre', 'costo_quiebre_usd'], ['Mantener', 'costo_mantener_usd'],
        ['Alternativa', 'costo_alternativa_usd'], ['Total', 'costo_usd']] as const).map(([nombre, campo]) =>
        <div key={campo}><dt>{nombre}</dt><dd><CifraAnimada valor={suma(campo)} /> USD</dd></div>)}
    </dl>
    <details><summary>Cómo leer esta trayectoria</summary><ul>
      {notas.map((nota) => <li key={nota}>{nota}</li>)}
    </ul></details>
    <Panel datos={datos} escenario={escenario} tipo="inventario" />
    <Panel datos={datos} escenario={escenario} tipo="reposiciones" />
    <Panel datos={datos} escenario={escenario} tipo="faltante" />
    <DescargarCsv tabla="diario" filas={filas} sha256={sha256 ?? undefined} descripcion="Diario completo del escenario elegido"
      nota="estimación condicional, SUPUESTO; fecha y exposición: medición histórica" />
    <details><summary>Ver tabla diaria</summary>
      <div className="tabla diario-tabla" tabIndex={0} role="region"
        aria-label="Diario de inventario y costos, tabla desplazable"><table>
        <caption>Diario · toneladas y USD · estimación condicional; fecha y exposición: medición histórica</caption>
        <thead><tr>{['Día', 'Fecha', 'Exposición histórica', 'Pedido liberado (t)', 'Arribo (t)', 'Pendiente (t)',
          'Inventario (t)', 'Faltante (t)', 'Costo (USD)'].map((t) => <th scope="col" key={t}>{t}</th>)}</tr></thead>
        <tbody>{filas.slice(0, limite).map((f) => <tr key={f.dia}>
          <th scope="row">{numero(f.dia)}</th><td>{fecha(f.dia_historico)}</td>
          <td>{f.bloqueado_historico ? "Sí" : "No"}</td>
          {[f.pedido_liberado_t, f.arribo_t, f.pendiente_t, f.inventario_t, f.faltante_t, f.costo_usd]
            .map((v, i) => <td className="cifra" key={i}>{numero(v, i === 5 ? "USD" : "t")}</td>)}
        </tr>)}</tbody>
      </table></div>
      <div className="acciones">
        <button disabled={limite >= filas.length} onClick={() => setLimite((n) => n + 25)}>Mostrar más</button>
        <button disabled={limite <= 25} onClick={() => setLimite((n) => Math.max(25, n - 25))}>Mostrar menos</button>
      </div>
    </details>
  </section>;
}

type TipoPanel = "inventario" | "reposiciones" | "faltante";
function Panel({ datos, escenario, tipo }: { datos: DiarioReplay; escenario: Escenario; tipo: TipoPanel }) {
  const filas = datos.diario;
  const arribos = filas.filter((f) => f.arribo_t > 0);
  const titulo = { inventario: "Inventario al cierre", reposiciones: "Reposiciones", faltante: "Faltante" }[tipo];
  const max = Math.max(1, ...(tipo === "inventario" ? [datos.inventario_inicial_t, ...filas.map((f) => f.inventario_t)]
    : filas.flatMap((f) => tipo === "faltante" ? [f.faltante_t] : [f.arribo_t, f.pendiente_t])));
  const ancho = 720 / Math.max(1, filas.length);
  const x = (i: number) => 65 + (i + 0.5) * ancho;
  const y = (v: number) => 205 - v / max * 150;
  const escalon = (campo: 'inventario_t' | 'pendiente_t') => filas.map((f, i) =>
    `${i ? 'H' : 'M'} ${65 + i * ancho}${i ? ' V' : ''} ${y(f[campo])} H ${65 + (i + 1) * ancho}`).join(' ');
  const exposicion = escenario === "1" ? "exposición histórica, no aplicada en este escenario"
    : "exposición coincidente histórica (medición)";
  return <figure className="diario-panel">
    <figcaption>{titulo} (t) · estimación condicional</figcaption>
    <div className="grafico-desplazable" tabIndex={0} role="region"
        aria-label={`${titulo}, gráfico desplazable con teclado`}><svg viewBox="0 0 820 255" role="img"
      aria-label={`${titulo} (t) · estimación condicional`}>
      <title>{`${titulo} (t) · estimación condicional`}</title>
      {tipo === 'inventario' && filas.filter((f) => f.bloqueado_historico).map((f) =>
        <rect className="banda" key={f.dia} x={65 + f.dia * ancho} y="50" width={ancho} height="155"
          fill={escenario === '1' ? '#1B2A33' : '#F2B705'} opacity="0.22" />)}
      <path d="M 65 50 V 205 H 785" fill="none" stroke="#1B2A33" />
      {marcas(0, max, 150, 50).map((v) => <text key={v} x="55" y={y(v) + 4} textAnchor="end">{cifraEje(v)}</text>)}
      <text x="25" y="35">t</text>
      {marcas(0, Math.max(0, filas.length - 1), 720, 140).map((v) => {
        const i = Math.round(v), f = filas[i];
        return f && <text key={i} x={x(i)} y="235" textAnchor="middle">{fecha(f.dia_historico).split(',')[0]}</text>;
      })}
      {tipo === 'inventario' && <>
        <path d={`M 65 ${y(datos.inventario_inicial_t)} H 785`} stroke="#1B2A33" strokeDasharray="5 4" />
        <path className="linea-animada" d={escalon('inventario_t')} fill="none" stroke="#1B2A33" strokeWidth="2" />
        {filas.filter((f) => f.faltante_t > 0).map((f) =>
          <circle key={f.dia} cx={x(f.dia)} cy={y(f.inventario_t)} r="3" fill="#D64933" />)}
      </>}
      {tipo === 'reposiciones' && <path
        className="linea-animada" d={escalon('pendiente_t')} fill="none" stroke="#1B2A33" strokeWidth="2" />}
      {tipo !== 'inventario' && filas.map((f) => {
        const v = tipo === 'faltante' ? f.faltante_t : f.arribo_t;
        const espacio = arribos.filter((a) => a.dia !== f.dia)
          .every((a) => Math.abs(a.dia - f.dia) * ancho > cifraEje(v).length * 8 + 8);
        return <g key={f.dia}>
          {v > 0 && <rect className="barra-animada" x={x(f.dia) - ancho * 0.35} y={y(v)} width={ancho * 0.7} height={205 - y(v)}
            fill={tipo === 'faltante' ? '#D64933' : '#2BB5A0'} />}
          {tipo === 'reposiciones' && v > 0 && espacio && <text x={x(f.dia)} y={y(v) - 8}
            textAnchor="middle">{cifraEje(v)}</text>}
          {tipo === 'reposiciones' && f.pedido_liberado_t > 0 && <path
            d={`M ${x(f.dia)} 40 l 4 4 l -4 4 l -4 -4 Z`} fill="#1B2A33" />}
        </g>;
      })}
    </svg></div>
    <div className="diario-leyenda">
      {tipo === 'inventario' && <>
        <span><i style={{ background: escenario === '1' ? '#1B2A33' : '#F2B705' }} />{exposicion}</span>
        {escenario !== '1' && <span>Bloqueo aplicado en el modelo</span>}
        <span>┄ Inventario inicial</span><span><i style={{ background: '#D64933' }} />Día con faltante</span>
      </>}
      {tipo === 'reposiciones' && <>
        <span><i style={{ background: '#2BB5A0' }} />Arribo por ruta libre</span>
        <span>◆ Pedido liberado</span><span><i className="muestra-linea" aria-hidden="true" /> Pendiente al cierre</span>
      </>}
      {tipo === 'faltante' && <span><i style={{ background: '#D64933' }} />Faltante</span>}
    </div>
  </figure>;
}
