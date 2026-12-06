"""Movimiento sintético en UTM local; ninguna posición representa un camión real."""
import math
from numbers import Integral, Real

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import LineString, Point

ROTULO = 'SIMULADO: flota simulada, no son camiones reales; posiciones sintéticas sobre polilínea; NO verificada en mapa'


def numero(valor, nombre, minimo=0, estricto=False):
    if (isinstance(valor, bool) or not isinstance(valor, Real) or not math.isfinite(valor)
            or (valor <= minimo if estricto else valor < minimo)):
        raise ValueError(f'{nombre} inválido')
    return float(valor)


def entero(valor, nombre, minimo=1):
    if isinstance(valor, bool) or not isinstance(valor, Integral) or valor < minimo:
        raise ValueError(f'{nombre} debe ser entero >= {minimo}')


def proyectar(polilinea):
    """Valida WGS84 en la caja de Bolivia y devuelve (línea métrica, CRS)."""
    try:
        coords = np.asarray(list(polilinea.coords) if isinstance(polilinea, LineString) else polilinea, dtype=float)
        if (coords.ndim != 2 or coords.shape[0] < 2 or coords.shape[1] != 2
                or not np.isfinite(coords).all() or not ((coords[:, 0] >= -70) & (coords[:, 0] <= -57)
                & (coords[:, 1] >= -23) & (coords[:, 1] <= -9)).all()):
            raise ValueError('Polilínea inválida o fuera de Bolivia')
        geo = gpd.GeoSeries([LineString(coords)], crs=4326)
        crs = geo.estimate_utm_crs()
        linea = geo.to_crs(crs).iloc[0]
        if linea.length <= 0 or not linea.is_valid:
            raise ValueError('Polilínea de longitud cero o inválida')
        return linea, crs
    except (TypeError, OverflowError) as exc:
        raise ValueError('Polilínea inválida') from exc


def simular_flota(polilinea, velocidad_kmh=60, intervalo_s=30, ruido_m=0,
                   n_camiones=3, seed=0, inicio='2026-01-01', escalon_s=60,
                   duracion_s=None, *, transporte=None, episodios=None, alternativas=None,
                   politica="ahorro_estable", buffer_m=1000):
    """Muestras desde salida hasta llegada, incluida la llegada exacta.

    Salidas cada escalon_s. duracion_s limita la ventana desde inicio; camiones
    aún no despachados no aparecen. Ruido gaussiano independiente por eje UTM.
    Distancia se integra en metros UTM, aproximación local a distancia geodésica.
    """
    if transporte is not None:
        return _simular_transporte(polilinea, velocidad_kmh, intervalo_s, ruido_m,
            n_camiones, seed, inicio, escalon_s, duracion_s, transporte,
            episodios, alternativas, politica, buffer_m)
    linea, crs = proyectar(polilinea)
    v = numero(velocidad_kmh, 'velocidad', estricto=True) / 3.6
    paso = numero(intervalo_s, 'intervalo', estricto=True)
    ruido = numero(ruido_m, 'ruido')
    escalon = numero(escalon_s, 'escalon')
    entero(n_camiones, 'n_camiones'); entero(seed, 'seed', 0)
    inicio = pd.Timestamp(inicio)
    if pd.isna(inicio) or inicio.tzinfo is not None:
        raise ValueError('inicio debe ser fecha local Bolivia sin zona')
    viaje = linea.length / v
    horizonte = viaje + (n_camiones-1)*escalon if duracion_s is None else numero(duracion_s, 'duracion')
    muestras_estimadas = sum(max(0, math.ceil(min(viaje, horizonte-i*escalon)/paso)+1)
                             for i in range(n_camiones) if horizonte >= i*escalon)
    if muestras_estimadas > 500_000:
        raise ValueError('Demasiadas muestras (>500000); aumenta intervalo o reduce flota/ventana')
    rng = np.random.default_rng(seed)
    filas, puntos = [], []
    for i in range(n_camiones):
        disponible = min(viaje, horizonte-i*escalon)
        if disponible < 0:
            continue
        tiempos = np.unique(np.append(np.arange(0, disponible, paso), disponible))
        for s in tiempos:
            distancia = min(s*v, linea.length)
            p = linea.interpolate(distancia)
            dx, dy = rng.normal(0, ruido, 2)
            puntos.append(Point(p.x+dx, p.y+dy))
            filas.append(dict(id_camion=f'SIM-{i+1:03}', t=inicio+pd.Timedelta(seconds=i*escalon+s),
                              simulado=True, velocidad_kmh=velocidad_kmh, distancia_m=distancia,
                              rotulo=ROTULO))
    tabla = pd.DataFrame(filas, columns=['id_camion', 't', 'simulado', 'velocidad_kmh', 'distancia_m', 'rotulo'])
    gps = gpd.GeoSeries(puntos, crs=crs).to_crs(4326)
    tabla['lat'], tabla['lon'] = gps.y.to_numpy(), gps.x.to_numpy()
    return tabla


def ultimas_posiciones(polilinea, t, velocidad_kmh=60, intervalo_s=30,
                       ruido_m=0, n_camiones=3, seed=0):
    """Corte sintético O(n_camiones), cadencia GPS y llegada exacta."""
    linea, crs = proyectar(polilinea)
    v = numero(velocidad_kmh, 'velocidad', estricto=True)/3.6
    paso = numero(intervalo_s, 'intervalo', estricto=True)
    ruido = numero(ruido_m, 'ruido')
    entero(n_camiones, 'n_camiones'); entero(seed, 'seed', 0)
    viaje = linea.length/v
    rng = np.random.default_rng(seed)
    filas, puntos = [], []
    for i in range(n_camiones):
        disponible = viaje-i*viaje/n_camiones
        segundos = viaje if i == 0 else math.floor(disponible/paso)*paso
        distancia = min(segundos*v, linea.length)
        p = linea.interpolate(distancia)
        dx, dy = rng.normal(0, ruido, 2) if i else (0, 0)
        puntos.append(Point(p.x+dx, p.y+dy))
        filas.append(dict(id_camion=f'SIM-{i+1:03}', t=pd.Timestamp(t)-pd.Timedelta(seconds=disponible-segundos),
                          distancia_m=distancia, velocidad_kmh=velocidad_kmh,
                          simulado=True, rotulo=ROTULO))
    gps = gpd.GeoSeries(puntos, crs=crs).to_crs(4326)
    tabla = pd.DataFrame(filas)
    # Recorte exclusivamente del ruido en límites de la caja validada.
    tabla['lon'] = gps.x.to_numpy().clip(-70, -57)
    tabla['lat'] = gps.y.to_numpy().clip(-23, -9)
    return tabla


def _simular_transporte(polilinea, velocidad_kmh, intervalo_s, ruido_m, n_camiones,
                        seed, inicio, escalon_s, duracion_s, params, episodios,
                        alternativas, politica, buffer_m):
    """Replay de viajes con eventos viales comunes. No reconstruye reportes disponibles.

    El calendario real determina detenciones, nunca se usa su fin futuro para
    estimar residual. Alternativas utilizables: mismo origen/destino y prefijo
    compartido exacto (tolerancia métrica de 1 m); no inventa conexiones.
    """
    from .transporte import TransporteParams, evaluar_transporte
    from .residual import duracion_residual
    if not isinstance(params, TransporteParams):
        raise ValueError('transporte debe ser TransporteParams')
    if politica not in ('esperar', 'ahorro_estable'):
        raise ValueError('Política de transporte inválida')
    main, crs = proyectar(polilinea)
    speed = numero(velocidad_kmh, 'velocidad', estricto=True)/3.6
    step = numero(intervalo_s, 'intervalo', estricto=True)
    noise = numero(ruido_m, 'ruido')
    gap = numero(escalon_s, 'escalon')
    radius = numero(buffer_m, 'buffer', estricto=True)
    entero(n_camiones, 'n_camiones'); entero(seed, 'seed', 0)
    start = pd.Timestamp(inicio)
    if pd.isna(start) or start.tzinfo is not None:
        raise ValueError('inicio debe ser fecha local Bolivia sin zona')
    horizon = (main.length/speed + (n_camiones-1)*gap + 7*86400
               if duracion_s is None else numero(duracion_s, 'duracion'))
    if n_camiones*(math.ceil(horizon/step)+1) > 500000:
        raise ValueError('Demasiadas muestras (>500000); aumenta intervalo o reduce flota/ventana')
    end = start+pd.Timedelta(seconds=horizon)
    events = []
    eps = episodios.copy() if episodios is not None else pd.DataFrame()
    if not eps.empty:
        if eps.id_episodio.duplicated().any():
            raise ValueError('id_episodio debe ser único')
        for col in ('inicio', 'fin'):
            eps[col] = pd.to_datetime(eps[col], errors='raise')
            if eps[col].isna().any() or eps[col].dt.tz is not None:
                raise ValueError('Fechas de episodios inválidas')
        if (eps.fin < eps.inicio).any():
            raise ValueError('Fin de episodio anterior a inicio')
        for row in eps.to_dict('records'):
            p = gpd.GeoSeries([Point(row['longitud'], row['latitud'])], crs=4326).to_crs(crs).iloc[0]
            events.append(dict(row, zona=p.buffer(radius), fin_real=end if row['abierto'] else row['fin']))
    paths = [('principal', main, 0., 0.)]
    rejected = []
    catalog = alternativas or {}
    candidates = list(catalog.get('alternativas_por_exclusion', []))
    general = catalog.get('alternativa_general', catalog if 'geometria' in catalog else None)
    if general:
        candidates.append(general)
    seen = set()
    for i, alt in enumerate(candidates):
        try:
            line = gpd.GeoSeries([LineString(alt['geometria']['coordinates'])], crs=4326).to_crs(crs).iloc[0]
            if line.wkb in seen:
                continue
            seen.add(line.wkb)
            if not line.is_simple or not main.is_simple:
                raise ValueError('conexión ambigua')
            a, b = list(main.coords), list(line.coords)
            if Point(a[0]).distance(Point(b[0])) > 1 or Point(a[-1]).distance(Point(b[-1])) > 1:
                raise ValueError('origen/destino no coincidentes')
            common = 0
            while common < min(len(a), len(b)) and Point(a[common]).distance(Point(b[common])) <= 1:
                common += 1
            if common == min(len(a), len(b)):
                raise ValueError('sin divergencia válida')
            fork = Point(a[common-1])
            paths.append((f'alternativa-{i+1}', line, main.project(fork), line.project(fork)))
        except (ValueError, KeyError, TypeError):
            rejected.append(dict(alternativa=i, motivo='conexión inválida o ambigua; no se inventan enlaces'))
    # Spatial intersection intervals are independent of GPS noise.
    intervals = {}
    for name, line, _, _ in paths:
        spans = []
        for e in events:
            hit = line.intersection(e['zona'])
            parts = list(hit.geoms) if hasattr(hit, 'geoms') else [hit]
            for part in parts:
                if part.is_empty or part.geom_type != 'LineString' or part.length == 0:
                    continue
                x, y = line.project(Point(part.coords[0])), line.project(Point(part.coords[-1]))
                spans.append((min(x,y), max(x,y), e))
        intervals[name] = spans
    def active(e, t):
        return e['inicio'] <= t < e['fin_real']
    def residual(e, t):
        if eps.empty:
            return params.residual_media_h, params.residual_p90_h, 'SUPUESTO'
        reference = eps[(~eps.abierto.astype(bool)) & (eps.fin < t)]
        r = duracion_residual(reference, max(0., (t-e['inicio']).total_seconds()/86400))
        if r['estado'] != 'estimación empírica':
            return params.residual_media_h, params.residual_p90_h, 'SUPUESTO'
        return r['esperado_d']*24, max(r['esperado_d'], r['p90_d'])*24, 'empírico de cerrados anteriores; escenario adverso=max(media,P90); sesgo de censura'
    def wait_estimate(name, distance, t):
        relevant = {}
        for x,y,e in intervals[name]:
            if y>distance and active(e,t):
                eta = max(0.,x-distance)/speed/3600
                key = e['id_episodio']
                if key not in relevant or eta < relevant[key][1]:
                    relevant[key] = (e,eta)
        estimates = [(residual(e,t),eta) for e,eta in relevant.values()]
        # Concurrent-delay envelope. Remaining duration at decision is reduced
        # by travel to exposure; this remains a declared persistence scenario.
        return (max((max(0.,r[0]-eta) for r,eta in estimates), default=0.),
                max((max(0.,r[1]-eta) for r,eta in estimates), default=0.),
                sorted(set(r[2] for r,eta in estimates)))
    segments, summaries, decisions = [], [], []
    for i in range(n_camiones):
        ident = f'SIM-{i+1:03}'
        depart = start+pd.Timedelta(seconds=i*gap)
        if depart > end:
            summaries.append(dict(id_camion=ident, estado='pendiente de salida', llegada=None,
                                  costo_total_usd=0., espera_h=0., salida=depart))
            continue
        t, distance, traveled, waited = depart, 0., 0., 0.
        name, line = 'principal', main
        visited = {}
        truck_segments = []
        for iteration in range(100000):
            if t >= end or distance >= line.length-1e-7:
                break
            if name == 'principal':
                at_fork = [p for p in paths[1:] if abs(p[2]-distance)<.01 and (p[0] not in visited or visited[p[0]] < t)]
                best = None
                for candidate in at_fork:
                    visited[candidate[0]] = t
                    wm, wp, fuentes_principal = wait_estimate(name,distance,t)
                    am, ap, fuentes_alternativa = wait_estimate(candidate[0],candidate[3],t)
                    reco = evaluar_transporte(params, km_principal=(line.length-distance)/1000,
                        horas_principal=(line.length-distance)/speed/3600,
                        km_alternativa=(candidate[1].length-candidate[3])/1000,
                        horas_alternativa=(candidate[1].length-candidate[3])/speed/3600,
                        espera_media_h=wm, espera_p90_h=wp,
                        espera_alt_media_h=am, espera_alt_p90_h=ap,
                        transcurrido_h=(t-depart).total_seconds()/3600)
                    choose = politica == 'ahorro_estable' and reco['recomendacion'] == 'desviar'
                    record = dict(id_camion=ident,t=t,alternativa=candidate[0],
                                  ejecutada=False,politica=politica,fuentes_residual_principal=fuentes_principal,
                                  fuentes_residual_alternativa=fuentes_alternativa,**reco)
                    decisions.append(record)
                    if choose and (best is None or reco['costos_desviar_media_usd']<best[1]):
                        best = candidate, reco['costos_desviar_media_usd'], record
                if best:
                    best[2]['ejecutada'] = True
                    name,line,_,distance = best[0]
            blocked = [e for x,y,e in intervals[name]
                       if x-1e-7 <= distance < y-1e-7 and active(e,t)]
            temporal = [e['inicio'] for e in events if t < e['inicio'] <= end]
            temporal += [e['fin_real'] for e in events if t < e['fin_real'] <= end]
            next_time = min([end,*temporal])
            if blocked:
                next_time = min(next_time,t+pd.Timedelta(hours=params.reevaluacion_h))
                new_distance = distance
                state = 'esperando'
            else:
                boundaries = [x for x,y,e in intervals[name] if x>distance+1e-7]
                if name == 'principal':
                    boundaries += [p[2] for p in paths[1:] if p[2]>distance+.01 and p[0] not in visited]
                target = min([line.length,*boundaries])
                next_time = min(next_time,t+pd.Timedelta(seconds=(target-distance)/speed))
                new_distance = min(target,distance+(next_time-t).total_seconds()*speed)
                state = 'en alternativa' if name != 'principal' else 'circulando'
            if next_time <= t:
                raise ValueError('Evento sin avance temporal')
            dt = (next_time-t).total_seconds()
            truck_segments.append((t,next_time,line,distance,new_distance,traveled,waited,name,state))
            traveled += new_distance-distance
            waited += dt/3600 if blocked else 0
            t,distance = next_time,new_distance
        else:
            raise ValueError('Demasiados eventos; reduce horizonte')
        delivered = distance >= line.length-1e-7
        state = 'entregado' if delivered else ('esperando' if truck_segments and truck_segments[-1][-1]=='esperando' else 'en ruta')
        elapsed = (t-depart).total_seconds()/3600
        late = max(0,elapsed-params.plazo_entrega_h) if params.plazo_entrega_h is not None else 0
        cost = traveled/1000*params.costo_km_usd+waited*params.costo_espera_usd_h+late*params.penalizacion_retraso_usd_h
        summaries.append(dict(id_camion=ident,salida=depart,llegada=t if delivered else None,
            estado=state,ruta_utilizada=name,distancia_recorrida_m=traveled,espera_h=waited,
            duracion_h=elapsed,costo_total_usd=cost,costo_circulacion_usd=traveled/1000*params.costo_km_usd,
            costo_espera_usd=waited*params.costo_espera_usd_h,costo_retraso_usd=late*params.penalizacion_retraso_usd_h))
        segments.append((ident,depart,t,truck_segments,line,distance,traveled,waited,name,delivered))
    rng = np.random.default_rng(seed)
    rows, points = [], []
    for ident,depart,finish,segs,last_line,last_distance,total,waiting,last_name,delivered in segments:
        times = {depart,finish}
        times.update(depart+pd.Timedelta(seconds=float(s)) for s in np.arange(0,(finish-depart).total_seconds(),step))
        times.update(s[0] for s in segs); times.update(s[1] for s in segs)
        j=0
        for t in sorted(times):
            while j<len(segs)-1 and t>=segs[j][1]:
                j+=1
            if segs:
                a,b,line,x,y,base,wait,name,state=segs[j]
                fraction=min(1.,max(0.,(t-a).total_seconds()/(b-a).total_seconds()))
                d=x+(y-x)*fraction
                traveled=base+d-x
                waited=wait+((t-a).total_seconds()/3600 if state=='esperando' else 0)
            else:
                line,d,traveled,waited,name,state=last_line,last_distance,total,waiting,last_name,'circulando'
            arrived = delivered and t==finish
            if arrived:
                state='entregado'
            point=line.interpolate(d)
            dx,dy=rng.normal(0,noise,2) if not arrived else (0.,0.)
            points.append(Point(point.x+dx,point.y+dy))
            elapsed=(t-depart).total_seconds()/3600
            late=max(0.,elapsed-params.plazo_entrega_h) if params.plazo_entrega_h is not None else 0.
            cost=traveled/1000*params.costo_km_usd+waited*params.costo_espera_usd_h+late*params.penalizacion_retraso_usd_h
            rows.append(dict(id_camion=ident,t=t,simulado=True,rotulo=ROTULO,
                velocidad_kmh=0. if state in ('esperando','entregado') else velocidad_kmh,
                distancia_m=main.project(point),distancia_recorrida_m=traveled,
                estado=state,ruta_utilizada=name,costo_acumulado_usd=cost,espera_h=waited))
            if len(rows)>500000:
                raise ValueError('Demasiadas muestras incluyendo eventos (>500000)')
    columns=['id_camion','t','simulado','rotulo','velocidad_kmh','distancia_m',
             'distancia_recorrida_m','estado','ruta_utilizada','costo_acumulado_usd','espera_h']
    table=pd.DataFrame(rows,columns=columns)
    if points:
        gps=gpd.GeoSeries(points,crs=crs).to_crs(4326)
        table['lat']=gps.y.to_numpy().clip(-23,-9)
        table['lon']=gps.x.to_numpy().clip(-70,-57)
    else:
        table['lat']=pd.Series(dtype=float);table['lon']=pd.Series(dtype=float)
    table = table.sort_values(['t','id_camion']).reset_index(drop=True)
    table.attrs.update(viajes=summaries,decisiones=decisions,alternativas_descartadas=rejected,
        nota='Replay retrospectivo de exposición; no reconstruye reportes disponibles. Alternativas no verificadas.',
        horizonte_h=horizon/3600)
    return table
