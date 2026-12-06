import type { Coordenada, Geometria, Parametro, Params } from './api/types';
export const numero = (n: number | null | undefined) => n == null ? 'Sin dato' : new Intl.NumberFormat('es-BO', { maximumFractionDigits: 2 }).format(n);
export const fecha = (s: string | null) => s ? new Intl.DateTimeFormat('es-BO', { timeZone: 'America/La_Paz', dateStyle: 'short', timeStyle: 'short', hourCycle: 'h23' }).format(new Date(s)) : 'Sin dato';
export function color(indice: number | null, insuficiente: boolean) {
 if (insuficiente || indice == null) return '#9AA7A0';
 const t = Math.max(0, Math.min(1, indice));
 const a = t < .5 ? [43,181,160] : [242,183,5], b = t < .5 ? [242,183,5] : [214,73,51];
 return `rgb(${a.map((v,i)=>Math.round(v+((b[i]??v)-v)*(t<.5?t*2:(t-.5)*2))).join(',')})`;
}
/** Proyección local equirectangular para presentación esquemática. */
export function projection(g: Geometria) {
 const points = g.geojson.features.flatMap(f=>f.geometry.coordinates);
 if (!points.length) return [];
 const lat = points.reduce((s,p)=>s+p[1],0)/points.length*Math.PI/180;
 const local = ([x,y]: Coordenada): Coordenada => [x*Math.cos(lat),-y];
 const xy=points.map(local), xs=xy.map(p=>p[0]),ys=xy.map(p=>p[1]);
 const minX=Math.min(...xs),minY=Math.min(...ys), scale=Math.min(700/(Math.max(...xs)-minX||1),260/(Math.max(...ys)-minY||1));
 return g.geojson.features.map(f=>({ id:f.id, nombre:f.properties.nombre, points:f.geometry.coordinates.map(p=>{const [x,y]=local(p);return [40+(x-minX)*scale,40+(y-minY)*scale] as Coordenada;}) }));
}
export const ordenarId = (a: string,b: string) => {const x=a.split(':').map(Number),y=b.split(':').map(Number); for(let i=0;i<Math.max(x.length,y.length);i++){const d=(x[i]??0)-(y[i]??0);if(d)return d;}return 0;};
export function validar(params: Partial<Params>, campos: Parametro[]) {
 return campos.filter(p=>{const v=params[p.nombre];return p.json==='boolean'?typeof v!=='boolean':typeof v!=='number'||!Number.isFinite(v)||(p.json==='integer'&&!Number.isInteger(v))||v<(p.minimo??-Infinity)||v>(p.maximo_transporte??p.maximo??Infinity);}).map(p=>`Revisa ${p.nombre.replaceAll('_',' ')}.`);
}
export function histograma(values:number[]) {
 if(!values.length)return [];
 const min=Math.min(...values),max=Math.max(...values),step=(max-min)/10||1;
 return Array.from({length:max===min?1:10},(_,i)=>({desde:min+i*step,hasta:min+(i+1)*step,n:values.filter(v=>Math.min(9,Math.floor((v-min)/step))===i).length}));
}
