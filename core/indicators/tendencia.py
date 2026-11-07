"""ADX (`iADX`) y Parabolic SAR con las fórmulas de `MQL5/Indicators/Examples`, y el
Supertrend de Forja (ADR-0038), que MT5 no trae.

El ADX de MT5 (`ADX.mq5`) suaviza +DM, −DM y DX con una EMA (k = 2/(n+1)) que arranca
en 0 en la primera barra, no con el suavizado de Wilder (`iADXWilder` es otro indicador).
"""

import numpy as np
from numba import njit

from core.indicators import volatilidad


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
    """SAR que reproduce el `iSAR` nativo de MT5 en el Strategy Tester, barra a barra (golden de
    la fase 3; ADR-0029). De una sola pasada, MT5 da algo distinto tras algunos giros.

    Difiere del ejemplo `ParabolicSAR.mq5` en tres cosas:
    - arranca en largo, con SAR[1] = mín(L0, L1) y EP = H1;
    - en un giro, el SAR pasa al EP de la tendencia anterior (EP de i-1);
    - procesa también la última barra, para que el valor en t sea el definitivo con datos
      hasta t (MT5 deja la última sin revisar su giro).
    """
    n = h.shape[0]
    vis = np.full(n, np.nan)
    if n < 3:
        return vis
    af = np.zeros(n)
    ep = np.zeros(n)
    af[0] = paso
    af[1] = paso
    ultimo = 0
    largo = True
    vis[1] = min(lo[0], lo[1])
    ep[0] = h[1]
    ep[1] = h[1]
    for i in range(1, n):
        if largo and vis[i] > lo[i]:
            largo = False
            vis[i] = ep[i - 1]
            ep[i] = lo[i]
            ultimo = i
            af[i] = paso
        elif not largo and vis[i] < h[i]:
            largo = True
            vis[i] = ep[i - 1]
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
            else:
                vis[i + 1] = max(siguiente, h[i], h[i - 1])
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


# --- Supertrend (ADR-0038) ---------------------------------------------------------------


def ventana_supertrend(periodo: int) -> int:
    """Barras con que arranca la recursión en cada barra (ADR-0038)."""
    return max(50, 10 * periodo)


@njit(cache=True)
def _supertrend(
    h: np.ndarray, lo: np.ndarray, c: np.ndarray, a: np.ndarray, mult: float, ventana: int
) -> tuple[np.ndarray, np.ndarray]:
    n = c.shape[0]
    linea = np.full(n, np.nan)
    alcista = np.zeros(n, np.bool_)
    for t in range(n):
        s = t - ventana + 1
        if s < 0 or not np.isfinite(a[s]):
            continue
        medio = (h[s] + lo[s]) / 2.0
        arriba = medio + mult * a[s]
        abajo = medio - mult * a[s]
        sube = True
        ok = True
        for i in range(s + 1, t + 1):
            if not np.isfinite(a[i]):
                ok = False
                break
            medio = (h[i] + lo[i]) / 2.0
            arriba_b = medio + mult * a[i]
            abajo_b = medio - mult * a[i]
            # Las bandas solo se estrechan, salvo que el cierre anterior las haya cruzado.
            if arriba_b < arriba or c[i - 1] > arriba:
                arriba = arriba_b
            if abajo_b > abajo or c[i - 1] < abajo:
                abajo = abajo_b
            # Gira cuando el cierre atraviesa la banda contraria.
            sube = (not c[i] < abajo) if sube else (c[i] > arriba)
        if ok:
            alcista[t] = sube
            linea[t] = abajo if sube else arriba
    return linea, alcista


def supertrend(
    h: np.ndarray, lo: np.ndarray, c: np.ndarray, periodo: int, mult: float
) -> tuple[np.ndarray, np.ndarray]:
    """Línea y tendencia (alcista o no) del Supertrend de Forja (ADR-0038).

    - Bandas en el precio mediano ± `mult` × ATR de MT5 (media simple del rango verdadero, el
      de `iATR`), sobre las barras de la estrategia.
    - La recursión de siempre: cada banda solo se estrecha hasta que el cierre la cruza, y la
      tendencia gira cuando el cierre atraviesa la banda contraria. Arranca alcista.
    - **Con memoria finita:** el valor de la barra t sale de recorrer las últimas
      `ventana_supertrend(periodo)` barras hasta t. Así el EA lo calcula igual con las barras
      que tiene, y el valor no depende de dónde empiece el histórico.
    - Sin barras o ATR suficientes, línea NaN y tendencia no alcista.
    """
    h, lo, c = (np.asarray(v, np.float64) for v in (h, lo, c))
    a = volatilidad.atr(h, lo, c, periodo)
    linea, alcista = _supertrend(h, lo, c, a, float(mult), ventana_supertrend(periodo))
    return linea, alcista
