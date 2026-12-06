import { api } from '../api/client';
import { EstadoCarga, Procedencia, useConsulta } from '../components/Data';
export default function Pantalla(){const r=useConsulta(s=>api.metodologia(s),[]);return r.data?<>{r.data.datos.secciones.map(s=><section key={s.id}><h2>{s.titulo}</h2><p className="texto-plano">{s.texto}</p></section>)}<Procedencia sobre={r.data}/></>:<EstadoCarga {...r}/>;}
