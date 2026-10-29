"""ADX (`iADX`) y Parabolic SAR con las fórmulas de `MQL5/Indicators/Examples`.

El ADX de MT5 (`ADX.mq5`) suaviza +DM, −DM y DX con una EMA (k = 2/(n+1)) que arranca
en 0 en la primera barra, no con el suavizado de Wilder (`iADXWilder` es otro indicador).
"""

import numpy as np
from numba import njit


@njit(cache=True)
def _adx(
    h: np.ndarray, lo: np.ndarray, c: np.ndarray, periodo: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    n = c.shape[0]
    pdi = np.zeros(n)
    ndi = np.zeros(n)
    adx = np.zeros(n)
    k = 2.0 / (periodo + 1.0)
    for i in range(1, n):
        pos = h[i] - h[i - 1]
        neg = lo[i - 1] - lo[i]
        if pos < 0.0:
            pos = 0.0
        if neg < 0.0:
            neg = 0.0
        if pos > neg:
            neg = 0.0
        elif pos < neg:
            pos = 0.0
        else:
            pos = 0.0
            neg = 0.0
        tr = max(max(abs(h[i] - lo[i]), abs(h[i] - c[i - 1])), abs(lo[i] - c[i - 1]))
        pd = 100.0 * pos / tr if tr != 0.0 else 0.0
        nd = 100.0 * neg / tr if tr != 0.0 else 0.0
        pdi[i] = pd * k + pdi[i - 1] * (1.0 - k)
        ndi[i] = nd * k + ndi[i - 1] * (1.0 - k)
        s = pdi[i] + ndi[i]
        dx = 100.0 * abs((pdi[i] - ndi[i]) / s) if s != 0.0 else 0.0
        adx[i] = dx * k + adx[i - 1] * (1.0 - k)
    return pdi, ndi, adx


def adx(
    h: np.ndarray, lo: np.ndarray, c: np.ndarray, periodo: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """+DI, −DI y ADX. NaN en la primera barra."""
    f = np.float64
    pdi, ndi, a = _adx(np.asarray(h, f), np.asarray(lo, f), np.asarray(c, f), periodo)
    for v in (pdi, ndi, a):
        v[:1] = np.nan
    return pdi, ndi, a


@njit(cache=True)
def _sar(h: np.ndarray, lo: np.ndarray, paso: float, maximo: float) -> np.ndarray:
    """SAR que reproduce el `iSAR` nativo de MT5 barra a barra (comprobado con los golden).

    Difiere del ejemplo `ParabolicSAR.mq5` en cuatro cosas:
    - arranca en largo, con SAR[1] = mín(L0, L1) y EP = H1;
    - en un giro, el SAR pasa al EP de la tendencia anterior (EP de i-1);
    - tras un giro, la comprobación de giro de la barra siguiente usa un tope que solo mira
      la barra anterior al giro, mientras que el valor mostrado (y del que se calcula el
      siguiente) lleva el tope de las dos barras;
    - procesa también la última barra, para que el valor en t sea el definitivo con datos
      hasta t (MT5 deja la última sin revisar su giro).
    """
    n = h.shape[0]
    vis = np.full(n, np.nan)
    if n < 3:
        return vis
    chk = np.full(n, np.nan)
    af = np.zeros(n)
    ep = np.zeros(n)
    af[0] = paso
    af[1] = paso
    ultimo = 0
    largo = True
    vis[1] = min(lo[0], lo[1])
    chk[1] = vis[1]
    ep[0] = h[1]
    ep[1] = h[1]
    for i in range(1, n):
        x = chk[i] if ultimo == i - 1 else vis[i]
        if largo and x > lo[i]:
            largo = False
            vis[i] = ep[i - 1]
            chk[i] = vis[i]
            ep[i] = lo[i]
            ultimo = i
            af[i] = paso
        elif not largo and x < h[i]:
            largo = True
            vis[i] = ep[i - 1]
            chk[i] = vis[i]
            ep[i] = h[i]
            ultimo = i
            af[i] = paso
        if i != ultimo:
            if largo and h[i] > ep[i - 1]:
                ep[i] = h[i]
                af[i] = min(af[i - 1] + paso, maximo)
            elif not largo and lo[i] < ep[i - 1]:
                ep[i] = lo[i]
                af[i] = min(af[i - 1] + paso, maximo)
            else:
                af[i] = af[i - 1]
                ep[i] = ep[i - 1]
        if i + 1 < n:
            siguiente = vis[i] + af[i] * (ep[i] - vis[i])
            if largo:
                vis[i + 1] = min(siguiente, lo[i], lo[i - 1])
                chk[i + 1] = min(siguiente, lo[i - 1]) if i == ultimo else vis[i + 1]
            else:
                vis[i + 1] = max(siguiente, h[i], h[i - 1])
                chk[i + 1] = max(siguiente, h[i - 1]) if i == ultimo else vis[i + 1]
    return vis


def sar(h: np.ndarray, lo: np.ndarray, paso: float, maximo: float) -> np.ndarray:
    """Parabolic SAR del `iSAR` nativo de MT5 (algoritmo de `ParabolicSAR.mq5`, arranque en
    largo).

    Ojo con el lookahead: MT5 escribe en la barra i+1 el SAR calculado con datos hasta i, y
    luego, si la barra i+1 lo cruza, lo reescribe con datos de i+1. Aquí el valor de la
    barra t es siempre el definitivo con datos hasta t.
    """
    out: np.ndarray = _sar(np.asarray(h, np.float64), np.asarray(lo, np.float64), paso, maximo)
    return out
