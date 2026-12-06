import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { api, ErrorLogiRisk } from './api/client';
import type { ReactNode } from 'react';
import type { Estado, Sobre } from './api/types';
import { AvisoFijo } from './components/Rotulo';

const Tracking3D = lazy(() => import('./tracking/Tracking'));

export const secciones = ['Corredor', 'Escenarios', 'Replay', 'Trazas', 'Tracking', 'Metodología'] as const;
type Seccion = typeof secciones[number];
const hashes: Record<Seccion, string> = { Corredor: 'corredor', Escenarios: 'escenarios', Replay: 'replay', Trazas: 'trazas', Tracking: 'tracking', Metodología: 'metodologia' };
function leerHash(): Seccion { return secciones.find(s => `#/${hashes[s]}` === window.location.hash) ?? 'Corredor'; }
type Carga = { estado: 'vacio' | 'cargando' | 'listo' | 'error'; mensaje: string; advertencias?: string[] };
const inicial: Carga = { estado: 'vacio', mensaje: 'Selecciona una sección para consultar los datos locales.' };
export function Shell({ seccion, estado, carga, onCargar, onActualizar, contenido }: {
  contenido?: ReactNode; seccion: Seccion; estado: Sobre<Estado> | null; carga: Carga; onCargar: () => void; onActualizar: () => void;
}) {
  return <><a className="saltar" href="#contenido">Saltar al contenido</a>
    <div className="cabecera-fija"><header className="barra"><div><b>LogiRisk</b><span className="corredor">Santa Cruz – Cochabamba</span></div>
      <span>datos hasta {estado?.cobertura.hasta ?? 'sin cobertura disponible'}</span></header><AvisoFijo /></div>
    <div className="estructura"><nav aria-label="Secciones principales">{secciones.map(s => <a key={s} href={`#/${hashes[s]}`} aria-current={s === seccion ? 'page' : undefined}>{s}</a>)}</nav>
      <main id="contenido" tabIndex={-1}><h1>{seccion}</h1>{!contenido && <p className="intro">Base de consulta del corredor. Vista en preparación.</p>}
        {contenido ?? <section aria-label={`Estado de ${seccion}`} aria-busy={carga.estado === 'cargando'}>
          <p role={carga.estado === 'error' ? 'alert' : 'status'}>{carga.mensaje}</p>
          {carga.advertencias?.length ? <ul>{carga.advertencias.map((a, i) => <li key={i}>{a}</li>)}</ul> : null}
          <div className="acciones"><button onClick={onCargar} disabled={carga.estado === 'cargando'}>{['Escenarios', 'Replay', 'Trazas'].includes(seccion) ? 'Calcular con parámetros supuestos' : 'Consultar de nuevo'}</button>
            <button onClick={onActualizar} disabled={estado?.datos.solo_lectura || carga.estado === 'cargando'}>Actualizar datos</button></div>
          {estado?.datos.solo_lectura && <p>Snapshot de referencia en solo lectura. Consulta los datos existentes.</p>}
        </section>}
      </main></div></>;
}
export default function App() {
  const [seccion, setSeccion] = useState<Seccion>(leerHash);
  const [estado, setEstado] = useState<Sobre<Estado> | null>(null);
  const [carga, setCarga] = useState<Carga>(inicial);
  const resultado = useRef<string | null>(null);
  const version = useRef<string | null>(null);
  const controlador = useRef<AbortController | null>(null);
  useEffect(() => { const cambiar = () => setSeccion(leerHash()); window.addEventListener('hashchange', cambiar); return () => window.removeEventListener('hashchange', cambiar); }, []);
  async function cargar(calcular = false, actualizar = false) {
    controlador.current?.abort();
    const controller = new AbortController(); controlador.current = controller;
    const signal = controller.signal;
    setCarga({ estado: 'cargando', mensaje: actualizar ? 'Actualizando datos históricos…' : 'Consultando la API local…' });
    try {
      if (actualizar) { await api.actualizar(signal); resultado.current = null; }
      const e = await api.estado(signal); if (signal.aborted) return; setEstado(e);
      const sha256 = e.sha256;
      if (version.current !== sha256) resultado.current = null;
      version.current = sha256;
      let respuesta: { advertencias: string[] }; let mensaje: string; let vacio = false;
      if (seccion === 'Metodología') {
        const r = await api.metodologia(signal); respuesta = r; vacio = r.datos.secciones.length === 0;
        mensaje = `${r.datos.secciones.length} secciones de metodología disponibles. Vista en preparación.`;
      } else if (seccion === 'Escenarios' && !calcular) {
        const r = await api.parametros(signal); respuesta = r;
        mensaje = `${r.datos.parametros.length} parámetros SUPUESTO disponibles. Pulsa Calcular con parámetros supuestos para crear un resultado.`;
      } else {
        if (!sha256 || !e.datos.legible || !e.cobertura.hasta) {
          setCarga({ estado: 'vacio', mensaje: 'Sin snapshot legible con cobertura. Pulsa Actualizar datos; si es de solo lectura, configura un snapshot local en el servidor.' }); return;
        }
        if (seccion === 'Corredor') {
          const r = await api.corredor({ sha256 }, signal); respuesta = r; vacio = !r.datos.asignaciones.length;
          mensaje = vacio ? 'Sin episodios asignados en la ventana. Pulsa Actualizar datos para consultar nuevas observaciones.' : `${r.datos.perfil.length} tramos disponibles. Vista en preparación.`;
        } else if (seccion === 'Tracking') {
          const r = await api.tracking({ sha256 }, signal); respuesta = r; vacio = !r.datos.posiciones.length;
          mensaje = vacio ? 'Sin posiciones simuladas. Pulsa Consultar de nuevo para repetir el corte.' : `${r.datos.posiciones.length} posiciones SIMULADO disponibles. Vista en preparación.`;
        } else {
          if (calcular) {
            const r = await api.simular({ sha256 }, signal);
            if (signal.aborted) return;
            resultado.current = r.datos.resultado_id;
            if (r.datos.estado === 'sin_dias_bloqueados') {
              setCarga({ estado: 'vacio', mensaje: 'Sin días bloqueados en la selección. Pulsa Actualizar datos para consultar nuevas observaciones.', advertencias: r.advertencias });
              return;
            }
          }
          if (!resultado.current) { setCarga({ estado: 'vacio', mensaje: 'Sin resultado. Pulsa Calcular con parámetros supuestos para consultar escenarios, replay y trazas.' }); return; }
          if (seccion === 'Replay') { const r = await api.replay(resultado.current, signal); respuesta = r; mensaje = 'Replay disponible. Vista en preparación.'; }
          else if (seccion === 'Trazas') { const r = await api.trazas(resultado.current, {}, signal); respuesta = r; vacio = !r.datos.quiebres.length; mensaje = vacio ? 'Sin quiebres en el replay bajo estos supuestos. Puedes calcular otro resultado.' : `${r.datos.total} filas de trazas disponibles. Vista en preparación.`; }
          else { respuesta = e; mensaje = 'Resultado calculado. Abre Replay o Trazas para consultar sus endpoints.'; }
        }
      }
      if (!signal.aborted) setCarga({ estado: vacio ? 'vacio' : 'listo', mensaje, advertencias: respuesta.advertencias });
    } catch (error) {
      if (signal.aborted) return;
      if (error instanceof ErrorLogiRisk && ['SNAPSHOT_CAMBIO', 'RESULTADO_NO_EXISTE', 'CATALOGO_CAMBIO'].includes(error.codigo)) resultado.current = null;
      setCarga({ estado: 'error', mensaje: error instanceof ErrorLogiRisk ? `${error.message} Pulsa Consultar de nuevo o Calcular con parámetros supuestos; comprueba la API local si persiste.` : 'No se pudo leer la respuesta. Comprueba la API local y vuelve a consultar.' });
    }
  }
  useEffect(() => { if (seccion !== 'Tracking') void cargar(); return () => controlador.current?.abort(); }, [seccion]); // Cada navegación cancela la consulta anterior.
  return <Shell contenido={seccion === 'Tracking' ? <Suspense fallback={<p role="status">Cargando Tracking 3D…</p>}><Tracking3D /></Suspense> : undefined} seccion={seccion} estado={estado} carga={carga} onCargar={() => void cargar(true)} onActualizar={() => void cargar(false, true)} />;
}
