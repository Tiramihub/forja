"""Descubrimiento, corrección global y confirmación (plan de la fase 9, §1 a §4).

Funciones puras sobre un `Mercado` ya cortado antes del holdout: el flujo
(`core/flujos/campana.py`) les pone el almacén, el registro y los ficheros.

- **Retorno medido:** el de la barra *t + 1*, de su apertura a su cierre, en las barras *t* donde la
  señal del patrón es cierta; el grupo se compara con el resto, como en la radiografía (t de Welch).
- **Tramos:** el tiempo anterior al corte se parte en descubrimiento (la primera fracción
  `reparto`) y confirmación. Una barra es de un tramo si *t* y *t + 1* caen en él: ningún retorno
  medido cruza la frontera.
- **Descubrimiento:** solo mira su tramo, con la estabilidad en tercios de ese tramo.
- **Confirmación:** una prueba a una cola en la dirección del descubrimiento.
"""

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
from scipy import stats

from core.binarias.cotizacion import SOSPECHOSA, contrato_anomalo
from core.campana.patrones import PatronCampana, grafo
from core.data.ficha import FichaSimbolo
from core.engine.compilar import Cache, evaluar_series
from core.engine.mercado import Mercado
from core.quantlab.herramientas import normalizar
from core.quantlab.mercado import MIN_N, _patron, benjamini_hochberg

ALFA = 0.05
REPARTO = 0.6
MARGEN_COSTE = 1.5


@dataclass
class Tramos:
    descubrimiento: np.ndarray  # máscara sobre las barras t
    confirmacion: np.ndarray
    frontera_ns: int


def tramos(m: Mercado, reparto: float = REPARTO) -> Tramos:
    ts = m.barra.ts
    n = len(ts)
    frontera = int(ts[0] + reparto * (int(ts[-1]) - int(ts[0])))
    t = np.arange(n)
    hay_siguiente = t < n - 1
    sig = np.r_[ts[1:], np.iinfo(np.int64).max]
    desc = hay_siguiente & (sig < frontera)
    conf = hay_siguiente & (ts >= frontera)
    return Tramos(desc, conf, frontera)


def retorno_siguiente(m: Mercado) -> np.ndarray:
    """El retorno de la barra *t + 1*, de su apertura a su cierre, sobre el **precio medio**
    (ADR-0056): con el bid, el spread que se dispara en el rollover parecía un movimiento."""
    b = m.barra
    mo, mc = b.mo(), b.mc()
    propia = (mc - mo) / mo
    r: np.ndarray = np.r_[propia[1:], np.nan]
    return r


def senales(
    m: Mercado, pats: list[PatronCampana], cache: Cache | None = None
) -> dict[str, np.ndarray]:
    """La señal de cada patrón, evaluada con su propio grafo (el de la estrategia)."""
    cache = {} if cache is None else cache
    out: dict[str, np.ndarray] = {}
    for p in pats:
        g = grafo(p, "largo", m.tf)
        ev = evaluar_series(g, m, cache=cache)
        v = np.asarray(ev.resolver(normalizar(g, "senal")), dtype=float)
        out[p.clave] = np.isfinite(v) & (v != 0.0)
    return out


@dataclass
class Descubierto:
    seccion: str
    patron: str
    n: int
    media: float
    base: float
    ventaja: float
    acierto: float
    p: float
    estable: bool
    q: float = 1.0
    hipotesis: bool = False

    def a_dict(self) -> dict[str, Any]:
        return asdict(self)


def descubrir(
    m: Mercado, pats: list[PatronCampana], t: Tramos, sen: dict[str, np.ndarray]
) -> list[Descubierto]:
    """Los patrones medidos en el tramo de descubrimiento (sin corregir todavía)."""
    r = retorno_siguiente(m)
    idx = np.flatnonzero(t.descubrimiento)
    rd = r[idx]
    tercio = np.minimum((np.arange(len(idx)) * 3) // max(len(idx), 1), 2)
    out: list[Descubierto] = []
    for p in pats:
        x = _patron(p.seccion, p.nombre, rd, sen[p.clave][idx], tercio)
        if x is None:
            continue
        out.append(Descubierto(p.seccion, p.nombre, x.n, x.media, x.base, x.ventaja, x.acierto,
                               x.p, x.estable))  # fmt: skip
    return out


def corregir(filas: list[Descubierto], alfa: float = ALFA) -> None:
    """Benjamini-Hochberg sobre todos los patrones de la campaña, de todos los activos y
    temporalidades a la vez. Hipótesis: significativo y estable en los tres tercios."""
    if not filas:
        return
    q = benjamini_hochberg(np.array([f.p for f in filas], dtype=float))
    for f, qq in zip(filas, q, strict=True):
        f.q = float(qq)
        f.hipotesis = bool(qq < alfa and f.estable and f.ventaja != 0)


@dataclass
class Confirmado:
    n: int
    media: float  # retorno medio del grupo en la confirmación
    base: float
    ventaja: float
    p: float  # a una cola, en la dirección del descubrimiento
    coste: float  # ida y vuelta, como fracción del precio
    bruto: float  # lo que gana la estrategia por operación antes de costes, en su dirección
    q: float = 1.0
    confirmada: bool = False
    cubre_coste: bool = False
    # Fase 11 (ADR-0057): la parte de sus barras cuyo retorno (la barra siguiente) entra o sale en
    # una barra de spread anómalo. En spot solo se marca: el spread ya se paga como coste.
    anomalos: float = 0.0
    sospechosa: bool = False

    def a_dict(self) -> dict[str, Any]:
        return asdict(self)


def confirmar(
    m: Mercado,
    ficha: FichaSimbolo,
    t: Tramos,
    senal: np.ndarray,
    direccion: int,
    margen: float = MARGEN_COSTE,
) -> Confirmado:
    """La medición única de una hipótesis en el tramo de confirmación."""
    r = retorno_siguiente(m)
    ok = t.confirmacion & np.isfinite(r)
    g = ok & senal
    resto = ok & ~senal
    coste = coste_por_operacion(m, ficha, g, direccion)
    if g.sum() < MIN_N or resto.sum() < MIN_N:
        return Confirmado(int(g.sum()), float("nan"), float("nan"), float("nan"), 1.0, coste,
                          float("nan"))  # fmt: skip
    a, b = r[g], r[resto]
    alternativa = "greater" if direccion > 0 else "less"
    p = 1.0
    if a.std() > 0 and b.std() > 0:
        p = float(stats.ttest_ind(a, b, equal_var=False, alternative=alternativa).pvalue)
    bruto = float(direccion * a.mean())
    c = Confirmado(int(g.sum()), float(a.mean()), float(b.mean()), float(a.mean() - b.mean()), p,
                   coste, bruto)  # fmt: skip
    c.cubre_coste = bool(bruto >= margen * coste)
    c.anomalos = float(contrato_anomalo(m, 1)[g].mean())
    c.sospechosa = c.anomalos > SOSPECHOSA
    return c


def coste_por_operacion(
    m: Mercado, ficha: FichaSimbolo, senal: np.ndarray, direccion: int
) -> float:
    """Lo que cuesta cada operación frente al retorno medido (el del precio medio de la barra
    *t + 1*), como fracción del precio: medio spread al entrar (en la apertura de *t + 1*), medio
    al salir (en la de *t + 2*) y la comisión de ida y vuelta. Igual para los dos lados: frente al
    medio, el largo compra medio spread por encima y vende medio por debajo, y el corto al revés.

    Justo antes del cierre diario del bróker el spread se dispara: la salida lo paga (lo destapó la
    primera campaña de verdad). Media, no mediana: los picos se pagan. `direccion` queda por si un
    día el coste depende del lado (swap)."""
    b = m.base
    t = np.flatnonzero(np.asarray(senal, bool))
    t = t[t + 1 < m.barra.n]
    if len(t) == 0:
        return float("nan")
    ke = np.minimum(m.i1[t], b.n - 1)
    ks = np.minimum(m.i1[t + 1], b.n - 1)
    precio = b.o[ke]
    spread = float(np.mean((b.ao[ke] - b.o[ke]) / (2 * b.o[ke])
                           + (b.ao[ks] - b.o[ks]) / (2 * b.o[ks])))  # fmt: skip
    if ficha.comision_modo == "pct_nominal_ida_vuelta":
        comision = ficha.comision / 100.0
    elif ficha.comision_modo == "por_lote_ida_vuelta":
        comision = ficha.comision / (ficha.contrato * float(np.median(precio)))
    else:
        comision = 0.0
    return spread + comision


def corregir_confirmaciones(conf: list[Confirmado], alfa: float = ALFA) -> None:
    """Benjamini-Hochberg sobre las hipótesis medidas. Confirmada: q < alfa con la ventaja en la
    dirección del descubrimiento (la prueba es a una cola: si cambia de signo, su p es alto)."""
    if not conf:
        return
    q = benjamini_hochberg(np.array([c.p for c in conf], dtype=float))
    for c, qq in zip(conf, q, strict=True):
        c.q = float(qq)
        c.confirmada = bool(qq < alfa)
