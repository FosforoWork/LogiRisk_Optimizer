import { lazy, Suspense, useEffect, useRef, useState, type ReactNode } from 'react';
import { api, ErrorLogiRisk } from './api/client';
import type { Estado, Sobre } from './api/types';
import { fecha } from './presentation';
import { AvisoFijo } from './components/Rotulo';

export const secciones = ['Corredor', 'Escenarios', 'Replay', 'Trazas', 'Tracking', 'Metodología'] as const;
type Seccion = typeof secciones[number];
const hashes: Record<Seccion, string> = { Corredor: 'corredor', Escenarios: 'escenarios', Replay: 'replay', Trazas: 'trazas', Tracking: 'tracking', Metodología: 'metodologia' };
function leerHash(): Seccion { return secciones.find(s => `#/${hashes[s]}` === window.location.hash) ?? 'Corredor'; }
const Corredor = lazy(() => import('./screens/Corredor'));
const Escenarios = lazy(() => import('./screens/Escenarios'));
const Replay = lazy(() => import('./screens/Replay'));
const Trazas = lazy(() => import('./screens/Trazas'));
const Metodologia = lazy(() => import('./screens/Metodologia'));
const Tracking3D = lazy(() => import('./tracking/Tracking'));
type Carga = { estado: 'vacio' | 'cargando' | 'listo' | 'error'; mensaje: string; advertencias?: string[] };
const inicial: Carga = { estado: 'vacio', mensaje: 'Selecciona una sección para consultar los datos locales.' };
export function Shell({ seccion, estado, carga, onCargar, onActualizar, children }: {
  seccion: Seccion; estado: Sobre<Estado> | null; carga: Carga; onCargar: () => void; onActualizar: () => void; children?: ReactNode;
}) {
  return <><a className="saltar" href="#contenido">Saltar al contenido</a>
    <div className="cabecera-fija"><header className="barra"><div><b>LogiRisk</b><span className="corredor">Santa Cruz – Cochabamba</span></div>
      <span>datos hasta {fecha(estado?.cobertura.hasta ?? null)}</span></header><AvisoFijo /></div>
    <div className="estructura"><nav aria-label="Secciones principales">{secciones.map(s => <a key={s} href={`#/${hashes[s]}`} aria-current={s === seccion ? 'page' : undefined}>{s}</a>)}</nav>
      <main id="contenido" tabIndex={-1}><h1>{seccion}</h1>
        {children}
        <section aria-label={`Estado de ${seccion}`} aria-busy={carga.estado === 'cargando'}>
          <p role={carga.estado === 'error' ? 'alert' : 'status'}>{carga.mensaje}</p>
          {carga.advertencias?.length ? <ul>{carga.advertencias.map((a, i) => <li key={i}>{a}</li>)}</ul> : null}
          <div className="acciones"><button onClick={onCargar} disabled={carga.estado === 'cargando'}>Consultar estado de nuevo</button>
            <button onClick={onActualizar} disabled={estado?.datos.solo_lectura || carga.estado === 'cargando'}>Actualizar datos</button></div>
          {estado?.datos.solo_lectura && <p>Snapshot de referencia en solo lectura. Consulta los datos existentes.</p>}
        </section>
      </main></div></>;
}
export default function App() {
  const [seccion, setSeccion] = useState<Seccion>(leerHash);
  const [estado, setEstado] = useState<Sobre<Estado> | null>(null);
  const [carga, setCarga] = useState<Carga>(inicial);
  const [revision, setRevision] = useState(0);
  const [resultadoId, setResultadoId] = useState<string | null>(null);
  const version = useRef<string | null>(null);
  const controlador = useRef<AbortController | null>(null);
  useEffect(() => { const cambiar = () => setSeccion(leerHash()); window.addEventListener('hashchange', cambiar); return () => window.removeEventListener('hashchange', cambiar); }, []);
  async function cargar(_calcular = false, actualizar = false) {
    controlador.current?.abort();
    const controller = new AbortController(); controlador.current = controller;
    const signal = controller.signal;
    setCarga({ estado: 'cargando', mensaje: actualizar ? 'Actualizando datos históricos…' : 'Consultando la API local…' });
    try {
      if (actualizar) { await api.actualizar(signal); setResultadoId(null); setRevision(r=>r+1); }
      const e = await api.estado(signal); if (signal.aborted) return; setEstado(e);
      const sha256 = e.sha256;
      if (version.current !== sha256) setResultadoId(null);
      version.current = sha256;
      if (!signal.aborted) setCarga({estado:'listo',mensaje:'Estado local consultado.',advertencias:e.advertencias});
    } catch (error) {
      if (signal.aborted) return;
      if (error instanceof ErrorLogiRisk && ['SNAPSHOT_CAMBIO', 'RESULTADO_NO_EXISTE', 'CATALOGO_CAMBIO'].includes(error.codigo)) setResultadoId(null);
      setCarga({ estado: 'error', mensaje: error instanceof ErrorLogiRisk ? `${error.message} Pulsa Consultar estado de nuevo; comprueba la API local si persiste.` : 'No se pudo leer la respuesta. Comprueba la API local y vuelve a consultar.' });
    }
  }
  useEffect(() => { void cargar(); return () => controlador.current?.abort(); }, []);
  return <Shell seccion={seccion} estado={estado} carga={carga} onCargar={() => void cargar()} onActualizar={() => void cargar(false, true)}><Suspense fallback={<p className="reserva" role="status">Cargando pantalla…</p>}><div key={`${seccion}:${revision}`}>{seccion === 'Corredor' ? <Corredor/> : seccion === 'Escenarios' ? <Escenarios onResultado={setResultadoId}/> : seccion === 'Replay' ? <Replay id={resultadoId}/> : seccion === 'Trazas' ? <Trazas id={resultadoId}/> : seccion === 'Metodología' ? <Metodologia/> : <Tracking3D/>}</div></Suspense></Shell>;
}
