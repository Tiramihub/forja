"""Vigilancia de la cotización (plan de la fase 11, ADR-0057).

El precio medio quita la parte simétrica del rollover, pero no la asimétrica: si el ask se abre más
que el bid, el medio se mueve sin que el mercado lo haga. Es lo que dio el falso «AUDJPY jueves» de
la fase 10.

- **Barra anómala:** su spread de apertura o el de cierre supera `UMBRAL` veces la referencia: la
  mediana de las medianas diarias de ese spread en los `DIAS` días del bróker anteriores (sin el
  propio). Es causal (solo mira hacia atrás). No se compara con la misma hora de otros días: el
  rollover pasa cada día a la misma hora y se compararía consigo mismo (se vio al probarlo, y lo
  aprobó Adrián). Con datos reales marca entre el 1 % y el 6 % de las barras, casi todas en el
  rollover y en las noticias.
- **Contrato anómalo:** el que entra (apertura de *t + 1*) o vence (cierre de *t + N*) en una barra
  anómala. Lo demás no cuenta para el resultado del contrato.
- **Regla sospechosa:** más de `SOSPECHOSA` de sus contratos son anómalos.
"""

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from core.engine.mercado import Mercado, Serie

UMBRAL = 2.0
DIAS = 20
MIN_PREVIOS = 5  # con menos días de referencia, no se marca nada
SOSPECHOSA = 0.2


def _referencia(x: np.ndarray, dia: np.ndarray, dias: int) -> np.ndarray:
    """Por barra, la mediana de las medianas diarias de `x` en los `dias` días anteriores al suyo;
    NaN con menos de `MIN_PREVIOS` días."""
    unicos, inv = np.unique(dia, return_inverse=True)
    orden = np.argsort(inv, kind="stable")
    cortes = np.flatnonzero(np.diff(inv[orden])) + 1
    diaria = np.array([np.median(x[g]) for g in np.split(orden, cortes)])
    ref_dia = np.full(len(unicos), np.nan)
    for k in range(MIN_PREVIOS, min(dias, len(unicos))):
        ref_dia[k] = np.median(diaria[:k])
    if len(unicos) > dias:
        ref_dia[dias:] = np.median(sliding_window_view(diaria[:-1], dias), axis=1)
    out: np.ndarray = ref_dia[inv]
    return out


def anomalas(b: Serie, umbral: float = UMBRAL, dias: int = DIAS) -> tuple[np.ndarray, np.ndarray]:
    """Si el spread de apertura y el de cierre de cada barra son anómalos."""
    out = []
    for s in (b.ao - b.o, b.ac - b.c):
        ref = _referencia(np.asarray(s, np.float64), np.asarray(b.dia), dias)
        out.append(np.isfinite(ref) & (ref > 0) & (s > umbral * ref))
    return out[0], out[1]


def anomalas_de(m: Mercado) -> tuple[np.ndarray, np.ndarray]:
    """`anomalas` de las barras de la estrategia, guardado en la memoria del mercado."""
    clave = f"cotizacion:{UMBRAL}:{DIAS}"
    if clave not in m.memo:
        m.memo[clave] = anomalas(m.barra)
    a: tuple[np.ndarray, np.ndarray] = m.memo[clave]
    return a


def contrato_anomalo(m: Mercado, vencimiento: int) -> np.ndarray:
    """Por barra *t*: si el contrato abierto tras su cierre entra o vence en una barra anómala."""
    apertura, cierre = anomalas_de(m)
    n = len(apertura)
    t = np.arange(n)
    entra = np.minimum(t + 1, n - 1)
    vence = np.minimum(t + vencimiento, n - 1)
    out: np.ndarray = apertura[entra] | cierre[vence]
    return out
