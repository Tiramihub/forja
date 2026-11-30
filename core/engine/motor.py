"""Interfaz del motor: `ejecutar(grafo, mercado, config) -> Resultado`.

Costes activos por defecto (principio 6): spread real (bid/ask), comisión y swap de la
ficha, y un slippage de un cuarto del spread de la barra en cada ejecución a mercado o por stop,
al entrar y al salir (ADR-0033 y ADR-0034). `Config(sin_costes=True)` los quita todos, incluido
el spread, y el resultado lo dice.
"""

from dataclasses import dataclass, field, replace
from typing import Any, Literal

import numpy as np
import pyarrow as pa

from core.data.formato import ts_a_iso
from core.data.tiempo import DIA_NS, DIAS_SEMANA
from core.engine import nucleo as nu
from core.engine.compilar import Cache, Plan, compilar
from core.engine.mercado import Mercado
from core.graph.catalogo import CATALOGO, Catalogo
from core.graph.esquema import Grafo

_DIAS = {"lunes": 0, "martes": 1, "miercoles": 2, "jueves": 3, "viernes": 4}

ModoSlippage = Literal["spread", "fijo", "aleatorio", "atr"]
# Lotes (plan de la fase 14, ADR-0060). «reales»: el mínimo y el paso de la ficha, como el bróker.
# «exactos»: sin redondeo ni mínimo, para que la validación mida la ventaja con el riesgo pedido
# y no pierda entradas; el margen y el lote máximo siguen aplicándose.
ModoLotes = Literal["reales", "exactos"]
LOTE_EXACTO = 1e-9  # el mínimo y el paso con lotes exactos
# Lo que el motor descarta y hay que enseñar: el nombre de cada evento que cuenta.
DESCARTES = (nu.RECHAZO_LOTE, nu.RECHAZO_MARGEN, nu.OCO_AMBIGUO, nu.SIN_NIVEL, nu.MAX_POS,
             nu.CANCELADA, nu.NIVEL_LADO, nu.RR_MINIMO)  # fmt: skip
# El valor de cada modo si no se dice otro: el de `spread` es el de por defecto de la cuenta
# (ADR-0034); los demás, el de siempre.
SLIPPAGE_VALOR: dict[str, float] = {"spread": 0.25, "fijo": 1.0, "aleatorio": 1.0, "atr": 1.0}


@dataclass(frozen=True)
class Config:
    capital: float = 10_000.0
    apalancamiento: float = 100.0
    stop_out_pct: float = 50.0
    slippage: ModoSlippage = "spread"
    # Fracción del spread de la barra (spread), puntos (fijo; aleatorio: el máximo) o fracción
    # del ATR (atr).
    slippage_valor: float = SLIPPAGE_VALOR["spread"]
    # Escenario de estrés del Monte Carlo: el slippage de cada barra por un número al azar entre
    # 0 y 2, con la semilla. Misma media, más variación (ADR-0034).
    slippage_azar: bool = False
    semilla: int = 0
    sin_costes: bool = False
    # Estrés de la suite (Monte Carlo de §9, familias 4 y 6). En un backtest normal, 1, 1 y 0.
    spread_mult: float = 1.0  # el ask pasa a bid + k · spread
    comision_mult: float = 1.0
    retraso_barras: int = 0  # cada decisión se ejecuta N barras de la estrategia más tarde
    # Paridad con el tester: las barras de antes solo calientan los indicadores. No abre nada
    # hasta entonces, como un EA que empieza a correr en esa fecha.
    operar_desde_ns: int | None = None
    # Paridad con el tester (ADR-0030): llena en el nivel aunque haya gap y respeta las sesiones
    # de la ficha. Un backtest no lo usa: el gap es un coste real, y el motor se queda con él.
    como_tester: bool = False
    lotes: ModoLotes = "reales"


@dataclass
class Resultado:
    operaciones: Any  # pa.Table
    equity: np.ndarray  # al cierre de cada barra de la estrategia
    equity_ts: np.ndarray
    eventos: Any  # pa.Table
    config: Config
    plan: Plan
    sin_costes: bool
    extra: dict[str, Any] = field(default_factory=dict)
    # Cuántas veces descartó el motor una orden, por tipo, y los episodios de rechazo por lote y
    # por margen. No se corta aunque la tabla de eventos se llene.
    descartes: dict[str, int] = field(default_factory=dict)


def _calendario_base(m: Mercado) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    dia = m.base.dia
    cambio = np.r_[True, dia[1:] != dia[:-1]]
    num = np.cumsum(cambio) - 1
    inicios = np.flatnonzero(cambio)
    sig = np.r_[inicios[1:], m.base.n][num]
    dow = (dia[inicios] + 3) % 7
    return num.astype(np.int64), cambio, sig.astype(np.int64), dow.astype(np.int64)


def _retrasar(plan: Plan, r: int) -> Plan:
    """El plan con cada decisión desplazada `r` barras de la estrategia: lo que se decidía al
    cierre de j se decide al cierre de j + r, con la información de j (§9, retrasos)."""

    def mover(a: np.ndarray, relleno: float | bool) -> np.ndarray:
        out = np.full_like(a, relleno)
        if r < a.shape[1]:
            out[:, r:] = a[:, : a.shape[1] - r]
        return out

    return replace(
        plan,
        senal=mover(plan.senal, False),
        co_senal=mover(plan.co_senal, False),
        nivel_l=mover(plan.nivel_l, np.nan),
        nivel_c=mover(plan.nivel_c, np.nan),
        s_val=mover(plan.s_val, np.nan),
        t_val=mover(plan.t_val, np.nan),
        tr_dist=mover(plan.tr_dist, np.nan),
        mantener=None if plan.mantener is None else mover(plan.mantener, False),
    )


def _operar_desde(plan: Plan, m: Mercado, desde_ns: int) -> Plan:
    """El plan sin las decisiones que se ejecutarían antes de `desde_ns`."""
    ts = np.r_[m.base.ts, np.iinfo(np.int64).max]
    antes = ts[np.minimum(m.i1, m.base.n)] < desde_ns
    senal = plan.senal.copy()
    senal[:, antes] = False
    return replace(plan, senal=senal)


def _fijos(m: Mercado) -> tuple[np.ndarray, ...]:
    """Arrays del motor que solo dependen del mercado, calculados una vez por mercado."""
    fijos: tuple[np.ndarray, ...] | None = m.memo.get("motor")
    if fijos is None:
        b = m.base
        num, inicio, sig, dow = _calendario_base(m)
        accion = np.full(b.n, -1, np.int64)
        validos = m.i1 < b.n
        accion[m.i1[validos]] = np.flatnonzero(validos)
        jbar = (np.searchsorted(m.i0, np.arange(b.n), side="right") - 1).astype(np.int64)
        fijos = (
            num, inicio, sig, dow, accion, jbar,
            b.dia_semana.astype(np.int64), b.hora_broker.astype(np.int64), m.i0.astype(np.int64),
        )  # fmt: skip
        m.memo["motor"] = fijos
    return fijos


def _abierto(m: Mercado) -> np.ndarray:
    """Por barra base, si su inicio cae en una sesión de la ficha."""
    local = m.calendario.local(m.base.ts)
    dia = (np.floor_divide(local, DIA_NS) + 3) % 7  # 0 = lunes
    minuto = (local % DIA_NS) // (60 * 10**9)
    abierto = np.zeros(m.base.n, np.bool_)
    for s in m.ficha.sesiones:
        horas = [int(x[:2]) * 60 + int(x[3:]) for x in (s.desde, s.hasta)]
        dias = np.isin(dia, [DIAS_SEMANA.index(d) for d in s.dias])
        abierto |= dias & (minuto >= horas[0]) & (minuto < horas[1])
    return abierto


def slippage(m: Mercado, c: Config) -> np.ndarray:
    """Slippage de cada barra base, en precio. Va en contra en las entradas y en las salidas a
    mercado o por stop (ADR-0033)."""
    n = m.base.n
    if c.sin_costes or c.slippage_valor == 0:
        return np.zeros(n)
    slip = _slippage_base(m, c)
    if c.slippage_azar:
        rng = np.random.Generator(np.random.PCG64([c.semilla, 34]))
        slip = slip * rng.uniform(0.0, 2.0, n)
    return slip


def _slippage_base(m: Mercado, c: Config) -> np.ndarray:
    n = m.base.n
    if c.slippage == "spread":
        # El spread de los datos, sin el `spread_mult` del estrés; uno negativo cuenta como 0.
        spread: np.ndarray = np.maximum(np.nan_to_num(m.base.ao - m.base.o), 0.0)
        return spread * c.slippage_valor
    if c.slippage == "fijo":
        return np.full(n, c.slippage_valor * m.ficha.punto)
    if c.slippage == "aleatorio":
        rng = np.random.Generator(np.random.PCG64(c.semilla))
        return rng.uniform(0.0, c.slippage_valor, n) * m.ficha.punto
    from core.indicators.volatilidad import atr

    b = m.barra
    a = atr(b.h, b.lo, b.c, 14)
    jbar = np.searchsorted(m.i0, np.arange(n), side="right") - 1
    return np.nan_to_num(c.slippage_valor * a[np.maximum(jbar - 1, 0)])


def limite_tiempo(
    plan: Plan, m: Mercado, orden: np.ndarray, k: np.ndarray, duracion: np.ndarray
) -> np.ndarray:
    """Barra base de la salida por tiempo de una posición de `orden` abierta en la barra base
    `k`, con la regla de la orden (§7). Si la orden no sale por tiempo, la de `duracion`
    barras base. Lo usa la simulación en lote de entradas al azar (ADR-0005)."""
    _, _, sig, _, _, jbar, _, _, i0 = _fijos(m)
    n, nj = m.base.n, len(i0)
    modo = plan.o_int[orden, nu.I_TI_MODO]
    jb = jbar[k] + plan.o_int[orden, nu.I_TI_N]
    por_barras = np.where(jb < nj, i0[np.minimum(jb, nj - 1)], n)
    limite: np.ndarray = np.where(modo == 1, por_barras, np.where(modo == 2, sig[k], k + duracion))
    return limite.astype(np.int64)


def ejecutar(
    grafo: Grafo,
    m: Mercado,
    config: Config | None = None,
    catalogo: Catalogo = CATALOGO,
    cache: Cache | None = None,
) -> Resultado:
    """`cache`: ver `core/engine/compilar.py` (solo para un mismo mercado)."""
    c = config or Config()
    # Como el tester (la paridad), el modelo congelado en todas las barras, como el EA.
    plan = compilar(grafo, m, catalogo, cache, congelado_siempre=c.como_tester)
    return ejecutar_plan(plan, m, c)


def ejecutar_plan(plan: Plan, m: Mercado, config: Config | None = None) -> Resultado:
    """El motor sobre un plan ya compilado. El replay (plan de la fase 7, §4) monta el suyo con
    las órdenes manuales y pasa por aquí: los mismos costes y la misma simulación."""
    c = config or Config()
    if c.retraso_barras > 0:
        plan = _retrasar(plan, c.retraso_barras)
    if c.operar_desde_ns is not None:
        plan = _operar_desde(plan, m, c.operar_desde_ns)
    b = m.base
    ao, ah, al, ac = b.ao, b.ah, b.al, b.ac
    sac = m.barra.ac
    if c.sin_costes:
        ao, ah, al, ac = b.o, b.h, b.lo, b.c
        sac = m.barra.c
    elif c.spread_mult != 1.0:
        k = c.spread_mult
        ao, ah, al, ac = (x + k * (y - x) for x, y in ((b.o, ao), (b.h, ah), (b.lo, al), (b.c, ac)))
        sac = m.barra.c + k * (sac - m.barra.c)
    num, inicio, sig, dow, accion, jbar, dia_sem, hora, i0 = _fijos(m)
    f = m.ficha
    com_modo = {"ninguna": 0, "por_lote_ida_vuelta": 1, "pct_nominal_ida_vuelta": 2}[
        f.comision_modo
    ]
    swap_modo = {"puntos": 0, "dinero_por_lote": 1, "pct_anual": 2}[f.swap_modo]
    cuenta = np.array(
        [
            c.capital,
            c.apalancamiento,
            c.stop_out_pct,
            f.contrato,
            f.punto,
            LOTE_EXACTO if c.lotes == "exactos" else f.lote_min,
            f.lote_max,
            LOTE_EXACTO if c.lotes == "exactos" else f.lote_paso,
            f.stops_nivel_min_puntos,
            0 if c.sin_costes else com_modo,
            0.0 if c.sin_costes else f.comision * c.comision_mult,
            swap_modo,
            0.0 if c.sin_costes else f.swap_largo,
            0.0 if c.sin_costes else f.swap_corto,
            _DIAS[f.triple_swap_dia],
            1.0 if c.como_tester else 0.0,
        ],
        dtype=np.float64,
    )
    ops, ev, equity, n_ops, n_ev = nu.simular(
        b.o, b.h, b.lo, b.c, ao, ah, al, ac,
        num, inicio, sig, dow, dia_sem, hora,
        m.conversion, slippage(m, c),
        accion, jbar, i0, m.barra.c, sac,
        plan.o_int, plan.o_real, plan.senal, plan.nivel_l, plan.nivel_c, plan.s_val, plan.t_val,
        plan.tr_dist, plan.co_senal, plan.g_bloqueo, plan.r_tope, plan.sh_cond, plan.prop,
        plan.ks, cuenta,
        _abierto(m) if c.como_tester else np.ones(b.n, np.bool_),
        (b.ts // 60_000_000_000).astype(np.float64),
        plan.mantener if plan.mantener is not None else np.zeros(plan.senal.shape, np.bool_),
    )  # fmt: skip
    return Resultado(
        operaciones=_tabla_operaciones(ops[:n_ops], m, plan),
        equity=equity[np.minimum(m.i1, b.n) - 1],
        equity_ts=m.barra.ts,
        eventos=_tabla_eventos(ev[:n_ev], m, plan),
        config=c,
        plan=plan,
        sin_costes=c.sin_costes,
        descartes=_descartes(ev),
    )


def aviso_descartes(d: dict[str, int]) -> str | None:
    """Lo que el motor descartó y cambia la medida, en una frase; None si no descartó nada de
    eso. Las cancelaciones y el máximo de posiciones son el funcionamiento normal de una orden:
    van en el recuento, no en el aviso."""
    partes = []
    if d.get("rechazo_lote_minimo"):
        partes.append(f"{d['episodios_lote']} entradas por lote por debajo del mínimo "
                      f"({d['rechazo_lote_minimo']} intentos)")  # fmt: skip
    if d.get("rechazo_margen"):
        partes.append(f"{d['episodios_margen']} entradas por falta de margen "
                      f"({d['rechazo_margen']} intentos)")  # fmt: skip
    if d.get("oco_ambiguo_descartado"):
        partes.append(f"{d['oco_ambiguo_descartado']} OCO con los dos niveles tocados")
    if d.get("orden_sin_nivel"):
        partes.append(f"{d['orden_sin_nivel']} órdenes sin nivel")
    if d.get("nivel_del_lado_equivocado"):
        partes.append(f"{d['nivel_del_lado_equivocado']} órdenes con el stop o el objetivo del "
                      "lado equivocado")  # fmt: skip
    if d.get("beneficio_riesgo_minimo"):
        partes.append(f"{d['beneficio_riesgo_minimo']} entradas por debajo del beneficio/riesgo "
                      "mínimo")  # fmt: skip
    return f"El motor descartó {', '.join(partes)}." if partes else None


def _descartes(ev: np.ndarray) -> dict[str, int]:
    cont = ev[ev.shape[0] - nu.N_CONT :, 3]
    d = {nu.EVENTOS[c]: int(cont[c]) for c in DESCARTES}
    d["episodios_lote"] = int(cont[nu.C_EPI_LOTE])
    d["episodios_margen"] = int(cont[nu.C_EPI_MARGEN])
    return d


def _tabla_operaciones(ops: np.ndarray, m: Mercado, plan: Plan) -> Any:
    ops = ops[np.lexsort((ops[:, 4], ops[:, 3]))] if len(ops) else ops
    col = {nombre: ops[:, k] for k, nombre in enumerate(nu.COLUMNAS_OPS)}
    k_ent = col["k_entrada"].astype(np.int64)
    k_sal = col["k_salida"].astype(np.int64)
    ts = m.base.ts
    return pa.table(
        {
            "orden": pa.array([plan.ordenes[int(o)] for o in col["orden"]], pa.string()),
            "direccion": pa.array(col["direccion"].astype(np.int8)),
            "lotes": pa.array(col["lotes"]),
            "entrada_ts": pa.array(ts[k_ent], pa.int64()),
            "salida_ts": pa.array(ts[k_sal], pa.int64()),
            "k_entrada": pa.array(k_ent),
            "k_salida": pa.array(k_sal),
            "precio_entrada": pa.array(col["precio_entrada"]),
            "precio_salida": pa.array(col["precio_salida"]),
            "motivo": pa.array([nu.MOTIVOS[int(x)] for x in col["motivo"]], pa.string()),
            "bruto": pa.array(col["bruto"]),
            "comision": pa.array(col["comision"]),
            "swap": pa.array(col["swap"]),
            "neto": pa.array(col["neto"]),
            "mae": pa.array(col["mae"]),
            "mfe": pa.array(col["mfe"]),
            "noches": pa.array(col["noches"].astype(np.int64)),
            "r": pa.array(col["r"]),
            "riesgo": pa.array(col["riesgo"]),
            "dist_stop": pa.array(col["dist_stop"]),
            "dist_objetivo": pa.array(col["dist_objetivo"]),
            "regimen": pa.array(_regimen_al_entrar(m, k_ent), pa.string()),
        }
    )


def regimen_de_barras(m: Mercado) -> np.ndarray:
    """El estado del clasificador de 7 estados en cada barra de la estrategia (-1 si aún no hay).
    Se calcula una vez por mercado: el optimizador ejecuta miles de veces sobre el mismo."""
    if "regimen" not in m.memo:
        from core.regime.clasificador import clasificar

        b = m.barra
        m.memo["regimen"] = clasificar(b.h, b.lo, b.c).estado
    estado: np.ndarray = m.memo["regimen"]
    return estado


def _regimen_al_entrar(m: Mercado, k_ent: np.ndarray) -> list[str | None]:
    """El régimen de la última barra cerrada antes de la entrada: con el que se decidió."""
    if len(k_ent) == 0:
        return []
    from core.regime.clasificador import ESTADOS

    estado = regimen_de_barras(m)
    j = np.searchsorted(m.i0, k_ent, side="right") - 2  # la barra anterior a la de la entrada
    return [ESTADOS[int(estado[x])] if x >= 0 and estado[x] >= 0 else None for x in j]


def _tabla_eventos(ev: np.ndarray, m: Mercado, plan: Plan) -> Any:
    k = ev[:, 0].astype(np.int64)
    return pa.table(
        {
            "ts": pa.array([ts_a_iso(int(t)) for t in m.base.ts[k]], pa.string()),
            "evento": pa.array([nu.EVENTOS[int(x)] for x in ev[:, 1]], pa.string()),
            "orden": pa.array(
                [plan.ordenes[int(o)] if o >= 0 else None for o in ev[:, 2]], pa.string()
            ),
            "valor": pa.array(ev[:, 3]),
        }
    )
