"""Medias móviles con las fórmulas de MetaTrader 5 (`Include/MovingAverages.mqh`).

Convención de Forja: los valores sin calcular (calentamiento) son NaN, no 0 como en MT5.
- SMA, SMMA y LWMA: primer valor en `periodo-1`, con la media simple o ponderada.
- EMA: MT5 arranca con el primer precio (`buffer[0] = price[0]`). Forja calcula igual y
  marca NaN hasta `periodo-1`, donde MT5 empieza a dibujarla.
- DEMA y TEMA: EMA de EMA con los arranques de `DEMA.mq5` y `TEMA.mq5`.
"""

import numpy as np
from numba import njit


def _nan(n: int) -> np.ndarray:
    return np.full(n, np.nan)


@njit(cache=True)
def _ema_desde(x: np.ndarray, periodo: int, inicio: int) -> np.ndarray:
    """EMA de MT5 empezando en `inicio` con x[inicio] (antes, NaN)."""
    n = x.shape[0]
    out = np.full(n, np.nan)
    if inicio >= n:
        return out
    k = 2.0 / (1.0 + periodo)
    out[inicio] = x[inicio]
    for i in range(inicio + 1, n):
        out[i] = x[i] * k + out[i - 1] * (1.0 - k)
    return out


@njit(cache=True)
def _smma(x: np.ndarray, periodo: int) -> np.ndarray:
    n = x.shape[0]
    out = np.full(n, np.nan)
    if periodo > n:
        return out
    s = 0.0
    for i in range(periodo):
        s += x[i]
    out[periodo - 1] = s / periodo
    for i in range(periodo, n):
        out[i] = (out[i - 1] * (periodo - 1) + x[i]) / periodo
    return out


@njit(cache=True)
def _lwma(x: np.ndarray, periodo: int) -> np.ndarray:
    n = x.shape[0]
    out = np.full(n, np.nan)
    peso = periodo * (periodo + 1) / 2.0
    for i in range(periodo - 1, n):
        s = 0.0
        for j in range(periodo):
            s += (periodo - j) * x[i - j]
        out[i] = s / peso
    return out


def sma(x: np.ndarray, periodo: int) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    out = _nan(len(x))
    if periodo <= len(x):
        c = np.cumsum(np.r_[0.0, x])
        out[periodo - 1 :] = (c[periodo:] - c[:-periodo]) / periodo
    return out


def ema(x: np.ndarray, periodo: int) -> np.ndarray:
    out: np.ndarray = _ema_desde(np.asarray(x, dtype=np.float64), periodo, 0)
    out[: periodo - 1] = np.nan
    return out


def smma(x: np.ndarray, periodo: int) -> np.ndarray:
    out: np.ndarray = _smma(np.asarray(x, dtype=np.float64), periodo)
    return out


def lwma(x: np.ndarray, periodo: int) -> np.ndarray:
    out: np.ndarray = _lwma(np.asarray(x, dtype=np.float64), periodo)
    return out


def dema(x: np.ndarray, periodo: int) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    e1 = _ema_desde(x, periodo, 0)
    e2 = _ema_desde(e1, periodo, periodo - 1)
    out: np.ndarray = 2.0 * e1 - e2
    out[: 2 * periodo - 2] = np.nan
    return out


def tema(x: np.ndarray, periodo: int) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    e1 = _ema_desde(x, periodo, 0)
    e2 = _ema_desde(e1, periodo, periodo - 1)
    e3 = _ema_desde(e2, periodo, 2 * periodo - 2)
    out: np.ndarray = 3.0 * e1 - 3.0 * e2 + e3
    out[: 3 * periodo - 3] = np.nan
    return out
