"""Motor diario vectorizado sobre réplicas; no contiene bucles por réplica."""
import numpy as np


def ejecutar(params, bloqueos, escenario, disponibilidad, bloqueo_alternativa):
    """Matrices (réplicas, días). Despachos en 0,L,2L; primer arribo en L.

    Arribos antes de demanda, mantenimiento sobre saldo al cierre. Cada pedido
    es demanda*L. Pedidos vencidos se acumulan sin caducar y todos se liberan el
    primer día libre. Sin backorder: cada faltante se pierde. Seguridad añadida
    al inicial: original en 1/2, mitigada en 3. Alternativa sólo en 3, con pedido
    pendiente y regla estricta costo_extra < costo_quiebre*demanda. Se paga una
    vez por día de intento disponible, incluso si su riesgo propio impide llegar;
    cubre todos los pedidos retenidos. Los uniformes externos fijan las decisiones
    de disponibilidad por réplica/episodio (máximo entre activos del día);
    riesgo propio por réplica/día histórico, compartido por todos los pedidos.

    deficit_pico_t = max(0, max_d(demanda acumulada - arribos acumulados
    - stock_inicial_t)), sin seguridad, con el calendario de arribos del escenario.
    Es la seguridad adicional mínima para evitar TODAS las ventas perdidas en
    ese horizonte, no el máximo faltante diario ni la demanda con backorder.
    """
    n, h = bloqueos.shape
    seguridad = params.stock_seguridad_mitigado_t if escenario == 3 else params.stock_seguridad_t
    stock = np.full(n, params.stock_inicial_t + seguridad, dtype=float)
    pendientes = np.zeros(n)
    virtual = np.full(n, params.stock_inicial_t, dtype=float)
    pico = np.zeros(n)
    faltantes = np.zeros((n, h))
    inventarios = np.zeros((n, h))
    extras = np.zeros((n, h))
    llegadas = np.zeros((n, h))
    desvios = np.zeros((n, h), dtype=bool)
    for d in range(h):
        if d > 0 and d % params.lead_time_dias == 0:
            pendientes += params.demanda_diaria_t * params.lead_time_dias
        bloqueado = bloqueos[:, d] if escenario != 1 else np.zeros(n, dtype=bool)
        desvio = (bloqueado & (pendientes > 0) & (escenario == 3) & params.usar_alternativa
                  & (disponibilidad[:, d] < params.p_alternativa_disponible)
                  & (params.costo_extra_alternativa_usd_por_dia < params.costo_quiebre_usd_por_t * params.demanda_diaria_t))
        desvios[:, d] = desvio
        extras[:, d] = desvio * params.costo_extra_alternativa_usd_por_dia
        libre = ~bloqueado | (desvio & (bloqueo_alternativa[:, d] >= params.p_bloqueo_alternativa))
        llegada = np.where(libre, pendientes, 0)
        pendientes -= llegada
        llegadas[:, d] = llegada
        stock += llegada
        faltantes[:, d] = np.maximum(params.demanda_diaria_t-stock, 0)
        stock = np.maximum(stock-params.demanda_diaria_t, 0)
        inventarios[:, d] = stock
        virtual += llegada-params.demanda_diaria_t
        pico = np.maximum(pico, -virtual)
    costos = (faltantes * params.costo_quiebre_usd_por_t
              + inventarios * params.costo_mantener_usd_por_t_dia + extras)
    return dict(faltantes=faltantes, inventarios=inventarios, llegadas=llegadas,
                costos=costos, deficit_pico_t=pico, desvios=desvios)
