"""El replay (§12; plan de la fase 7, §4): operar a mano barra a barra con el mismo motor.

Cada orden manual se decide al cierre de una barra de la estrategia y se ejecuta en la apertura de
la siguiente, como cualquier señal (sin lookahead). Comprar y vender abren una posición con su
lote y, si se dan, un stop y un objetivo a una distancia en precio; cerrar cierra todo lo abierto.

No hay simulación aparte: las órdenes se traducen a un plan del motor (una fila por orden, con su
señal solo en su barra) y pasan por `ejecutar_plan`. Las fichas de costes, el slippage, el swap y
las métricas son las de un backtest. El mercado que llega aquí ya viene cortado antes del holdout
(ADR-0037): ver `core/flujos/replay.py`.
"""

from dataclasses import dataclass
from typing import Literal

import numpy as np

from core.engine import nucleo as nu
from core.engine.compilar import Plan
from core.engine.mercado import Mercado

Accion = Literal["compra", "venta", "cerrar"]


class ErrorReplay(ValueError):
    pass


@dataclass(frozen=True)
class OrdenManual:
    ts: int  # apertura (ns) de la barra de la estrategia en cuyo cierre se decide
    accion: Accion
    lotes: float = 0.01
    stop: float | None = None  # distancia en precio desde la entrada; None: sin stop
    objetivo: float | None = None


def barra_de(m: Mercado, ts: int) -> int:
    """El índice de la barra de la estrategia que abre en `ts` (o la que lo contiene)."""
    j = int(np.searchsorted(m.barra.ts, ts, side="right")) - 1
    if j < 0:
        raise ErrorReplay("la orden es anterior a la primera barra del replay")
    return j


def plan_manual(m: Mercado, ordenes: list[OrdenManual]) -> Plan:
    """El plan del motor con las órdenes manuales. Cerrar marca la salida por señal en todas las
    filas: el motor cierra en la apertura siguiente lo que esté abierto. Las órdenes de después de
    la última barra aún no se han dado (el replay se rebobinó): no entran."""
    ultima = int(m.barra.ts[-1]) if m.barra.n else -1
    ordenes = [o for o in ordenes if o.ts <= ultima]
    aperturas = [o for o in ordenes if o.accion != "cerrar"]
    cierres = [barra_de(m, o.ts) for o in ordenes if o.accion == "cerrar"]
    nj = m.barra.n
    no = max(1, len(aperturas))  # sin aperturas, una fila muerta: el motor necesita una
    o_int = np.zeros((no, nu.N_INT), np.int64)
    o_real = np.zeros((no, nu.N_REAL))
    senal = np.zeros((no, nj), np.bool_)
    s_val = np.full((no, nj), np.nan)
    t_val = np.full((no, nj), np.nan)
    co_senal = np.zeros((no, nj), np.bool_)
    o_int[:, nu.I_MAX] = 1
    o_int[:, nu.I_DIR] = 1
    o_int[:, nu.I_CONTRARIA] = 1
    o_real[:, nu.R_R_VAL] = 0.01
    if cierres:
        co_senal[:, cierres] = True
    for i, o in enumerate(aperturas):
        if o.lotes <= 0:
            raise ErrorReplay("el lote de una orden manual tiene que ser positivo")
        for nombre, d in (("stop", o.stop), ("objetivo", o.objetivo)):
            if d is not None and not d > 0:
                raise ErrorReplay(f"la distancia del {nombre} tiene que ser positiva")
        j = barra_de(m, o.ts)
        o_int[i, nu.I_DIR] = 1 if o.accion == "compra" else -1
        o_real[i, nu.R_R_VAL] = float(o.lotes)  # riesgo por lote fijo (I_R_MODO = 0)
        senal[i, j] = True
        if o.stop is not None:
            o_int[i, nu.I_S_MODO] = 1
            s_val[i, j] = float(o.stop)
        if o.objetivo is not None:
            o_int[i, nu.I_T_MODO] = 1
            t_val[i, j] = float(o.objetivo)
    return Plan(
        ordenes=[f"manual_{i + 1}" for i in range(no)],
        o_int=o_int,
        o_real=o_real,
        senal=senal,
        nivel_l=np.full((no, nj), np.nan),
        nivel_c=np.full((no, nj), np.nan),
        s_val=s_val,
        t_val=t_val,
        tr_dist=np.full((no, nj), np.nan),
        co_senal=co_senal,
        g_bloqueo=np.zeros((no, nj), np.bool_),
        r_tope=np.zeros((no, nj)),
        sh_cond=np.zeros((no, nj), np.int64),
        prop=np.zeros(nu.N_PROP),
        ks=np.zeros(nu.N_KS),
    )
