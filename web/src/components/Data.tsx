import { useEffect, useState } from 'react';
import type { Sobre } from '../api/types';
import { ErrorLogiRisk } from '../api/client';
import { fecha } from '../presentation';
export function Procedencia({sobre}:{sobre:Sobre<unknown>}) {return <footer className="procedencia"><p>Cobertura: {fecha(sobre.cobertura.desde)} a {fecha(sobre.cobertura.hasta)} · sha256 {sobre.sha256?.slice(0,12)??'no aplica'}{sobre.sha256_catalogo ? ` · catálogo ${sobre.sha256_catalogo.slice(0,12)}`:''}</p><ul>{sobre.advertencias.map((a,i)=><li key={i}>{a}</li>)}</ul></footer>;}
export function mensaje(error:unknown) {if(error instanceof ErrorLogiRisk){if(error.codigo==='RESULTADO_NO_EXISTE')return 'El resultado expiró. Vuelve a Escenarios y pulsa Simular.';if(error.status===409)return 'Cambió el snapshot o catálogo. Actualiza el estado y vuelve a simular.';if(error.status===413)return 'Se excedió el presupuesto. Reduce réplicas u horizonte y vuelve a simular.';if(error.status===429)return 'Cómputo ocupado. Espera y vuelve a simular.';if(error.status===422)return 'Selección inválida o historia insuficiente. Revisa fechas, bloque y replay.';}return 'No se pudo consultar la API local. Comprueba el servicio y pulsa Reintentar.';}
export function useConsulta<T>(cargar:(signal:AbortSignal)=>Promise<T>, deps:unknown[]) {
 const [data,setData]=useState<T|null>(null),[error,setError]=useState(''),[intento,setIntento]=useState(0);
 useEffect(()=>{const c=new AbortController();setData(null);setError('');void cargar(c.signal).then(d=>{if(!c.signal.aborted)setData(d);}).catch(e=>{if(!c.signal.aborted)setError(mensaje(e));});return()=>c.abort();},[...deps,intento]);
 return {data,error,reintentar:()=>setIntento(i=>i+1)};
}
export function EstadoCarga({error,reintentar}:{error:string;reintentar:()=>void}) {return <div className="reserva" aria-busy={!error}><p role={error?'alert':'status'}>{error||'Consultando datos locales…'}</p>{error&&<button onClick={reintentar}>Reintentar</button>}</div>;}
export function Paginacion({offset,total,hayMas,cambiar}:{offset:number;total:number;hayMas:boolean;cambiar:(n:number)=>void}) {return <div className="acciones"><button disabled={!offset} onClick={()=>cambiar(Math.max(0,offset-200))}>Anterior</button><span>Filas desde {offset+1} · total {total}</span><button disabled={!hayMas} onClick={()=>cambiar(offset+200)}>Siguiente</button></div>;}
