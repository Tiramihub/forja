"""El contrato binario (plan de la fase 10, ADR-0056): Forja lo mide, nunca lo ejecuta.

- **Contrato:** dirección, vencimiento en barras (*N*) y pago (la fracción que gana si acierta).
  Señal al cierre de *t*; entra en la apertura de *t + 1* y se liquida al cierre de *t + N*, los
  dos sobre el **precio medio** (bid + ask) / 2. Gana si el precio de vencimiento queda del lado del
  contrato; un empate exacto es una pérdida.
- **Punto de equilibrio:** 1 / (1 + pago). Con el 80 %, acertar el 55,6 % de las veces.
- **Rendimiento esperado** por unidad apostada: acierto × pago − (1 − acierto).
- **Cuenta cada encendido** de la señal, no cada barra en que sigue encendida, y **sin solapes**:
  no abre otro contrato hasta que vence el anterior (como quien opera uno a la vez). Dos contratos
  que se pisan no son independientes, y la prueba binomial los trataría como si lo fueran.
- **Prueba:** binomial a una cola frente al mayor de el punto de equilibrio y la **tasa base** (el
  acierto de entrar en todas las barras del tramo del mismo lado y vencimiento): ganar por la
  deriva del activo no es una ventaja (la idea del ADR-0005).
"""

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
from numba import njit
from scipy import stats

from core.engine.mercado import Mercado

PAGO = 0.8
VENCIMIENTOS = (1, 3, 5)
MIN_CONTRATOS = 30


def equilibrio(pago: float) -> float:
    return 1.0 / (1.0 + pago)


def rendimiento(acierto: float, pago: float) -> float:
    return acierto * pago - (1.0 - acierto)


def encendidos(senal: np.ndarray) -> np.ndarray:
    """La primera barra de cada racha de la señal."""
    s = np.asarray(senal, bool)
    out: np.ndarray = s & ~np.r_[False, s[:-1]]
    return out


@njit(cache=True)
def _sin_solapes(idx: np.ndarray, vencimiento: int) -> np.ndarray:  # pragma: no cover (numba)
    out = np.zeros(len(idx), np.bool_)
    libre = -1
    for i in range(len(idx)):
        if idx[i] >= libre:
            out[i] = True
            libre = idx[i] + vencimiento
    return out


def contratos(senal: np.ndarray, valido: np.ndarray, vencimiento: int) -> np.ndarray:
    """Las barras *t* en que se abre un contrato: encendidos de la señal, válidos, y cada uno
    después de que venza el anterior (el de *t* vence al cierre de *t + N*; el siguiente puede
    salir del cierre de *t + N*)."""
    cand = np.flatnonzero(encendidos(senal) & valido)
    out = np.zeros(len(senal), bool)
    out[cand[_sin_solapes(cand.astype(np.int64), int(vencimiento))]] = True
    return out


@dataclass
class Resultados:
    """Por barra *t*: si un contrato de vencimiento *N* abierto tras su cierre gana en largo o en
    corto, y si se puede liquidar (*t + N* existe)."""

    gana_largo: np.ndarray
    gana_corto: np.ndarray
    valido: np.ndarray
    fin: np.ndarray  # índice de la barra de vencimiento (t + N), recortado al final
    vencimiento: int = 1
    anomalo: np.ndarray | None = None  # entra o vence en una barra de spread anómalo (fase 11)


def resultados(m: Mercado, vencimiento: int, *, sin_anomalas: bool = False) -> Resultados:
    """Con `sin_anomalas`, los contratos que entran o vencen en una barra de spread anómalo no son
    válidos (la campaña binaria desde el contrato 3, ADR-0057)."""
    from core.binarias.cotizacion import contrato_anomalo

    b = m.barra
    n = b.n
    mo, mc = b.mo(), b.mc()
    t = np.arange(n)
    fin = np.minimum(t + vencimiento, n - 1)
    entrada = np.r_[mo[1:], np.nan]  # la apertura de t + 1
    valido = (t + vencimiento < n) & np.isfinite(entrada)
    salida = mc[fin]
    anomalo = contrato_anomalo(m, vencimiento) & valido
    if sin_anomalas:
        valido = valido & ~anomalo
    return Resultados(valido & (salida > entrada), valido & (salida < entrada), valido, fin,
                      vencimiento, anomalo)  # fmt: skip


@dataclass
class MedidaBinaria:
    n: int  # contratos (encendidos)
    aciertos: int
    acierto: float
    base: float  # la tasa base del mismo lado y vencimiento en el tramo
    exigido: float  # el mayor de el punto de equilibrio y la base
    p: float  # binomial a una cola frente a lo exigido
    rendimiento: float  # esperado por unidad apostada, con el pago
    q: float = 1.0

    def a_dict(self) -> dict[str, Any]:
        return asdict(self)


def medir(
    r: Resultados,
    senal: np.ndarray,
    direccion: int,
    pago: float,
    tramo: np.ndarray,
) -> MedidaBinaria:
    """El contrato en un tramo: `tramo` marca las barras *t* cuyo contrato entero (de *t + 1* a
    *t + N*) cae dentro de él."""
    gana = r.gana_largo if direccion > 0 else r.gana_corto
    todos = tramo & r.valido
    base = float(gana[todos].mean()) if todos.any() else float("nan")
    sel = contratos(senal, todos, r.vencimiento)
    n = int(sel.sum())
    exigido = max(equilibrio(pago), base if np.isfinite(base) else 0.0)
    if n < MIN_CONTRATOS:
        acierto = float(gana[sel].mean()) if n else float("nan")
        return MedidaBinaria(n, int(gana[sel].sum()), acierto, base, exigido, 1.0,
                             rendimiento(acierto, pago) if n else float("nan"))  # fmt: skip
    k = int(gana[sel].sum())
    p = float(stats.binomtest(k, n, exigido, alternative="greater").pvalue)
    acierto = k / n
    return MedidaBinaria(n, k, acierto, base, exigido, p, rendimiento(acierto, pago))


def pago_de_equilibrio(acierto: float) -> float:
    """El pago con el que un acierto dado queda justo en el equilibrio: (1 − acierto) / acierto."""
    return (1.0 - acierto) / acierto if acierto > 0 else float("inf")


PAGOS = tuple(round(0.70 + 0.02 * i, 2) for i in range(12))  # del 70 % al 92 %


def sensibilidad_al_pago(aciertos: int, n: int, base: float, alfa: float = 0.05) -> dict[str, Any]:
    """Con los contratos ya medidos (no es una prueba nueva): el pago de equilibrio, el menor pago
    (en pasos de un punto, del 50 % al 100 %) con el que la prueba frente a lo exigido sigue dando
    p < `alfa`, y la tabla de `PAGOS`."""

    def p_de(pago: float) -> float:
        exigido = max(equilibrio(pago), base if np.isfinite(base) else 0.0)
        if n < MIN_CONTRATOS or exigido >= 1.0:
            return 1.0
        return float(stats.binomtest(aciertos, n, exigido, alternative="greater").pvalue)

    acierto = aciertos / n if n else float("nan")
    minimo = next((q / 100 for q in range(50, 101) if p_de(q / 100) < alfa), None)
    tabla = [
        {"pago": q, "equilibrio": equilibrio(q), "p": p_de(q),
         "rendimiento": rendimiento(acierto, q) if n else float("nan")}
        for q in PAGOS
    ]  # fmt: skip
    return {
        "equilibrio": pago_de_equilibrio(acierto) if n else float("nan"),
        "minimo": minimo,
        "tabla": tabla,
    }


def tramo_de_contratos(m: Mercado, tramo_t: np.ndarray, frontera_ns: int | None, antes: bool,
                       vencimiento: int) -> np.ndarray:  # fmt: skip
    """Las barras *t* de `tramo_t` cuyo vencimiento también cae de su lado de la frontera."""
    ts = m.barra.ts
    fin = np.minimum(np.arange(len(ts)) + vencimiento, len(ts) - 1)
    if frontera_ns is None:
        return tramo_t.copy()
    lado = ts[fin] < frontera_ns if antes else ts[fin] >= frontera_ns
    out: np.ndarray = tramo_t & lado & (np.arange(len(ts)) + vencimiento < len(ts))
    return out


def estable(r: Resultados, senal: np.ndarray, direccion: int, pago: float,
            tramo: np.ndarray) -> bool:  # fmt: skip
    """El acierto supera lo exigido en cada tercio del tramo (como la radiografía)."""
    idx = np.flatnonzero(tramo)
    if len(idx) < 3:
        return False
    for parte in np.array_split(idx, 3):
        sub = np.zeros_like(tramo)
        sub[parte] = True
        mm = medir(r, senal, direccion, pago, sub)
        if not (mm.n and mm.acierto > mm.exigido):
            return False
    return True
