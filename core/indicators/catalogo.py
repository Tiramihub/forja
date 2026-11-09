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


EMPATE = 1e-9  # diferencia relativa por debajo de la cual dos valores son iguales
HA_MEMORIA = 64  # barras con que arranca la apertura de Heikin Ashi (memoria finita, ADR-0038)


@njit(cache=True)
def heikin_ashi(
    o: np.ndarray, h: np.ndarray, lo: np.ndarray, c: np.ndarray, memoria: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Heikin Ashi con memoria finita: la apertura de t arranca en t - memoria con (o + c) / 2 y
    sigue la recursión de siempre, (apertura + cierre HA anteriores) / 2. Cada paso divide por 2
    lo que viene de antes: con 64 barras, lo olvidado no llega a 1e-19 del precio, y el EA la
    calcula igual con las barras que tiene."""
    n = c.shape[0]
    ha_o = np.full(n, np.nan)
    ha_c = (o + h + lo + c) / 4.0
    ha_h = np.full(n, np.nan)
    ha_l = np.full(n, np.nan)
    for t in range(n):
        s = max(0, t - memoria)
        ap = (o[s] + c[s]) / 2.0
        for j in range(s + 1, t + 1):
            ap = (ap + ha_c[j - 1]) / 2.0
        ha_o[t] = ap
        ha_h[t] = max(h[t], max(ap, ha_c[t]))
        ha_l[t] = min(lo[t], min(ap, ha_c[t]))
    return ha_o, ha_h, ha_l, ha_c


@njit(cache=True)
def donchian(h: np.ndarray, lo: np.ndarray, periodo: int) -> tuple[np.ndarray, np.ndarray]:
    """Máximo y mínimo de las últimas N barras, esta incluida."""
    n = h.shape[0]
    alto = np.full(n, np.nan)
    bajo = np.full(n, np.nan)
    for i in range(periodo - 1, n):
        alto[i] = _maximo(h, periodo, i)
        bajo[i] = _minimo(lo, periodo, i)
    return alto, bajo


@njit(cache=True)
def percentil(x: np.ndarray, ventana: int) -> np.ndarray:
    """Percentil de x[t] entre sus últimos `ventana` valores (él incluido): el % que no pasa de
    x[t]. Sin uno de ellos, NaN."""
    n = x.shape[0]
    out = np.full(n, np.nan)
    for i in range(ventana - 1, n):
        if not np.isfinite(x[i]):
            continue
        cuenta = 0
        ok = True
        for k in range(i - ventana + 1, i + 1):
            if not np.isfinite(x[k]):
                ok = False
                break
            if x[k] - x[i] <= EMPATE * abs(x[i]):  # un empate no depende del redondeo
                cuenta += 1
        if ok:
            out[i] = 100.0 * cuenta / ventana
    return out


@njit(cache=True)
def estocastico_de(x: np.ndarray, periodo: int) -> np.ndarray:
    """(x − mínimo) / (máximo − mínimo) · 100 en las últimas N barras; plano, 50."""
    n = x.shape[0]
    out = np.full(n, np.nan)
    for i in range(periodo - 1, n):
        hi = x[i]
        lo = x[i]
        ok = np.isfinite(x[i])
        for k in range(i - periodo + 1, i):
            if not np.isfinite(x[k]):
                ok = False
                break
            hi = max(hi, x[k])
            lo = min(lo, x[k])
        if ok:
            out[i] = 50.0 if hi == lo else 100.0 * (x[i] - lo) / (hi - lo)
    return out


@njit(cache=True)
def vwap_dia(tp: np.ndarray, vol: np.ndarray, dia: np.ndarray) -> np.ndarray:
    """VWAP desde la primera barra del día del bróker hasta cada barra."""
    n = tp.shape[0]
    out = np.full(n, np.nan)
    num = 0.0
    den = 0.0
    for i in range(n):
        if i == 0 or dia[i] != dia[i - 1]:
            num = 0.0
            den = 0.0
        num += tp[i] * vol[i]
        den += vol[i]
        if den > 0.0:
            out[i] = num / den
    return out


def pivotes(
    alto: np.ndarray, bajo: np.ndarray, cierre: np.ndarray, tipo: str
) -> dict[str, np.ndarray]:
    """Pivotes del día con el máximo, el mínimo y el cierre del día anterior."""
    pp = (alto + bajo + cierre) / 3.0
    r = alto - bajo
    if tipo == "fibonacci":
        return {"pp": pp, "r1": pp + 0.382 * r, "r2": pp + 0.618 * r, "r3": pp + r,
                "s1": pp - 0.382 * r, "s2": pp - 0.618 * r, "s3": pp - r}  # fmt: skip
    if tipo == "camarilla":
        return {"pp": pp, "r1": cierre + r * 1.1 / 12, "r2": cierre + r * 1.1 / 6,
                "r3": cierre + r * 1.1 / 4, "s1": cierre - r * 1.1 / 12,
                "s2": cierre - r * 1.1 / 6, "s3": cierre - r * 1.1 / 4}  # fmt: skip
    return {"pp": pp, "r1": 2 * pp - bajo, "r2": pp + r, "r3": alto + 2 * (pp - bajo),
            "s1": 2 * pp - alto, "s2": pp - r, "s3": bajo - 2 * (alto - pp)}  # fmt: skip


@njit(cache=True)
def media_ventana(x: np.ndarray, n: int) -> np.ndarray:
    """Media simple de las últimas n barras, sumadas de la más reciente a la más antigua, como el
    EA: sin la suma acumulada, que deja restos de redondeo y cambia un empate (100 frente a 100)."""
    m = x.shape[0]
    out = np.full(m, np.nan)
    for i in range(n - 1, m):
        s = 0.0
        ok = True
        for j in range(i, i - n, -1):
            if not np.isfinite(x[j]):
                ok = False
                break
            s += x[j]
        if ok:
            out[i] = s / n
    return out
