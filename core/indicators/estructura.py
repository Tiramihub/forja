"""Nodos de estructura del catálogo de la fase 5 (§5: «documentan su definición exacta»).

No hay un estándar único: estas son las definiciones de Forja, las mismas en el motor y en el EA.
Todo es confirmado, sin repintar, y cada valor en t depende solo de una ventana fija de barras
hasta t: el EA lo calcula igual con las barras que tiene (memoria finita, como el ADR-0038).

- **Swing alto** en la barra c: su máximo supera los de las `izq` barras anteriores (estricto) y no
  lo superan las `der` siguientes. Se sabe al cierre de c + der, y el evento va ahí. El swing bajo,
  al revés con los mínimos.
- **Nivel del swing:** el del último confirmado en las últimas `ventana` barras; si no hay, NaN.
- **Tendencia de los swings:** +1 si los dos últimos swings altos y los dos últimos bajos suben, −1
  si bajan los cuatro, 0 en otro caso (o si faltan).
- **Ruptura:** el cierre pasa por encima del nivel del último swing alto (y el anterior no lo
  estaba), o por debajo del último bajo. Es un **CHoCH** si la ruptura anterior, en las últimas
  `ventana` barras, fue en sentido contrario; si no, un **BOS**.
- **FVG alcista** en t: el mínimo de t supera el máximo de t − 2; la zona va de ese máximo a ese
  mínimo. Se rellena cuando un mínimo posterior llega a su borde inferior. La salida es la del FVG
  sin rellenar más reciente de las últimas `ventana` barras. El bajista, al revés.
- **Order block alcista:** la última vela bajista (cierre < apertura) de las `ventana` barras
  anteriores a una ruptura alcista; la zona es su rango. Tres estados: **activo** (1) sin tocar,
  **mitigado** (2) si un mínimo posterior entra en la zona, e **invalidado** si un cierre posterior
  pasa por debajo de ella, y entonces deja de salir. La salida es la del más reciente válido de las
  últimas `ventana` barras; 0 si no hay. El bajista, al revés.
- **Liquidez:** dos swings altos de las últimas `ventana` barras a menos de `tolerancia_pct` uno de
  otro («máximos iguales»); el nivel es el mayor de los dos, del par más reciente. **Barrida:** el
  máximo de la barra pasa ese nivel (el de la barra anterior) y el cierre queda por debajo. Con los
  mínimos, al revés.
"""

import numpy as np
from numba import njit


@njit(cache=True)
def _confirmados(
    h: np.ndarray, lo: np.ndarray, izq: int, der: int
) -> tuple[np.ndarray, np.ndarray]:
    n = h.shape[0]
    alto = np.zeros(n, np.bool_)
    bajo = np.zeros(n, np.bool_)
    for t in range(izq + der, n):
        c = t - der
        ok_a = True
        ok_b = True
        for k in range(1, izq + 1):
            if not h[c] > h[c - k]:
                ok_a = False
            if not lo[c] < lo[c - k]:
                ok_b = False
        for k in range(1, der + 1):
            if h[c + k] > h[c]:
                ok_a = False
            if lo[c + k] < lo[c]:
                ok_b = False
        alto[t] = ok_a
        bajo[t] = ok_b
    return alto, bajo


@njit(cache=True)
def swings(
    h: np.ndarray, lo: np.ndarray, izq: int, der: int, ventana: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(evento alto, evento bajo, nivel alto, nivel bajo, tendencia)."""
    n = h.shape[0]
    ev_a, ev_b = _confirmados(h, lo, izq, der)
    nv_a = np.full(n, np.nan)
    nv_b = np.full(n, np.nan)
    tend = np.zeros(n)
    for t in range(n):
        a1 = np.nan
        a2 = np.nan
        b1 = np.nan
        b2 = np.nan
        na = 0
        nb = 0
        for k in range(ventana):
            j = t - k
            if j < 0:
                break
            if ev_a[j]:
                if na == 0:
                    a1 = h[j - der]
                elif na == 1:
                    a2 = h[j - der]
                na += 1
            if ev_b[j]:
                if nb == 0:
                    b1 = lo[j - der]
                elif nb == 1:
                    b2 = lo[j - der]
                nb += 1
        nv_a[t] = a1
        nv_b[t] = b1
        if na >= 2 and nb >= 2:
            if a1 > a2 and b1 > b2:
                tend[t] = 1.0
            elif a1 < a2 and b1 < b2:
                tend[t] = -1.0
    return ev_a, ev_b, nv_a, nv_b, tend


@njit(cache=True)
def _cruces(c: np.ndarray, nv_a: np.ndarray, nv_b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    n = c.shape[0]
    arriba = np.zeros(n, np.bool_)
    abajo = np.zeros(n, np.bool_)
    for t in range(1, n):
        if np.isfinite(nv_a[t]) and c[t] > nv_a[t] and c[t - 1] <= nv_a[t]:
            arriba[t] = True
        if np.isfinite(nv_b[t]) and c[t] < nv_b[t] and c[t - 1] >= nv_b[t]:
            abajo[t] = True
    return arriba, abajo


@njit(cache=True)
def rupturas(
    h: np.ndarray, lo: np.ndarray, c: np.ndarray, izq: int, der: int, ventana: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(BOS alcista, BOS bajista, CHoCH alcista, CHoCH bajista), como eventos."""
    n = c.shape[0]
    _ea, _eb, nv_a, nv_b, _t = swings(h, lo, izq, der, ventana)
    arriba, abajo = _cruces(c, nv_a, nv_b)
    bos_a = np.zeros(n, np.bool_)
    bos_b = np.zeros(n, np.bool_)
    ch_a = np.zeros(n, np.bool_)
    ch_b = np.zeros(n, np.bool_)
    for t in range(n):
        if not (arriba[t] or abajo[t]):
            continue
        previa = 0  # 1 alcista, -1 bajista, 0 ninguna
        for k in range(1, ventana):
            j = t - k
            if j < 0:
                break
            if arriba[j]:
                previa = 1
                break
            if abajo[j]:
                previa = -1
                break
        if arriba[t]:
            if previa == -1:
                ch_a[t] = True
            else:
                bos_a[t] = True
        if abajo[t]:
            if previa == 1:
                ch_b[t] = True
            else:
                bos_b[t] = True
    return bos_a, bos_b, ch_a, ch_b


@njit(cache=True)
def fvg(
    h: np.ndarray, lo: np.ndarray, ventana: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(evento alcista, evento bajista, alcista superior, alcista inferior, bajista superior,
    bajista inferior)."""
    n = h.shape[0]
    ev_a = np.zeros(n, np.bool_)
    ev_b = np.zeros(n, np.bool_)
    for t in range(2, n):
        ev_a[t] = lo[t] > h[t - 2]
        ev_b[t] = h[t] < lo[t - 2]
    a_sup = np.full(n, np.nan)
    a_inf = np.full(n, np.nan)
    b_sup = np.full(n, np.nan)
    b_inf = np.full(n, np.nan)
    for t in range(n):
        min_lo = np.inf  # de las barras posteriores a la candidata, hasta t
        max_h = -np.inf
        hecho_a = False
        hecho_b = False
        for k in range(ventana):
            j = t - k
            if j < 2:
                break
            if k > 0:
                min_lo = min(min_lo, lo[j + 1])
                max_h = max(max_h, h[j + 1])
            if not hecho_a and ev_a[j] and min_lo > h[j - 2]:
                a_sup[t] = lo[j]
                a_inf[t] = h[j - 2]
                hecho_a = True
            if not hecho_b and ev_b[j] and max_h < lo[j - 2]:
                b_sup[t] = lo[j - 2]
                b_inf[t] = h[j]
                hecho_b = True
            if hecho_a and hecho_b:
                break
    return ev_a, ev_b, a_sup, a_inf, b_sup, b_inf


@njit(cache=True)
def order_blocks(
    o: np.ndarray,
    h: np.ndarray,
    lo: np.ndarray,
    c: np.ndarray,
    izq: int,
    der: int,
    ventana: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(alcista superior, inferior y estado, bajista superior, inferior y estado). Estado: 0 sin
    order block, 1 activo, 2 mitigado; los invalidados no salen."""
    n = c.shape[0]
    _ea, _eb, nv_a, nv_b, _t = swings(h, lo, izq, der, ventana)
    arriba, abajo = _cruces(c, nv_a, nv_b)
    a_sup = np.full(n, np.nan)
    a_inf = np.full(n, np.nan)
    a_est = np.zeros(n)
    b_sup = np.full(n, np.nan)
    b_inf = np.full(n, np.nan)
    b_est = np.zeros(n)
    for t in range(n):
        min_lo = np.inf
        max_h = -np.inf
        min_c = np.inf
        max_c = -np.inf
        hecho_a = False
        hecho_b = False
        for k in range(ventana):
            j = t - k
            if j < 1:
                break
            if k > 0:
                min_lo = min(min_lo, lo[j + 1])
                max_h = max(max_h, h[j + 1])
                min_c = min(min_c, c[j + 1])
                max_c = max(max_c, c[j + 1])
            if not hecho_a and arriba[j]:
                for m in range(j - 1, max(j - 1 - ventana, -1), -1):
                    if c[m] < o[m]:
                        if min_c >= lo[m]:  # no invalidado
                            a_sup[t] = h[m]
                            a_inf[t] = lo[m]
                            a_est[t] = 2.0 if min_lo <= h[m] else 1.0
                            hecho_a = True
                        break
            if not hecho_b and abajo[j]:
                for m in range(j - 1, max(j - 1 - ventana, -1), -1):
                    if c[m] > o[m]:
                        if max_c <= h[m]:
                            b_sup[t] = h[m]
                            b_inf[t] = lo[m]
                            b_est[t] = 2.0 if max_h >= lo[m] else 1.0
                            hecho_b = True
                        break
            if hecho_a and hecho_b:
                break
    return a_sup, a_inf, a_est, b_sup, b_inf, b_est


@njit(cache=True)
def liquidez(
    h: np.ndarray,
    lo: np.ndarray,
    c: np.ndarray,
    izq: int,
    der: int,
    ventana: int,
    tolerancia_pct: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(nivel alto, nivel bajo, barrida alta, barrida baja)."""
    n = h.shape[0]
    ev_a, ev_b = _confirmados(h, lo, izq, der)
    zona_a = np.full(n, np.nan)
    zona_b = np.full(n, np.nan)
    pa = np.empty(ventana)
    pb = np.empty(ventana)
    tol = tolerancia_pct / 100.0
    for t in range(n):
        ma = 0
        mb = 0
        for k in range(ventana):
            j = t - k
            if j < 0:
                break
            if ev_a[j]:
                pa[ma] = h[j - der]
                ma += 1
            if ev_b[j]:
                pb[mb] = lo[j - der]
                mb += 1
        hecho = False
        for x in range(ma):
            for y in range(x + 1, ma):
                if abs(pa[x] - pa[y]) <= tol * pa[x]:
                    zona_a[t] = max(pa[x], pa[y])
                    hecho = True
                    break
            if hecho:
                break
        hecho = False
        for x in range(mb):
            for y in range(x + 1, mb):
                if abs(pb[x] - pb[y]) <= tol * pb[x]:
                    zona_b[t] = min(pb[x], pb[y])
                    hecho = True
                    break
            if hecho:
                break
    barr_a = np.zeros(n, np.bool_)
    barr_b = np.zeros(n, np.bool_)
    for t in range(1, n):
        z = zona_a[t - 1]
        if np.isfinite(z) and h[t] > z and c[t] < z:
            barr_a[t] = True
        z = zona_b[t - 1]
        if np.isfinite(z) and lo[t] < z and c[t] > z:
            barr_b[t] = True
    return zona_a, zona_b, barr_a, barr_b
