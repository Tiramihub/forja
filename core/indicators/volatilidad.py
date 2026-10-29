"""ATR, Bollinger y desviación estándar con las fórmulas de `MQL5/Indicators/Examples`.

Ojo: el ATR de MT5 es la **media simple** del rango verdadero, no el suavizado de Wilder.
"""

import numpy as np
from numba import njit

from core.indicators.medias import sma


def rango_verdadero(h: np.ndarray, lo: np.ndarray, c: np.ndarray) -> np.ndarray:
    h, lo, c = (np.asarray(v, np.float64) for v in (h, lo, c))
    tr = np.full(len(c), np.nan)
    if len(c) > 1:
        tr[1:] = np.maximum(h[1:], c[:-1]) - np.minimum(lo[1:], c[:-1])
    return tr


def atr(h: np.ndarray, lo: np.ndarray, c: np.ndarray, periodo: int) -> np.ndarray:
    """Primer valor en el índice `periodo` (TR[1..periodo] / periodo), como `ATR.mq5`."""
    tr = rango_verdadero(h, lo, c)
    out = np.full(len(tr), np.nan)
    if len(tr) > periodo:
        out[1:] = sma(tr[1:], periodo)
    return out


@njit(cache=True)
def _desv(x: np.ndarray, media: np.ndarray, periodo: int, desde: int) -> np.ndarray:
    n = x.shape[0]
    out = np.full(n, np.nan)
    for i in range(desde, n):
        s = 0.0
        for j in range(periodo):
            d = x[i - j] - media[i]
            s += d * d
        out[i] = np.sqrt(s / periodo)
    return out


def desviacion(x: np.ndarray, periodo: int) -> np.ndarray:
    """Desviación estándar poblacional alrededor de la SMA (`iStdDev` con MODE_SMA)."""
    x = np.asarray(x, np.float64)
    out: np.ndarray = _desv(x, sma(x, periodo), periodo, periodo - 1)
    return out


def bollinger(x: np.ndarray, periodo: int, k: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Superior, media e inferior. `BB.mq5` calcula la desviación desde el índice
    `periodo` (no `periodo-1`), así que el primer valor de las bandas también."""
    x = np.asarray(x, np.float64)
    media = sma(x, periodo)
    d = _desv(x, media, periodo, periodo)
    return media + k * d, media, media - k * d
