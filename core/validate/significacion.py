"""Capa 8 de la suite (§9): ¿es la ventaja algo más que suerte o que la deriva del activo?

1. **Azar estratificado** (ADR-0005). Cada posición real tiene un gemelo al azar en su mismo
   trimestre y a su misma hora del bróker, con su dirección, sus distancias de stop y
   objetivo y su salida por tiempo, simulado con `simular_lote` (la maquinaria de salida del
   motor). La media de la estrategia debe superar el percentil 95 de las medias al azar,
   corregido con Šidák por la N efectiva.
2. **Control de beta** (estrategias de un solo lado). Referencia: entrar cada día a la hora
   mediana de las reales, con las mismas salidas. La regla debe ganarle con t ≥ 2 (Welch) y
   ser mejor fuera de muestra; si no, el motivo es «deriva del activo». Siempre se informa
   del espejo y del reparto por lado.

   **Cambio (ADR-0055):** en una regla de **calendario puro** (sus entradas solo dependen de la
   hora, el día o el mes) la hora es la regla, y «entrar cada día a la misma hora» sería la
   propia estrategia. Ahí la referencia es entrar en **cada barra** del mismo lado, con las mismas
   salidas (la deriva del activo sin hora), y el azar se estratifica solo por trimestre.
3. **Deflated Sharpe** (Bailey y López de Prado, 2014), con la N efectiva del registro.
4. **PBO por CSCV** (Bailey, Borwein, López de Prado y Zhu, 2014), con S = 16, solo con al
   menos 16 variantes distintas (ADR-0007).

**Unidades.** El resultado de una posición es el movimiento del precio entre la distancia del
stop (en R), o entre el precio de entrada si no lleva stop. Lleva el spread y el slippage de la
entrada y de la salida, no la comisión ni el swap: lo que se compara es la entrada, con las
mismas salidas; los costes los mide el embudo. Las salidas que dependen del camino (trailing,
breakeven, parcial, señal contraria, viernes) no se replican en los gemelos: salen por stop,
objetivo, la regla de tiempo de la orden o, si no la tiene, al cumplir la duración de la real.
"""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import combinations
from math import ceil, e, sqrt
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from scipy.stats import kurtosis, norm, skew, ttest_ind

from core.engine import nucleo as nu
from core.engine.mercado import Mercado
from core.engine.motor import Config, Resultado, limite_tiempo, slippage
from core.graph.catalogo import CATALOGO
from core.graph.esquema import Grafo
from core.optimize.espacio import Indice
from core.trials.registro import Registro
from core.validate.config import ConfigSignificacion
from core.validate.contexto import Contexto
from core.validate.tramos import MetricasTramo

EULER = 0.5772156649015329
GEMELOS_POR_LOTE = 2_000_000  # memoria de la simulación al azar


# --- posiciones y gemelos ---------------------------------------------------------


@dataclass(frozen=True)
class Posiciones:
    k: np.ndarray  # barra base de la entrada
    d: np.ndarray  # +1 largo, −1 corto
    entrada: np.ndarray
    dist_stop: np.ndarray  # NaN sin stop
    dist_obj: np.ndarray  # inf sin objetivo
    orden: np.ndarray  # índice de la orden en el plan
    duracion: np.ndarray  # barras base hasta la última salida
    resultado: np.ndarray  # en R (o en fracción del precio, sin stop)
    ts: np.ndarray  # entrada

    def __len__(self) -> int:
        return len(self.k)


def unidad(entrada: np.ndarray, dist_stop: np.ndarray) -> np.ndarray:
    u: np.ndarray = np.where(np.isfinite(dist_stop) & (dist_stop > 0), dist_stop, entrada)
    return u


def _numero_de_posicion(clave: np.ndarray, motivo: np.ndarray) -> np.ndarray:
    """Dos posiciones de una orden pueden entrar en la misma barra base y lado: cada cierre es
    una. Una parcial no cierra: va con el cierre que venga después."""
    cerradas: Counter[int] = Counter()
    numero = np.zeros(len(clave), np.int64)
    for i, (c, m) in enumerate(zip(clave.tolist(), motivo.tolist(), strict=True)):
        numero[i] = cerradas[c]
        if m != "parcial":
            cerradas[c] += 1
    return numero


def posiciones(m: Mercado, r: Resultado) -> Posiciones:
    """Las posiciones de una ejecución: las salidas parciales se juntan con su posición,
    ponderadas por sus lotes."""
    ops = r.operaciones
    if ops.num_rows == 0:
        v = np.array([])
        vi = np.array([], np.int64)
        return Posiciones(vi, v, v, v, v, vi, vi, v, vi)
    c = {n: ops.column(n).to_numpy(zero_copy_only=False) for n in ops.column_names}
    orden = np.array([r.plan.ordenes.index(o) for o in c["orden"]], np.int64)
    k = c["k_entrada"].astype(np.int64)
    d = c["direccion"].astype(np.float64)
    clave = (k * len(r.plan.ordenes) + orden) * 2 + (d > 0)
    numero = _numero_de_posicion(clave, c["motivo"])
    clave = clave * (int(numero.max()) + 1) + numero
    _, primera, grupo = np.unique(clave, return_index=True, return_inverse=True)
    pe = c["precio_entrada"]
    lotes = c["lotes"]
    mov = np.bincount(grupo, lotes * d * (c["precio_salida"] - pe)) / np.bincount(grupo, lotes)
    salida = np.zeros(len(primera), np.int64)
    np.maximum.at(salida, grupo, c["k_salida"].astype(np.int64))
    pe0, ds = pe[primera], c["dist_stop"][primera]
    return Posiciones(
        k=k[primera],
        d=d[primera],
        entrada=pe0,
        dist_stop=ds,
        dist_obj=c["dist_objetivo"][primera],
        orden=orden[primera],
        duracion=salida - k[primera],
        resultado=mov / unidad(pe0, ds),
        ts=c["entrada_ts"][primera],
    )


def _fraccion_comision(m: Mercado, cfg: Config, pe: np.ndarray, k: np.ndarray) -> np.ndarray:
    """La comisión de ida y vuelta de cada gemelo en fracción de su entrada, como el motor."""
    f = m.ficha
    if cfg.sin_costes or f.comision_modo == "ninguna":
        return np.zeros(len(pe))
    com = f.comision * cfg.comision_mult
    if f.comision_modo == "pct_nominal_ida_vuelta":
        return np.full(len(pe), com / 100.0)
    nominal = pe * f.contrato * m.conversion[k]
    return np.where(nominal > 0, com / nominal, 0.0)


def _accion_y_jbar(m: Mercado) -> tuple[np.ndarray, np.ndarray]:
    """La barra de la estrategia que actúa en cada barra base (la misma que usa el motor)."""
    b = m.base
    accion = np.full(b.n, -1, np.int64)
    validos = m.i1 < b.n
    accion[m.i1[validos]] = np.flatnonzero(validos)
    jbar = (np.searchsorted(m.i0, np.arange(b.n), side="right") - 1).astype(np.int64)
    return accion, jbar


def gemelos_k(
    m: Mercado,
    r: Resultado,
    cfg: Config,
    k: np.ndarray,
    d: np.ndarray,
    dist_stop: np.ndarray,
    dist_obj: np.ndarray,
    orden: np.ndarray,
    duracion: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Como `gemelos`, y además la barra base en que sale cada uno (para saber en qué día)."""
    b = m.base
    ao, ah, al, ac = (b.o, b.h, b.lo, b.c) if cfg.sin_costes else (b.ao, b.ah, b.al, b.ac)
    slip = slippage(m, cfg)
    pe = np.where(d > 0, ao[k] + slip[k], b.o[k] - slip[k])
    with np.errstate(invalid="ignore"):
        sl = np.where(np.isfinite(dist_stop), pe - d * dist_stop, -np.inf * d)
        tp = pe + d * dist_obj
    kt = limite_tiempo(r.plan, m, orden, k, duracion)
    oi = r.plan.o_int
    if len(orden) and ((oi[orden, nu.I_T_MODO] == 4).any() or (oi[orden, nu.I_TRAIL] == 2).any()):
        # El ROI escalonado y el trailing en % (ADR-0072), igual que el motor.
        fcom = _fraccion_comision(m, cfg, pe, k)
        accion, _ = _accion_y_jbar(m)
        xp, xi, _ = nu.simular_lote_salidas(
            k, d, pe, sl, tp, kt, orden.astype(np.int64), fcom, b.o, b.h, b.lo, b.c, ao, ah, al,
            ac, slip, oi, r.plan.o_real, (b.ts // 60_000_000_000).astype(np.float64), accion,
            m.barra.c, m.barra.ac if not cfg.sin_costes else m.barra.c,
        )  # fmt: skip
    else:
        xp, xi, _ = nu.simular_lote(k, d, sl, tp, kt, b.o, b.h, b.lo, b.c, ao, ah, al, ac, slip)
    res: np.ndarray = d * (xp - pe) / unidad(pe, dist_stop)
    return res, xi


def gemelos(
    m: Mercado,
    r: Resultado,
    cfg: Config,
    k: np.ndarray,
    d: np.ndarray,
    dist_stop: np.ndarray,
    dist_obj: np.ndarray,
    orden: np.ndarray,
    duracion: np.ndarray,
) -> np.ndarray:
    """Resultado de entradas a mercado en la apertura de las barras base `k`, con la
    maquinaria de salida del motor (ADR-0005)."""
    return gemelos_k(m, r, cfg, k, d, dist_stop, dist_obj, orden, duracion)[0]


# --- azar estratificado -----------------------------------------------------------


def alfa_sidak(confianza: float, n_efectiva: int) -> float:
    """El nivel por prueba que mantiene el global con N pruebas independientes."""
    return 1.0 - float(confianza ** (1.0 / max(1, n_efectiva)))


def simulaciones_azar(cfg: ConfigSignificacion, n_efectiva: int) -> int:
    """Las necesarias para resolver el p de Šidák, entre el mínimo y el tope."""
    alfa = alfa_sidak(cfg.confianza, n_efectiva)
    return int(min(cfg.azar_tope, max(cfg.azar_simulaciones, ceil(cfg.azar_resolucion / alfa))))


# Nodos de una regla de calendario puro (ADR-0055): filtros de reloj y su lógica.
CALENDARIO = frozenset({"filtro.calendario", "filtro.horario", "filtro.dia_semana",
                        "logica.y", "logica.o", "logica.no"})  # fmt: skip
FILTROS_DE_RELOJ = frozenset({"filtro.calendario", "filtro.horario", "filtro.dia_semana"})
EJECUCION = frozenset({"orden", "salida", "riesgo", "gestion", "guardian"})


def de_calendario(g: Grafo) -> bool:
    """Sus entradas solo dependen del reloj: todos los nodos que no ejecutan son filtros de hora,
    día o mes, o su lógica (y, o, no)."""
    senales = [n for n in g.nodos if CATALOGO.obtener(n.tipo).categoria not in EJECUCION]
    return (
        bool(senales)
        and all(n.tipo in CALENDARIO for n in senales)
        and any(n.tipo in FILTROS_DE_RELOJ for n in senales)
    )


def _estratos(m: Mercado, con_hora: bool = True) -> np.ndarray:
    """Trimestre y hora del bróker de cada barra base (solo trimestre, sin la hora)."""
    b = m.base
    mes = b.dia.astype("datetime64[D]").astype("datetime64[M]").astype(np.int64)
    estr: np.ndarray = (mes // 3) * 24 + (b.hora_broker // 60 if con_hora else 0)
    return estr


def estratificador(
    m: Mercado, pos: Posiciones, con_hora: bool = True, estratos: np.ndarray | None = None
) -> Callable[[np.random.Generator, int], np.ndarray]:
    """El sorteo estratificado de ADR-0005: `sortear(rng, f)` da `f` juegos de barras base de
    entrada, cada posición real con una al azar de su mismo trimestre y hora del bróker (la última
    barra no da para salir). En una regla de calendario la hora es la regla: solo el trimestre
    (ADR-0055). `estratos` (un valor por barra base) sustituye a esos estratos: la campaña en D1
    (ADR-0065) estratifica por trimestre y día de la semana."""
    todos = _estratos(m, con_hora) if estratos is None else np.asarray(estratos)
    estr = todos[: m.base.n - 1]
    orden_k = np.argsort(estr, kind="stable")
    codigos, inicios = np.unique(estr[orden_k], return_index=True)
    fines = np.r_[inicios[1:], len(orden_k)]
    est_pos = todos[pos.k]
    grupos_pos = [(c, np.flatnonzero(est_pos == c)) for c in np.unique(est_pos)]

    def sortear(rng: np.random.Generator, f: int) -> np.ndarray:
        kk = np.empty((f, len(pos)), np.int64)
        for c, cols in grupos_pos:
            i = np.searchsorted(codigos, c)
            if i < len(codigos) and codigos[i] == c:
                pool = orden_k[inicios[i] : fines[i]]
                kk[:, cols] = pool[rng.integers(0, len(pool), (f, len(cols)))]
            else:
                kk[:, cols] = pos.k[cols]
        return kk

    return sortear


@dataclass
class ResultadoAzar:
    operaciones: int
    media_real: float
    medias: np.ndarray  # media de cada simulación
    simulaciones: int
    n_efectiva: int
    alfa: float
    p: float
    percentil: float
    pasa: bool
    con_hora: bool = True  # sin la hora en una regla de calendario (ADR-0055)


def azar(
    ctx: Contexto, idx: Indice, cfg: ConfigSignificacion, n_efectiva: int, semilla: int
) -> ResultadoAzar:
    g = ctx.grafo_de(idx)
    m, r = ctx.ejecutar_motor(g, ctx.desde, ctx.fin)
    pos = posiciones(m, r)
    alfa = alfa_sidak(cfg.confianza, n_efectiva)
    s = simulaciones_azar(cfg, n_efectiva)
    _, _, total = ctx.tramos(ctx.ejecucion(m, r))
    if not len(pos):
        return ResultadoAzar(0, 0.0, np.array([]), s, n_efectiva, alfa, 1.0, 0.0, False)

    con_hora = not de_calendario(g)
    sortear = estratificador(m, pos, con_hora)

    rng = np.random.default_rng([semilla, 8])
    n_pos = len(pos)
    filas = max(1, GEMELOS_POR_LOTE // n_pos)
    medias = np.empty(s)
    for f0 in range(0, s, filas):
        f = min(filas, s - f0)
        kk = sortear(rng, f)
        res = gemelos(
            m,
            r,
            ctx.motor,
            kk.ravel(),
            np.tile(pos.d, f),
            np.tile(pos.dist_stop, f),
            np.tile(pos.dist_obj, f),
            np.tile(pos.orden, f),
            np.tile(pos.duracion, f),
        )
        medias[f0 : f0 + f] = res.reshape(f, n_pos).mean(axis=1)

    real = float(pos.resultado.mean())
    p = float((1 + np.sum(medias >= real)) / (s + 1))
    ctx.registro.registrar(
        ctx.prueba(
            g,
            "azar",
            total,
            extra={"azar.simulaciones": s, "azar.n_efectiva": n_efectiva},
            semilla=semilla,
        )
    )
    return ResultadoAzar(
        operaciones=n_pos,
        media_real=real,
        medias=medias,
        simulaciones=s,
        n_efectiva=n_efectiva,
        alfa=alfa,
        p=p,
        percentil=float(np.mean(medias < real)) * 100,
        pasa=p <= alfa,
        con_hora=con_hora,
    )


# --- control de beta --------------------------------------------------------------


def lados(g: Grafo) -> set[str]:
    return {
        str(n.params["direccion"].valor) if "direccion" in n.params else "largo"
        for n in g.nodos
        if n.tipo.startswith("orden.")
    }


def espejo(g: Grafo) -> Grafo:
    """La misma regla del otro lado: largo ↔ corto en cada orden."""
    datos = g.model_dump(mode="json")
    cambio = {"largo": "corto", "corto": "largo"}
    for n in datos["nodos"]:
        p = n.get("params", {}).get("direccion")
        if n["tipo"].startswith("orden."):
            if p is None:
                n.setdefault("params", {})["direccion"] = {"valor": "corto"}
            else:
                p["valor"] = cambio.get(p["valor"], p["valor"])
    return Grafo.model_validate(datos)


def tiene_espejo(g: Grafo) -> bool:
    """Una pendiente de un solo lado suele tener conectado solo su nivel (la compra límite en el
    mínimo de N barras): el del otro lado no se puede deducir, y no hay espejo que medir. Lo mismo
    un stop o un objetivo en un nivel (ADR-0070)."""
    cambio = {"largo": "corto", "corto": "largo"}
    lados = {}
    for n in g.nodos:
        if n.tipo.startswith("orden."):
            lado = str(n.params["direccion"].valor) if "direccion" in n.params else "largo"
            lados[n.id] = lado
            if (
                n.tipo != "orden.mercado"
                and lado in cambio
                and f"nivel_{cambio[lado]}" not in n.entradas
            ):
                return False
    # Igual con el stop y el objetivo en un nivel (ADR-0070): sin el nivel del otro lado, no hay
    # espejo que medir.
    for n in g.nodos:
        if n.tipo in ("salida.stop_nivel", "salida.objetivo_nivel"):
            orden = (n.entradas.get("orden") or "").split(".")[0]
            lado = lados.get(orden, "largo")
            if lado in cambio and f"nivel_{cambio[lado]}" not in n.entradas:
                return False
    return True


@dataclass(frozen=True)
class Lado:
    operaciones: int
    neto: float
    r_medio: float | None


@dataclass
class ResultadoBeta:
    aplica: bool  # solo a estrategias de un solo lado
    pasa: bool
    motivo: str | None
    media_real: float
    reparto: dict[str, Lado]
    espejo: MetricasTramo | None
    media_referencia: float | None = None
    t: float | None = None
    diferencia_oos: float | None = None
    hora: int | None = None
    referencia: np.ndarray = field(default_factory=lambda: np.array([]))
    referencia_tipo: str = "diaria"  # o «todas_las_barras» en una regla de calendario (ADR-0055)


def referencia_diaria(
    m: Mercado, r: Resultado, motor: Config, g: Grafo, pos: Posiciones, lg: set[str]
) -> tuple[np.ndarray, np.ndarray, np.ndarray, int | None, str]:
    """La referencia del control de beta (ADR-0005, ADR-0055): (barras base de entrada, resultado
    de cada una en R, barras base de salida, hora usada, tipo). Cada día, la primera barra base a
    la hora mediana de las entradas reales, con las mismas salidas; en una regla de calendario
    puro, la apertura de cada barra de la estrategia. `lg`: los lados de la regla (uno solo)."""
    b = m.base
    calendario = de_calendario(g)
    hora: int | None = None
    if calendario:
        k_ref = np.unique(m.i0[m.i0 < b.n - 1])
    else:
        hora = int(np.median(b.hora_broker[pos.k] // 60))
        cand = np.flatnonzero(b.hora_broker[: b.n - 1] // 60 == hora)
        k_ref = cand[np.r_[True, b.dia[cand][1:] != b.dia[cand][:-1]]] if len(cand) else cand
    tipo_ref = "todas_las_barras" if calendario else "diaria"
    sentido = 1.0 if lg == {"largo"} else -1.0
    n_ref = len(k_ref)
    con_stop = np.isfinite(pos.dist_stop)
    con_obj = np.isfinite(pos.dist_obj)
    precio = b.o[k_ref]
    ds = (
        np.median(pos.dist_stop[con_stop] / pos.entrada[con_stop]) * precio
        if con_stop.any()
        else np.full(n_ref, np.nan)
    )
    do = (
        np.median(pos.dist_obj[con_obj] / pos.entrada[con_obj]) * precio
        if con_obj.any()
        else np.full(n_ref, np.inf)
    )
    ref, k_sal = gemelos_k(
        m,
        r,
        motor,
        k_ref.astype(np.int64),
        np.full(n_ref, sentido),
        ds,
        do,
        np.full(n_ref, Counter(pos.orden.tolist()).most_common(1)[0][0], np.int64),
        np.full(n_ref, int(np.median(pos.duracion)), np.int64),
    )
    return k_ref.astype(np.int64), ref, k_sal, hora, tipo_ref


def control_beta(ctx: Contexto, idx: Indice, cfg: ConfigSignificacion) -> ResultadoBeta:
    g = ctx.grafo_de(idx)
    m, r = ctx.ejecutar_motor(g, ctx.desde, ctx.fin)
    pos = posiciones(m, r)
    ops = r.operaciones
    reparto: dict[str, Lado] = {}
    if ops.num_rows:
        d = ops.column("direccion").to_numpy()
        neto, rr = ops.column("neto").to_numpy(), ops.column("r").to_numpy()
        for nombre, signo in (("largo", 1), ("corto", -1)):
            sel = d == signo
            if sel.any():
                rs = rr[sel][np.isfinite(rr[sel])]
                reparto[nombre] = Lado(
                    int(sel.sum()), float(neto[sel].sum()), float(rs.mean()) if len(rs) else None
                )

    t_espejo = None
    pruebas = []
    if tiene_espejo(g):
        g_espejo = espejo(g)
        _, _, t_espejo = ctx.tramos(ctx.ejecutar_grafo(g_espejo, ctx.desde, ctx.fin))
        pruebas.append(ctx.prueba(g_espejo, "backtest", t_espejo, seleccion=False))

    media = float(pos.resultado.mean()) if len(pos) else 0.0
    lg = lados(g)
    if len(lg) != 1 or lg == {"ambos"}:
        ctx.registro.registrar_varias(pruebas)
        return ResultadoBeta(False, True, None, media, reparto, t_espejo)
    if len(pos) < 2:
        ctx.registro.registrar_varias(pruebas)
        return ResultadoBeta(True, False, "sin_operaciones", media, reparto, t_espejo)

    # Referencia: cada día, la primera barra base a la hora mediana de las entradas reales. En una
    # regla de calendario puro, la apertura de cada barra de la estrategia (ADR-0055).
    b = m.base
    k_ref, ref, _, hora, tipo_ref = referencia_diaria(m, r, ctx.motor, g, pos, lg)
    n_ref = len(k_ref)
    t = float(ttest_ind(pos.resultado, ref, equal_var=False).statistic) if n_ref >= 2 else 0.0
    t = t if np.isfinite(t) else 0.0
    p = ctx.particion
    en_oos = (pos.ts >= p.corte_is) & (pos.ts < p.corte)
    ref_ts = b.ts[k_ref]
    ref_oos = (ref_ts >= p.corte_is) & (ref_ts < p.corte)
    dif_oos = (
        float(pos.resultado[en_oos].mean() - ref[ref_oos].mean())
        if en_oos.any() and ref_oos.any()
        else float("-inf")
    )
    pasa = t >= cfg.beta_t_min and dif_oos > 0
    pruebas.append(
        ctx.prueba(
            g,
            "azar",
            None,
            metricas={"n": n_ref, "media_r": float(ref.mean()) if n_ref else None, "t": t},
            extra={"beta.referencia": tipo_ref, "beta.hora": -1 if hora is None else hora},
        )
    )
    ctx.registro.registrar_varias(pruebas)
    return ResultadoBeta(
        aplica=True,
        pasa=pasa,
        motivo=None if pasa else "deriva_del_activo",
        media_real=media,
        reparto=reparto,
        espejo=t_espejo,
        media_referencia=float(ref.mean()) if n_ref else None,
        t=t,
        diferencia_oos=dif_oos,
        hora=hora,
        referencia=ref,
        referencia_tipo=tipo_ref,
    )


# --- Deflated Sharpe --------------------------------------------------------------


def psr(sr: float, t: int, asimetria: float, curtosis: float, sr_ref: float = 0.0) -> float:
    """Probabilistic Sharpe Ratio (§9): probabilidad de que el Sharpe real supere `sr_ref`,
    con el Sharpe por observación, T observaciones y la curtosis sin restar 3."""
    den = 1.0 - asimetria * sr + (curtosis - 1.0) / 4.0 * sr**2
    if t < 2 or den <= 0:
        return 0.0
    return float(norm.cdf((sr - sr_ref) * sqrt(t - 1) / sqrt(den)))


def sr_umbral(varianza: float, n: int) -> float:
    """SR*: el Sharpe máximo esperado por azar tras N pruebas independientes (§9)."""
    if n <= 1 or varianza <= 0:
        return 0.0
    return sqrt(varianza) * (
        (1 - EULER) * float(norm.ppf(1 - 1 / n)) + EULER * float(norm.ppf(1 - 1 / (n * e)))
    )


def grupos(x: np.ndarray, umbral: float, bloque: int = 256) -> np.ndarray:
    """Agrupa las columnas por correlación, con líderes: cada columna se une al líder más
    correlacionado si pasa del umbral; si no, abre un grupo. Las columnas planas (sin
    varianza) forman un grupo aparte. Determinista: el orden es el de las columnas."""
    t, n = x.shape
    etiquetas = np.full(n, -1, np.int64)
    sd = x.std(axis=0)
    planas = ~(sd > 0)
    z = (x - x.mean(axis=0)) / np.where(planas, 1.0, sd) / sqrt(t)
    lideres = np.empty((n, t))
    etiqueta_lider = np.empty(n, np.int64)
    nl = 0
    siguiente = 0
    for b0 in range(0, n, bloque):
        cols = [i for i in range(b0, min(n, b0 + bloque)) if not planas[i]]
        if not cols:
            continue
        zb = z[:, cols]
        if nl:
            c = lideres[:nl] @ zb
            mejor = c.argmax(axis=0)
            ok = c[mejor, np.arange(len(cols))] > umbral
            etiquetas[np.array(cols)[ok]] = etiqueta_lider[mejor[ok]]
        nl0 = nl
        for j, i in enumerate(cols):
            if etiquetas[i] >= 0:
                continue
            if nl > nl0:
                c = lideres[nl0:nl] @ zb[:, j]
                m = int(c.argmax())
                if c[m] > umbral:
                    etiquetas[i] = etiqueta_lider[nl0 + m]
                    continue
            lideres[nl] = zb[:, j]
            etiqueta_lider[nl] = siguiente
            etiquetas[i] = siguiente
            siguiente += 1
            nl += 1
    if planas.any():
        etiquetas[planas] = siguiente
    return etiquetas


def _matriz(ruta: Path, columnas: list[str] | None = None) -> np.ndarray:
    t = pq.read_table(ruta, columns=columnas)
    cols = [c for c in t.column_names if c != "dia"]
    if not cols:
        return np.zeros((t.num_rows, 0))
    x = np.column_stack([t.column(c).to_numpy(zero_copy_only=False) for c in cols]).astype(float)
    distintas: np.ndarray = np.unique(np.nan_to_num(x), axis=1)
    return distintas


def _sharpe(x: np.ndarray) -> np.ndarray:
    sd = x.std(axis=0, ddof=1) if len(x) > 1 else np.zeros(x.shape[1])
    sr: np.ndarray = np.where(sd > 0, x.mean(axis=0) / np.where(sd > 0, sd, 1.0), 0.0)
    return sr


@dataclass
class ResultadoDSR:
    sr: float  # por día, sin anualizar
    t: int
    asimetria: float
    curtosis: float
    n_pruebas: int  # de selección, en el registro
    n_efectiva: int
    var_sr: float
    sr_umbral: float
    dsr: float
    pasa: bool


@dataclass(frozen=True)
class Familia:
    n_pruebas: int  # de selección, en el registro
    n_efectiva: int  # sin las pruebas de fuera (las aperturas del holdout)
    var_sr: float


def familia(registro: Registro, hash_familia: str, raiz: Path, umbral: float) -> Familia:
    """La N efectiva de una familia y la varianza de los Sharpe de sus grupos, con las
    matrices de retornos de sus pruebas de selección."""
    rutas, sin_retornos = registro.retornos_seleccion(hash_familia)
    por_fichero: dict[str, list[str]] = {}
    for ruta in rutas:
        fichero, col = ruta.split("#", 1)
        por_fichero.setdefault(fichero, []).append(col)
    srs: list[float] = []
    representantes: list[tuple[np.ndarray, np.ndarray]] = []  # (días, media del grupo)
    rutas_leidas = 0
    for fichero in sorted(por_fichero):
        # Otra versión pudo reescribir el fichero: lo que ya no está sigue contando en la N.
        camino = raiz / fichero
        hay = set(pq.read_schema(camino).names) if camino.is_file() else set()
        columnas = [c for c in dict.fromkeys(por_fichero[fichero]) if c in hay]
        sin_retornos += sum(c not in hay for c in por_fichero[fichero])
        rutas_leidas += sum(c in hay for c in por_fichero[fichero])
        if not columnas:
            continue
        x = _matriz(camino, ["dia", *columnas])
        if x.shape[1] == 0:
            continue
        dias = pq.read_table(camino, columns=["dia"]).column("dia").to_numpy()
        etiquetas = grupos(x, umbral)
        for g in np.unique(etiquetas):
            media = x[:, etiquetas == g].mean(axis=1)
            srs.append(float(_sharpe(media[:, None])[0]))
            representantes.append((np.asarray(dias), media))
    var_sr = float(np.var(srs, ddof=1)) if len(srs) > 1 else 0.0
    n_grupos = len(set(agrupar_entre_matrices(representantes, umbral)))
    return Familia(rutas_leidas + sin_retornos, max(1, n_grupos + sin_retornos), var_sr)


MIN_DIAS_COMUNES = 60  # por debajo, dos grupos de matrices distintas no se comparan


def agrupar_entre_matrices(
    representantes: list[tuple[np.ndarray, np.ndarray]], umbral: float
) -> list[int]:
    """Une los grupos de matrices distintas que se parecen (plan de la fase 2, pendiente): la
    correlación de sus medias sobre los días comunes, con líderes, como `grupos`. Dos grupos sin
    al menos `MIN_DIAS_COMUNES` días en común (ventanas del walk-forward que no se solapan)
    siguen separados: la N no baja sin pruebas de que son la misma idea. Devuelve la etiqueta de
    cada representante; el número de grupos es el de etiquetas distintas."""
    if not representantes:
        return []
    todos = np.unique(np.concatenate([d for d, _ in representantes]))
    m = np.full((len(todos), len(representantes)), np.nan)
    for j, (d, v) in enumerate(representantes):
        m[np.searchsorted(todos, d), j] = v
    lideres: list[int] = []
    etiquetas: list[int] = []
    for j in range(len(representantes)):
        mejor, cual = -np.inf, -1
        if lideres:
            ok = ~np.isnan(m[:, lideres]) & ~np.isnan(m[:, [j]])
            n = ok.sum(axis=0)
            for k, li in enumerate(lideres):
                if n[k] < MIN_DIAS_COMUNES:
                    continue
                a, b = m[ok[:, k], li], m[ok[:, k], j]
                if a.std() > 0 and b.std() > 0:
                    c = float(np.corrcoef(a, b)[0, 1])
                    if c > mejor:
                        mejor, cual = c, k
        if cual >= 0 and mejor > umbral:
            etiquetas.append(cual)
        else:
            etiquetas.append(len(lideres))
            lideres.append(j)
    return etiquetas


def dsr_de(rd: np.ndarray, fam: Familia, minimo: float, extra: int = 0) -> ResultadoDSR:
    """El Deflated Sharpe de unos retornos diarios. `extra`: pruebas que no están en la
    familia del registro pero cuentan (las aperturas del holdout en el examen)."""
    rd = rd[np.isfinite(rd)]
    sd = float(rd.std(ddof=1)) if len(rd) > 1 else 0.0
    sr = float(rd.mean() / sd) if sd > 0 else 0.0
    asim = float(skew(rd)) if sd > 0 else 0.0
    curt = float(kurtosis(rd, fisher=False)) if sd > 0 else 3.0
    n_efectiva = fam.n_efectiva + extra
    # Suelo de la varianza: la del Sharpe estimado de una estrategia sin ventaja con T
    # observaciones. Sin matrices de retornos (backtests a mano) V[SR] saldría 0 y la N no
    # contaría nada.
    nula = 1.0 / (len(rd) - 1) if len(rd) > 1 else 0.0
    umbral = sr_umbral(max(fam.var_sr, nula), n_efectiva)
    dsr = psr(sr, len(rd), asim, curt, umbral)
    return ResultadoDSR(
        sr=sr,
        t=len(rd),
        asimetria=asim,
        curtosis=curt,
        n_pruebas=fam.n_pruebas,
        n_efectiva=n_efectiva,
        var_sr=fam.var_sr,
        sr_umbral=umbral,
        dsr=dsr,
        pasa=dsr >= minimo,
    )


def deflated_sharpe(
    ctx: Contexto, idx: Indice, cfg: ConfigSignificacion, extra: int = 0
) -> ResultadoDSR:
    """El de la estrategia elegida sobre el tramo anterior al corte."""
    fam = familia(ctx.registro, ctx.familia, ctx.raiz, cfg.correlacion_grupo)
    ej = ctx.ejecutar(idx, ctx.desde, ctx.fin)
    return dsr_de(ej.retornos, fam, cfg.dsr_min, extra)


# --- PBO --------------------------------------------------------------------------


def _sr_sumas(s: np.ndarray, q: np.ndarray, c: np.ndarray) -> np.ndarray:
    media = s / c
    with np.errstate(invalid="ignore", divide="ignore"):
        var = (q - s**2 / c) / (c - 1)
        sr: np.ndarray = np.where(var > 1e-300, media / np.sqrt(np.maximum(var, 1e-300)), -np.inf)
    return sr


def pbo(x: np.ndarray, s: int = 16) -> tuple[float, np.ndarray]:
    """Probability of Backtest Overfitting por CSCV: las T filas (días) se parten en S
    bloques seguidos; en cada una de las C(S, S/2) combinaciones, la variante con mejor
    Sharpe dentro de muestra se mide fuera por su rango relativo ω, y λ = ln(ω / (1 − ω)).
    PBO es la fracción de combinaciones con λ ≤ 0. Devuelve (PBO, los λ)."""
    t, n = x.shape
    bloques = np.array_split(np.arange(t), s)
    suma = np.stack([x[b].sum(axis=0) for b in bloques])
    cuad = np.stack([(x[b] ** 2).sum(axis=0) for b in bloques])
    cnt = np.array([len(b) for b in bloques], np.float64)
    combos = np.array(list(combinations(range(s), s // 2)))
    logits = np.empty(len(combos))
    lote = max(1, 2_000_000 // max(n, 1))
    for c0 in range(0, len(combos), lote):
        cc = combos[c0 : c0 + lote]
        dentro = np.zeros((len(cc), s))
        dentro[np.arange(len(cc))[:, None], cc] = 1.0
        fuera = 1.0 - dentro
        sr_is = _sr_sumas(dentro @ suma, dentro @ cuad, (dentro @ cnt)[:, None])
        sr_oos = _sr_sumas(fuera @ suma, fuera @ cuad, (fuera @ cnt)[:, None])
        mejor = sr_is.argmax(axis=1)
        v = sr_oos[np.arange(len(cc)), mejor][:, None]
        rango = (sr_oos < v).sum(axis=1) + ((sr_oos == v).sum(axis=1) + 1) / 2
        w = rango / (n + 1)
        logits[c0 : c0 + len(cc)] = np.log(w / (1 - w))
    return float(np.mean(logits <= 0)), logits


@dataclass
class ResultadoPBO:
    aplica: bool
    variantes: int  # distintas
    pasa: bool
    pbo: float | None = None
    logits: np.ndarray = field(default_factory=lambda: np.array([]))


def pbo_de(ruta: Path, cfg: ConfigSignificacion) -> ResultadoPBO:
    """El PBO de la matriz de retornos de una optimización (variantes × días), sin fabricar
    variantes (ADR-0007): las columnas repetidas cuentan una vez."""
    x = _matriz(ruta)
    n = x.shape[1]
    if n < cfg.pbo_min_variantes or x.shape[0] < 2 * cfg.pbo_particiones:
        return ResultadoPBO(False, n, True)
    valor, logits = pbo(x, cfg.pbo_particiones)
    return ResultadoPBO(True, n, valor < cfg.pbo_max, valor, logits)
