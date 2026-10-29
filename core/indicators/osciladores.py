"""RSI, MACD, Estocástico y CCI con las fórmulas de `MQL5/Indicators/Examples`.

Los valores sin calcular son NaN.
"""

import numpy as np
from numba import njit

from core.indicators.medias import ema, sma


@njit(cache=True)
def _rsi(x: np.ndarray, periodo: int) -> np.ndarray:
    n = x.shape[0]
    out = np.full(n, np.nan)
    if n <= periodo:
        return out
    pos = 0.0
    neg = 0.0
    for i in range(1, periodo + 1):
        d = x[i] - x[i - 1]
        if d > 0:
            pos += d
        else:
            neg -= d
    pos /= periodo
    neg /= periodo
    for i in range(periodo, n):
        if i > periodo:
            d = x[i] - x[i - 1]
            pos = (pos * (periodo - 1) + (d if d > 0.0 else 0.0)) / periodo
            neg = (neg * (periodo - 1) + (-d if d < 0.0 else 0.0)) / periodo
        if neg != 0.0:
            out[i] = 100.0 - 100.0 / (1.0 + pos / neg)
        elif pos != 0.0:
            out[i] = 100.0
        else:
            out[i] = 50.0
    return out


def rsi(x: np.ndarray, periodo: int) -> np.ndarray:
    out: np.ndarray = _rsi(np.asarray(x, dtype=np.float64), periodo)
    return out


def macd(x: np.ndarray, rapida: int, lenta: int, senal: int) -> tuple[np.ndarray, ...]:
    """Línea (EMA rápida − EMA lenta), señal (SMA de la línea, como MT5) e histograma."""
    linea = ema(x, rapida) - ema(x, lenta)
    s = np.full(len(linea), np.nan)
    validos = np.flatnonzero(np.isfinite(linea))
    if len(validos):
        s[validos[0] :] = sma(linea[validos[0] :], senal)
    return linea, s, linea - s


@njit(cache=True)
def _estocastico(h: np.ndarray, lo: np.ndarray, c: np.ndarray, k: int, lento: int) -> np.ndarray:
    n = c.shape[0]
    minimo = np.full(n, np.nan)
    maximo = np.full(n, np.nan)
    for i in range(k - 1, n):
        mn = lo[i]
        mx = h[i]
        for j in range(i - k + 1, i + 1):
            if lo[j] < mn:
                mn = lo[j]
            if h[j] > mx:
                mx = h[j]
        minimo[i] = mn
        maximo[i] = mx
    main = np.full(n, np.nan)
    for i in range(k - 1 + lento - 1, n):
        sl = 0.0
        sh = 0.0
        for j in range(i - lento + 1, i + 1):
            sl += c[j] - minimo[j]
            sh += maximo[j] - minimo[j]
        main[i] = 100.0 if sh == 0.0 else sl / sh * 100.0
    return main


def estocastico(
    h: np.ndarray, lo: np.ndarray, c: np.ndarray, k: int, d: int, lento: int
) -> tuple[np.ndarray, np.ndarray]:
    """%K con ralentización (cociente de sumas, como MT5) y %D = SMA de %K."""
    f = np.float64
    main = _estocastico(np.asarray(h, f), np.asarray(lo, f), np.asarray(c, f), k, lento)
    senal = np.full(len(main), np.nan)
    inicio = k - 1 + lento - 1
    if inicio < len(main):
        senal[inicio:] = sma(main[inicio:], d)
    return main, senal


@njit(cache=True)
def _cci(tp: np.ndarray, periodo: int) -> np.ndarray:
    n = tp.shape[0]
    out = np.full(n, np.nan)
    mult = 0.015 / periodo
    for i in range(periodo - 1, n):
        m = 0.0
        for j in range(periodo):
            m += tp[i - j]
        m /= periodo
        dev = 0.0
        for j in range(periodo):
            dev += abs(tp[i - j] - m)
        dev *= mult
        out[i] = (tp[i] - m) / dev if dev != 0.0 else 0.0
    return out


def cci(h: np.ndarray, lo: np.ndarray, c: np.ndarray, periodo: int) -> np.ndarray:
    """CCI sobre el precio típico (H+L+C)/3, el que usa `iCCI` con PRICE_TYPICAL."""
    tp = (np.asarray(h, np.float64) + np.asarray(lo, np.float64) + np.asarray(c, np.float64)) / 3
    out: np.ndarray = _cci(tp, periodo)
    return out
