"""Pattern Scalp, reconstrucción (plan de la fase 8, §4; ADR-0053 y ADR-0019).

En cada barra *t*:

1. **El patrón** son los últimos *L* retornos logarítmicos, centrados y normalizados (media 0,
   norma 1), de modo que el producto escalar de dos patrones es su correlación de Pearson.
2. **Los vecinos** son los *K* tramos del pasado con mayor correlación con el actual, **solo entre
   los que ya conocen su desenlace**: un tramo que termina en *j* entra si *j + H ≤ t* y si está en
   las últimas «memoria» barras. A igual correlación gana el más reciente.
3. **Bayes:** de esos *K*, cuántos subieron en las *H* barras siguientes (cierre de *j + H* por
   encima del de *j*), con un prior Beta(1, 1): *p = (subidas + 1) / (K + 2)*.
4. **Markov:** los retornos de la memoria se discretizan (baja, plano, sube) y se cuenta cuántas
   veces el estado de *t* fue seguido de una subida, con suavizado de Laplace.
5. **La probabilidad** combina las dos (por defecto a partes iguales) y la **similitud** es la
   correlación media de los vecinos.

Todo con sumas en orden, de lo más viejo a lo más nuevo, como el EA: la paridad es exacta salvo
empates de correlación al último bit. La definición de StratOS no es pública: esto reproduce su
idea (bayes, Markov y patrones por Pearson), no su código.
"""

import numpy as np
from numba import njit


@njit(cache=True)
def _patrones(
    x: np.ndarray, largo: int, vecinos: int, horizonte: int, memoria: int, peso_markov: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    n = len(x)
    prob = np.full(n, np.nan)
    sim = np.full(n, np.nan)
    camino = np.full((n, horizonte), np.nan)  # el camino medio de los vecinos (la proyección)
    r = np.full(n, np.nan)
    for i in range(1, n):
        if np.isfinite(x[i]) and np.isfinite(x[i - 1]) and x[i] > 0.0 and x[i - 1] > 0.0:
            r[i] = np.log(x[i] / x[i - 1])
    w = np.zeros((n, largo))
    ok = np.zeros(n, np.bool_)
    for j in range(largo, n):
        s = 0.0
        bien = True
        for q in range(largo):
            v = r[j - largo + 1 + q]
            if not np.isfinite(v):
                bien = False
                break
            s += v
        if not bien:
            continue
        media = s / largo
        ss = 0.0
        for q in range(largo):
            d = r[j - largo + 1 + q] - media
            ss += d * d
        if ss <= 0.0:
            continue
        norma = np.sqrt(ss)
        for q in range(largo):
            w[j, q] = (r[j - largo + 1 + q] - media) / norma
        ok[j] = True
    estado = np.full(n, -1, np.int64)
    for i in range(n):
        if np.isfinite(r[i]):
            estado[i] = 2 if r[i] > 0.0 else (0 if r[i] < 0.0 else 1)
    mejor_c = np.empty(vecinos)
    mejor_j = np.empty(vecinos, np.int64)
    for t in range(n):
        if not ok[t]:
            continue
        for k in range(vecinos):
            mejor_c[k] = -np.inf
            mejor_j[k] = -1
        validos = 0
        desde = max(largo, t - memoria)
        for j in range(desde, t - horizonte + 1):
            if not ok[j] or not np.isfinite(x[j]) or not np.isfinite(x[j + horizonte]):
                continue
            validos += 1
            c = 0.0
            for q in range(largo):
                c += w[t, q] * w[j, q]
            # Inserción en los K mejores: más correlación; a igual, el más reciente (j mayor).
            if c > mejor_c[vecinos - 1] or (c == mejor_c[vecinos - 1] and j > mejor_j[vecinos - 1]):
                p = vecinos - 1
                while p > 0 and (
                    c > mejor_c[p - 1] or (c == mejor_c[p - 1] and j > mejor_j[p - 1])
                ):
                    mejor_c[p] = mejor_c[p - 1]
                    mejor_j[p] = mejor_j[p - 1]
                    p -= 1
                mejor_c[p] = c
                mejor_j[p] = j
        if validos < vecinos:
            continue
        subidas = 0
        suma_c = 0.0
        for k in range(vecinos):
            j = mejor_j[k]
            if x[j + horizonte] > x[j]:
                subidas += 1
            suma_c += mejor_c[k]
            for h in range(horizonte):
                if k == 0:
                    camino[t, h] = 0.0
                camino[t, h] += np.log(x[j + h + 1] / x[j]) / vecinos
        p_vec = (subidas + 1.0) / (vecinos + 2.0)
        actual = estado[t]
        cuenta = np.zeros(3)
        for i in range(max(2, t - memoria + 1), t + 1):
            if estado[i - 1] == actual and estado[i] >= 0:
                cuenta[estado[i]] += 1.0
        p_mk = (cuenta[2] + 1.0) / (cuenta[0] + cuenta[1] + cuenta[2] + 3.0)
        prob[t] = peso_markov * p_mk + (1.0 - peso_markov) * p_vec
        sim[t] = suma_c / vecinos
    return prob, sim, camino


def pattern_scalp(
    x: np.ndarray,
    largo: int = 20,
    vecinos: int = 30,
    horizonte: int = 5,
    memoria: int = 2000,
    peso_markov: float = 0.5,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(probabilidad de subir en `horizonte` barras, similitud media de los vecinos, camino medio
    de los vecinos en retornos log acumulados): este último solo para la proyección del Quant
    Lab, nunca entra en el motor."""
    return _patrones(np.asarray(x, np.float64), int(largo), int(vecinos), int(horizonte),
                     int(memoria), float(peso_markov))  # fmt: skip
