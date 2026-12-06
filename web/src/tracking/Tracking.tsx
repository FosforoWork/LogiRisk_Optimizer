import { useEffect, useMemo, useRef, useState } from 'react';
import gsap from 'gsap';
import { useGSAP } from '@gsap/react';
import { api } from '../api/client';
import type { Episodio } from '../api/types';
import { cargarDatos, mensajeError, muestrasEnInstante } from './datos';
import type { Datos } from './datos';
import { crearModelo, camionesEscena } from './modelo';
import { limitar, tramoEnKm } from './geo';
import { numero, hora } from './formato';
import { Honestidad, Panel } from './Panel';
import { Controles } from './Controles';
import Escena from './escena/Escena';
import './tracking.css';
if (typeof window !== 'undefined') gsap.registerPlugin(useGSAP);
export default function Tracking() {
  const [datos, setDatos] = useState<Datos | null>(null), [error, setError] = useState(''), [cargando, setCargando] = useState(true), [revision, setRevision] = useState(0);
  useEffect(() => {
    const c = new AbortController(); setCargando(true); setDatos(null); setError('');
    void cargarDatos(c.signal).then(d => { if (!c.signal.aborted) setDatos(d); }).catch(e => { if (!c.signal.aborted) setError(mensajeError(e)); }).finally(() => { if (!c.signal.aborted) setCargando(false); });
    return () => c.abort();
  }, [revision]);
  return <div className="tracking"><h2>Tracking 3D</h2><Honestidad />
    <button disabled={cargando} onClick={() => setRevision(n => n + 1)}>Consultar de nuevo</button>
    {cargando && <p role="status">Consultando geometría, corte y muestras del viaje en la API local…</p>}
    {error && <p role="alert">{error}</p>}
    {datos && <aside aria-label="Advertencias de la API"><ul>{datos.advertencias.map((a, i) => <li key={i}>{a}</li>)}</ul></aside>}
    {datos && (datos.muestras.length && datos.geometria.geojson.features.length ? <Viaje datos={datos} /> : <p>Sin posiciones o geometría disponibles. Comprueba el snapshot del servidor y pulsa Consultar de nuevo.</p>)}
  </div>;
}
function Viaje({ datos }: { datos: Datos }) {
  const scope = useRef<HTMLDivElement>(null), cursor = useRef({ p: 0 }), entradaCursor = useRef({ p: 0 });
  const timeline = useRef<gsap.core.Timeline | null>(null);
  const [progreso, setProgreso] = useState(0), [reproduciendo, setReproduciendo] = useState(false), [velocidad, setVelocidad] = useState(1), [entrada, setEntrada] = useState(1);
  const [seleccionado, setSeleccionado] = useState(datos.muestras[0]?.id_camion ?? ''), [episodio, setEpisodio] = useState('');
  const modelo = useMemo(() => crearModelo(datos), [datos]);
  const inicio = +new Date(datos.inicio), fin = +new Date(datos.fin);
  const instante = inicio + (fin - inicio) * progreso, t = new Date(instante).toISOString();
  const muestras = useMemo(() => muestrasEnInstante(datos.muestras, instante), [datos, instante]);
  const camiones = camionesEscena(modelo, muestras);
  const m = muestras.find(p => p.id_camion === seleccionado);
  const recomendaciones = datos.corte.datos.recomendaciones.filter(r => r.id_camion === seleccionado);
  const recomendacion = recomendaciones.find(r => String(r.id_episodio) === episodio) ?? recomendaciones[0];
  const referencia = recomendacion?.alternativa_elegida?.geometria_ref;
  const alternativa = useMemo(() => limitar(referencia ? datos.corte.datos.alternativas[referencia]?.geometria.coordinates ?? [] : []).map(modelo.local), [datos, referencia, modelo]);
  const [activos, setActivos] = useState<Episodio[]>([]), [estadoActivos, setEstadoActivos] = useState('Consultando episodios activos…');
  const [horaActivos, setHoraActivos] = useState(''), [avisosActivos, setAvisosActivos] = useState<string[]>([]);
  useEffect(() => {
    const c = new AbortController(); setAvisosActivos([]); setActivos([]); setEstadoActivos('Consultando episodios activos del instante elegido…');
    const timer = setTimeout(() => { void (async () => {
      const filas: Episodio[] = [], avisos: string[] = []; let hayMas = true;
      while (hayMas) {
        const r = await api.activos({ t, sha256: datos.sha, limit: 1000, offset: filas.length }, c.signal);
        if (r.sha256 !== datos.sha) throw new Error('Cambió el snapshot. Pulsa Consultar de nuevo.');
        filas.push(...r.datos.filas); avisos.push(...r.advertencias); hayMas = r.datos.hay_mas;
        if (hayMas && !r.datos.filas.length) throw new Error('Página incompleta. Pulsa Consultar de nuevo.');
      }
      if (!c.signal.aborted) { setActivos(filas); setHoraActivos(t); setAvisosActivos([...new Set(avisos)]); setEstadoActivos(filas.length ? `${filas.length} episodios activos (medición histórica); abiertos persistidos por SUPUESTO después de cobertura.` : 'Sin episodios activos al instante elegido; no garantiza seguridad.'); }
    })().catch(e => { if (!c.signal.aborted) setEstadoActivos(mensajeError(e)); }); }, 250);
    return () => { clearTimeout(timer); c.abort(); };
  }, [datos.sha, t]);
  const barreras = horaActivos === t ? activos.map(e => modelo.local([e.longitud, e.latitud])) : [];
  const { contextSafe } = useGSAP(() => {
    timeline.current = gsap.timeline({ paused: true, onComplete: () => setReproduciendo(false) }).to(cursor.current, { p: 1, duration: 60, ease: 'none', onUpdate: () => setProgreso(cursor.current.p) });
    const mm = gsap.matchMedia();
    mm.add({ reducir: '(prefers-reduced-motion: reduce)', animar: '(prefers-reduced-motion: no-preference)' }, context => {
      timeline.current?.pause(); setReproduciendo(false);
      if (context.conditions?.reducir) { entradaCursor.current.p = 1; setEntrada(1); }
      else {
        entradaCursor.current.p = 0; setEntrada(0);
        gsap.timeline().to(entradaCursor.current, { p: .7, duration: 1, onUpdate: () => setEntrada(entradaCursor.current.p) }).to(entradaCursor.current, { p: 1, duration: .4, onUpdate: () => setEntrada(entradaCursor.current.p) });
      }
    });
    return () => { mm.revert(); timeline.current = null; };
  }, { scope });
  const cambiarProgreso = contextSafe((p: number) => { timeline.current?.pause().progress(p); cursor.current.p = p; setProgreso(p); setReproduciendo(false); });
  const reproducir = contextSafe(() => { if (progreso >= 1) timeline.current?.progress(0); timeline.current?.play(); setReproduciendo(true); });
  const pausar = contextSafe(() => { timeline.current?.pause(); setReproduciendo(false); });
  const cambiarVelocidad = contextSafe((v: number) => { timeline.current?.timeScale(v); setVelocidad(v); });
  const descripcion = `km ${numero(m ? m.distancia_m / 1000 : 0)} · tramo ${m ? tramoEnKm(datos.perfil, m.distancia_m / 1000)?.id_tramo ?? 'sin tramo' : 'sin despacho'} · ${hora(t)}`;
  return <div ref={scope}>
    <p>Viaje fijo desde {hora(datos.inicio)} hasta {hora(datos.fin)}; salidas escalonadas de 60 s, velocidad SUPUESTO 60 km/h, ruido 0 m, cadencia 120 s, semilla 0. Reproducción pausada al abrir. Un recorrido completo dura 60 s a 1×.</p>
    <label>Camión SIMULADO <select value={seleccionado} onChange={e => setSeleccionado(e.target.value)}>{[...new Set(datos.muestras.map(m => m.id_camion))].map(id => <option key={id}>{id}</option>)}</select></label>
    {recomendaciones.length > 0 && <label>Alternativa del corte por exposición <select value={String(recomendacion?.id_episodio ?? '')} onChange={e => setEpisodio(e.target.value)}>{recomendaciones.map(r => <option key={r.id_episodio} value={r.id_episodio}>Episodio {r.id_episodio} · {r.origen_alternativa ?? 'sin alternativa'}</option>)}</select></label>}
    <p>Alternativa elegida por la API en el corte: {recomendacion?.alternativa_elegida?.nombre ?? 'sin alternativa'} · NO verificada · origen {recomendacion?.origen_alternativa ?? 'sin dato'}.</p>
    <Escena modelo={modelo} camiones={camiones} barreras={barreras} alternativa={alternativa} seleccionado={seleccionado} onSeleccion={setSeleccionado} reproduciendo={reproduciendo} entrada={entrada} />
    <p>Riesgo histórico: verde #2BB5A0 → amarillo #F2B705 → rojo #D64933; gris #9AA7A0 = n insuficiente / sin índice. Cinta plana con grosor visual, sin relieve. Geometría simplificada a {numero(datos.geometria.tolerancia_m, 'm')}, delta de longitud {numero(datos.geometria.delta_longitud_km, 'km')}; puntos de escena ≤1500. Kilometraje aproximado sobre cinta, ajustado por tramo al perfil UTM de la API.</p>
    <p role="status">{estadoActivos}</p><ul>{avisosActivos.map((a, i) => <li key={i}>{a}</li>)}</ul><p>Vallas consultadas por instante al detener el tiempo durante 250 ms. Durante reproducción continua no se presentan vallas desactualizadas. Alternativa y recomendaciones conservan la hora del corte.</p>
    <Controles progreso={progreso} reproduciendo={reproduciendo} velocidad={velocidad} descripcion={descripcion} onProgreso={cambiarProgreso} onReproducir={reproducir} onPausar={pausar} onReiniciar={() => cambiarProgreso(0)} onVelocidad={cambiarVelocidad} />
    <details><summary>Procedencia del corte</summary><p>Snapshot {datos.sha} · catálogo {datos.corte.sha256_catalogo} · ventana histórica {hora(datos.corte.datos.ventana_efectiva.desde)} – {hora(datos.corte.datos.ventana_efectiva.hasta)}.</p></details>
    <Panel corte={datos.corte.datos} muestras={muestras} perfil={datos.perfil} t={t} seleccionado={seleccionado} />
  </div>;
}
