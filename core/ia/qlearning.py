"""Agente de Q-learning tabular con memoria finita (ADR-0017, ADR-0046).

Estado: cada rasgo en «tramos» tramos (los cuantiles del entrenamiento) y la posición del agente
(plano, largo o corto). Acciones: esperar, comprar, vender y cerrar. Recompensa de un paso: la
posición por el retorno logarítmico del cierre (en %), menos «coste_pct» por cada cambio.

En cada barra, el agente congelado arranca plano «memoria» barras antes y decide con su política
(la acción de mayor Q; en empate, la primera): el motor y el EA llegan a la misma posición con las
mismas barras. Un rasgo sin valor deja al agente como estaba.
"""

from typing import Any

import numpy as np
from numba import njit

ESPERAR, COMPRAR, VENDER, CERRAR = 0, 1, 2, 3
N_ACCIONES = 4


@njit(cache=True)
def _indice_posicion(pos: int) -> int:
    return 0 if pos == 0 else (1 if pos > 0 else 2)


@njit(cache=True)
def _transicion(pos: int, a: int) -> int:
    if a == COMPRAR:
        return 1
    if a == VENDER:
        return -1
    if a == CERRAR:
        return 0
    return pos


@njit(cache=True)
def _mejor(q: np.ndarray, s: int) -> int:
    mejor = 0
    for a in range(1, N_ACCIONES):
        if q[s, a] > q[s, mejor]:
            mejor = a
    return mejor


def cortes(x: np.ndarray, tramos: int) -> list[list[float]]:
    """Los cortes de cada rasgo: sus cuantiles k / tramos, con los valores válidos."""
    out = []
    for f in range(x.shape[1]):
        v = x[:, f][np.isfinite(x[:, f])]
        qs = np.linspace(0.0, 1.0, tramos + 1)[1:-1]
        out.append([float(q) for q in np.quantile(v, qs)] if len(v) else [0.0] * (tramos - 1))
    return out


def estados(x: np.ndarray, cortes_: list[list[float]], tramos: int) -> np.ndarray:
    """El estado de los rasgos de cada barra (−1 si falta alguno): Σ tramo_f · tramos^f, con el
    tramo de un rasgo igual al número de cortes que supera."""
    s = np.zeros(len(x), np.int64)
    malo = np.zeros(len(x), bool)
    base = 1
    for f, cs in enumerate(cortes_):
        v = x[:, f]
        malo |= ~np.isfinite(v)
        tramo = np.zeros(len(x), np.int64)
        for e in cs:
            tramo += np.nan_to_num(v, nan=-np.inf) > e
        s += tramo * base
        base *= tramos
    s[malo] = -1
    return s


@njit(cache=True)
def _entrenar(
    sr: np.ndarray,
    c: np.ndarray,
    n_rasgos: int,
    episodios: int,
    alpha: float,
    gamma: float,
    coste: float,
    explora: np.ndarray,
    azar: np.ndarray,
) -> np.ndarray:
    q = np.zeros((n_rasgos * 3, N_ACCIONES))
    k = 0
    for _ in range(episodios):
        pos = 0
        for t in range(len(sr) - 1):
            if sr[t] < 0 or sr[t + 1] < 0:
                continue
            s = sr[t] * 3 + _indice_posicion(pos)
            a = azar[k] if explora[k] else _mejor(q, s)
            k += 1
            nueva = _transicion(pos, a)
            r = nueva * np.log(c[t + 1] / c[t]) * 100.0 - coste * abs(nueva - pos)
            s2 = sr[t + 1] * 3 + _indice_posicion(nueva)
            mx = q[s2, 0]
            for b in range(1, N_ACCIONES):
                mx = max(mx, q[s2, b])
            q[s, a] += alpha * (r + gamma * mx - q[s, a])
            pos = nueva
    return q


def entrenar(x: np.ndarray, c: np.ndarray, p: dict[str, Any]) -> dict[str, Any]:
    tramos = int(p["tramos"])
    cs = cortes(x, tramos)
    sr = estados(x, cs, tramos)
    episodios = int(p["episodios"])
    pasos = episodios * max(len(sr) - 1, 0)
    rng = np.random.default_rng(int(p["semilla"]))
    explora = rng.random(pasos) < float(p["epsilon"])
    azar = rng.integers(0, N_ACCIONES, pasos)
    q = _entrenar(
        sr,
        np.asarray(c, np.float64),
        tramos ** x.shape[1],
        episodios,
        float(p["alpha"]),
        float(p["gamma"]),
        float(p["coste_pct"]),
        explora,
        azar,
    )
    return {"tipo": "qlearning", "tramos": tramos, "cortes": cs, "q": q.tolist()}


@njit(cache=True)
def _politica(sr: np.ndarray, q: np.ndarray, memoria: int, desde: int, hasta: int) -> np.ndarray:
    """[posición, posición antes del último paso] de cada barra en [desde, hasta), arrancando plano
    «memoria» barras antes; NaN donde no hay tantas barras."""
    out = np.full((hasta - desde, 2), np.nan)
    for t in range(desde, hasta):
        if t - memoria < 0:
            continue
        pos = 0
        previa = 0
        for s in range(t - memoria, t + 1):
            previa = pos
            if sr[s] >= 0:
                pos = _transicion(pos, _mejor(q, sr[s] * 3 + _indice_posicion(pos)))
        out[t - desde, 0] = pos
        out[t - desde, 1] = previa
    return out


def politica(m: dict[str, Any], x: np.ndarray, memoria: int) -> np.ndarray:
    sr = estados(x, m["cortes"], int(m["tramos"]))
    return _politica(sr, np.asarray(m["q"], np.float64), memoria, 0, len(x))


def walk_forward(x: np.ndarray, c: np.ndarray, p: dict[str, Any]) -> np.ndarray:
    """La política de cada barra con el agente de su tramo, entrenado con las «ventana» barras
    anteriores: la recompensa del paso s usa el cierre de s + 1 ≤ t."""
    n = len(c)
    ventana, cada, memoria = int(p["ventana"]), int(p["reentreno"]), int(p["memoria"])
    out = np.full((n, 2), np.nan)
    t = ventana
    while t < n:
        fin = min(n, t + cada)
        xs, cs_ = x[t - ventana : t + 1], c[t - ventana : t + 1]
        if np.isfinite(xs).all(axis=1).sum() >= 50:
            m = entrenar(xs, cs_, p)
            sr = estados(x[:fin], m["cortes"], int(m["tramos"]))
            out[t:fin] = _politica(sr, np.asarray(m["q"], np.float64), memoria, t, fin)
        t = fin
    return out


def congelar(x: np.ndarray, c: np.ndarray, p: dict[str, Any]) -> dict[str, Any]:
    if np.isfinite(x).all(axis=1).sum() < 50:
        raise ValueError("no hay muestras suficientes para entrenar el agente")
    m = entrenar(x, c, p)
    m["muestras"] = int(np.isfinite(x).all(axis=1).sum())
    m["rasgos"] = int(x.shape[1])
    return m


def salidas(pos: np.ndarray) -> dict[str, np.ndarray]:
    ahora, antes = pos[:, 0], pos[:, 1]
    return {
        "posicion": ahora,
        "compra": (ahora == 1) & (antes != 1),
        "venta": (ahora == -1) & (antes != -1),
        "cierra": (ahora == 0) & (antes != 0),
    }
