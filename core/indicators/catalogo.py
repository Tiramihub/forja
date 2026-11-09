"""Indicadores del catálogo de la fase 5 (plan de la fase 5, §3).

Los nativos siguen el código de `MQL5/Indicators/Examples` del terminal (AMA, WPR, MFI,
Momentum, Ichimoku, Fractals). Convención de Forja: lo que aún no se puede calcular es NaN.
Los calculados (ROC, Aroon, OBV de N barras, fractales confirmados) tienen su definición aquí y
el EA hace las mismas cuentas.
"""

import numpy as np
from numba import njit


@njit(cache=True)
def kama(x: np.ndarray, periodo: int, rapida: int, lenta: int) -> np.ndarray:
    """AMA de MT5 (`AMA.mq5`): empieza con el precio en `periodo-1` y se dibuja desde `periodo`.
    ER = |x[i] - x[i-periodo]| / Σ|Δx|; SC = (ER·(rápida - lenta) + lenta)²."""
    n = x.shape[0]
    out = np.full(n, np.nan)
    if n <= periodo:
        return out
    sc_r = 2.0 / (rapida + 1.0)
    sc_l = 2.0 / (lenta + 1.0)
    prev = x[periodo - 1]
    for i in range(periodo, n):
        senal = abs(x[i] - x[i - periodo])
        ruido = 0.0
        for d in range(periodo):
            ruido += abs(x[i - d] - x[i - d - 1])
        er = senal / ruido if ruido != 0.0 else 0.0
        ssc = er * (sc_r - sc_l) + sc_l
        prev = ssc * ssc * (x[i] - prev) + prev
        out[i] = prev
    return out


@njit(cache=True)
def _maximo(x: np.ndarray, n: int, i: int) -> float:
    r = x[i]
    for k in range(i - n + 1, i):
        if x[k] > r:
            r = x[k]
    return float(r)


@njit(cache=True)
def _minimo(x: np.ndarray, n: int, i: int) -> float:
    r = x[i]
    for k in range(i - n + 1, i):
        if x[k] < r:
            r = x[k]
    return float(r)


@njit(cache=True)
def williams_r(h: np.ndarray, lo: np.ndarray, c: np.ndarray, periodo: int) -> np.ndarray:
    """%R de MT5 (`WPR.mq5`). Con el máximo igual al mínimo repite el valor anterior."""
    n = c.shape[0]
    out = np.full(n, np.nan)
    prev = np.nan
    for i in range(periodo - 1, n):
        hh = _maximo(h, periodo, i)
        ll = _minimo(lo, periodo, i)
        if hh != ll:
            prev = -(hh - c[i]) * 100.0 / (hh - ll)
        out[i] = prev
    return out


@njit(cache=True)
def mfi(h: np.ndarray, lo: np.ndarray, c: np.ndarray, vol: np.ndarray, periodo: int) -> np.ndarray:
    """MFI de MT5 (`MFI.mq5`) con el volumen de ticks."""
    n = c.shape[0]
    out = np.full(n, np.nan)
    for i in range(periodo, n):
        pos = 0.0
        neg = 0.0
        tp = (h[i] + lo[i] + c[i]) / 3.0
        for j in range(1, periodo + 1):
            k = i - j
            tp_prev = (h[k] + lo[k] + c[k]) / 3.0
            if tp > tp_prev:
                pos += vol[k + 1] * tp
            if tp < tp_prev:
                neg += vol[k + 1] * tp
            tp = tp_prev
        out[i] = 100.0 - 100.0 / (1.0 + pos / neg) if neg != 0.0 else 100.0
    return out


def momentum(x: np.ndarray, periodo: int) -> np.ndarray:
    """Momentum de MT5 (`Momentum.mq5`): x[i] · 100 / x[i - periodo]."""
    x = np.asarray(x, np.float64)
    out = np.full(len(x), np.nan)
    if periodo < len(x):
        with np.errstate(divide="ignore", invalid="ignore"):
            out[periodo:] = x[periodo:] * 100.0 / x[:-periodo]
    out[~np.isfinite(out)] = np.nan
    return out


def roc(x: np.ndarray, periodo: int) -> np.ndarray:
    """Tasa de cambio, en %: (x[i] - x[i - periodo]) / x[i - periodo] · 100."""
    x = np.asarray(x, np.float64)
    out = np.full(len(x), np.nan)
    if periodo < len(x):
        with np.errstate(divide="ignore", invalid="ignore"):
            out[periodo:] = (x[periodo:] - x[:-periodo]) * 100.0 / x[:-periodo]
    out[~np.isfinite(out)] = np.nan
    return out


@njit(cache=True)
def ichimoku(
    h: np.ndarray, lo: np.ndarray, tenkan: int, kijun: int, senkou: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Ichimoku de MT5 (`Ichimoku.mq5`). Las nubes salen como se ven sobre la barra: las del
    cálculo de hace `kijun` barras (MT5 las dibuja desplazadas). Sin la Chikou: mira el futuro."""
    n = h.shape[0]
    t = np.full(n, np.nan)
    k = np.full(n, np.nan)
    a = np.full(n, np.nan)
    b = np.full(n, np.nan)
    sa = np.full(n, np.nan)
    sb = np.full(n, np.nan)
    for i in range(n):
        if i >= tenkan - 1:
            t[i] = (_maximo(h, tenkan, i) + _minimo(lo, tenkan, i)) / 2.0
        if i >= kijun - 1:
            k[i] = (_maximo(h, kijun, i) + _minimo(lo, kijun, i)) / 2.0
        sa[i] = (t[i] + k[i]) / 2.0
        if i >= senkou - 1:
            sb[i] = (_maximo(h, senkou, i) + _minimo(lo, senkou, i)) / 2.0
    for i in range(kijun, n):
        a[i] = sa[i - kijun]
        b[i] = sb[i - kijun]
    return t, k, a, b


@njit(cache=True)
def aroon(h: np.ndarray, lo: np.ndarray, periodo: int) -> tuple[np.ndarray, np.ndarray]:
    """Aroon: 100 · (periodo - barras desde el máximo, o el mínimo, de las últimas periodo + 1
    barras) / periodo. Con empate, el más reciente."""
    n = h.shape[0]
    arriba = np.full(n, np.nan)
    abajo = np.full(n, np.nan)
    for i in range(periodo, n):
        im = i
        il = i
        for k in range(i - 1, i - periodo - 1, -1):
            if h[k] > h[im]:
                im = k
            if lo[k] < lo[il]:
                il = k
        arriba[i] = 100.0 * (periodo - (i - im)) / periodo
        abajo[i] = 100.0 * (periodo - (i - il)) / periodo
    return arriba, abajo


def obv_n(c: np.ndarray, vol: np.ndarray, barras: int) -> np.ndarray:
    """OBV de las últimas N barras: Σ signo(c[i] - c[i-1]) · volumen. El OBV acumulado de MT5
    depende de dónde empieza el histórico; este no."""
    c = np.asarray(c, np.float64)
    paso = np.zeros(len(c))
    paso[1:] = np.sign(c[1:] - c[:-1]) * np.asarray(vol, np.float64)[1:]
    out = np.full(len(c), np.nan)
    if barras < len(c):
        acum = np.concatenate([[0.0], np.cumsum(paso)])
        out[barras:] = acum[barras + 1 :] - acum[1 : len(c) - barras + 1]
    return out


@njit(cache=True)
def fractales(
    h: np.ndarray, lo: np.ndarray, ventana: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Fractales de MT5 (`Fractals.mq5`), confirmados: el de la barra c se sabe al cierre de c+2,
    y el evento va ahí. El nivel es el del último confirmado en las últimas `ventana` barras."""
    n = h.shape[0]
    ev_a = np.zeros(n, np.bool_)
    ev_b = np.zeros(n, np.bool_)
    nv_a = np.full(n, np.nan)
    nv_b = np.full(n, np.nan)
    ult_a = -1
    ult_b = -1
    val_a = np.nan
    val_b = np.nan
    for t in range(4, n):
        c = t - 2
        if h[c] > h[c + 1] and h[c] > h[c + 2] and h[c] >= h[c - 1] and h[c] >= h[c - 2]:
            ev_a[t] = True
            ult_a = t
            val_a = h[c]
        if lo[c] < lo[c + 1] and lo[c] < lo[c + 2] and lo[c] <= lo[c - 1] and lo[c] <= lo[c - 2]:
            ev_b[t] = True
            ult_b = t
            val_b = lo[c]
        if ult_a >= 0 and t - ult_a < ventana:
            nv_a[t] = val_a
        if ult_b >= 0 and t - ult_b < ventana:
            nv_b[t] = val_b
    return ev_a, ev_b, nv_a, nv_b
