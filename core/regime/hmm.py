"""Clasificador HMM (v2 de §10; plan de la fase 7, §2).

Un modelo oculto de Markov gaussiano (covarianza diagonal) sobre dos rasgos de cada barra:

- **retorno:** log(c_t / c_(t-1));
- **volatilidad:** la raíz de la media de los retornos al cuadrado de las últimas «ventana» barras.

Los dos se estandarizan con la media y la desviación de la muestra de entrenamiento.

- **Entrenamiento:** Baum-Welch con un arranque determinista (los estados empiezan como los
  cuantiles de la volatilidad), sin azar. Los estados se ordenan por su volatilidad media: el 1 es
  el más tranquilo.
- **Filtrado con memoria finita:** el estado de la barra t es el más probable del algoritmo forward
  arrancado en π en la barra t − memoria + 1. Nunca se suaviza con datos de después. Con la memoria
  finita, el motor y el EA dan lo mismo aunque empiecen en barras distintas (como el Supertrend,
  ADR-0038).
- **Sin modelo congelado** se entrena en ventana creciente: cada «reentreno» barras, con todas las
  anteriores. **Congelado** (ADR-0043), el motor y el EA filtran con el mismo modelo.

Implementación propia en NumPy y Numba, determinista (respuesta 3 del plan de la fase 7). El
oráculo de las pruebas es otra implementación, directa y en espacio logarítmico: `hmmlearn` no
tiene paquete para Python 3.14 en Windows.
"""

from typing import Any

import numpy as np
from numba import njit

ITERACIONES = 40
TOLERANCIA = 1e-6
VARIANZA_MIN = 1e-4
PERMANENCIA = 0.9  # la diagonal de la matriz de transición al empezar


@njit(cache=True)
def _volatilidad(r: np.ndarray, ventana: int) -> np.ndarray:
    """La suma va de la barra más nueva a la más vieja, de una en una, como en el EA: con sumas
    acumuladas saldría distinta en la última cifra y la paridad no sería exacta."""
    n = len(r)
    v = np.full(n, np.nan)
    for t in range(ventana, n):
        s = 0.0
        for q in range(ventana):
            s += r[t - q] * r[t - q]
        v[t] = np.sqrt(s / ventana)
    return v


def rasgos(c: np.ndarray, ventana: int) -> np.ndarray:
    """[retorno, volatilidad] de cada barra (NaN donde aún no hay «ventana» retornos). v_t usa los
    retornos t − ventana + 1 … t."""
    n = len(c)
    r = np.full(n, np.nan)
    if n > 1:
        r[1:] = np.log(c[1:] / c[:-1])
    return np.column_stack([r, _volatilidad(r, int(ventana))])


@njit(cache=True)
def _emisiones(x: np.ndarray, mu: np.ndarray, var: np.ndarray) -> np.ndarray:
    """La verosimilitud de cada barra en cada estado, escalada por su máximo (no cambia nada al
    normalizar y evita el desbordamiento por abajo)."""
    n, d = x.shape
    k = mu.shape[0]
    b = np.empty((n, k))
    for t in range(n):
        mx = -1e300
        for s in range(k):
            lp = 0.0
            for j in range(d):
                dif = x[t, j] - mu[s, j]
                lp += -0.5 * (np.log(2.0 * np.pi * var[s, j]) + dif * dif / var[s, j])
            b[t, s] = lp
            if lp > mx:
                mx = lp
        for s in range(k):
            b[t, s] = np.exp(b[t, s] - mx)
    return b


@njit(cache=True)
def _baum_welch(
    x: np.ndarray, pi: np.ndarray, a: np.ndarray, mu: np.ndarray, var: np.ndarray, iters: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    n, d = x.shape
    k = mu.shape[0]
    previo = -1e300
    for _ in range(iters):
        b = _emisiones(x, mu, var)
        alfa = np.empty((n, k))
        escala = np.empty(n)
        for s in range(k):
            alfa[0, s] = pi[s] * b[0, s]
        escala[0] = alfa[0].sum()
        alfa[0] /= escala[0]
        for t in range(1, n):
            for s in range(k):
                acc = 0.0
                for q in range(k):
                    acc += alfa[t - 1, q] * a[q, s]
                alfa[t, s] = acc * b[t, s]
            escala[t] = alfa[t].sum()
            if escala[t] <= 0.0:
                escala[t] = 1e-300
            alfa[t] /= escala[t]
        beta = np.ones((n, k))
        for t in range(n - 2, -1, -1):
            for q in range(k):
                acc = 0.0
                for s in range(k):
                    acc += a[q, s] * b[t + 1, s] * beta[t + 1, s]
                beta[t, q] = acc / escala[t + 1]
        gamma = alfa * beta
        for t in range(n):
            tot = gamma[t].sum()
            if tot > 0.0:
                gamma[t] /= tot
        xi = np.zeros((k, k))
        m = np.empty((k, k))
        for t in range(n - 1):
            tot = 0.0
            for q in range(k):
                for s in range(k):
                    m[q, s] = alfa[t, q] * a[q, s] * b[t + 1, s] * beta[t + 1, s]
                    tot += m[q, s]
            if tot > 0.0:
                for q in range(k):
                    for s in range(k):
                        xi[q, s] += m[q, s] / tot
        pi = gamma[0].copy()
        for q in range(k):
            fila = xi[q].sum()
            if fila > 0.0:
                a[q] = xi[q] / fila
            peso = gamma[:, q].sum()
            if peso > 0.0:
                for j in range(d):
                    mu[q, j] = (gamma[:, q] * x[:, j]).sum() / peso
                    dif = x[:, j] - mu[q, j]
                    var[q, j] = max((gamma[:, q] * dif * dif).sum() / peso, 1e-4)
        # La log-verosimilitud con las emisiones escaladas solo sirve para ver si ya no mejora.
        total = np.log(escala).sum()
        if abs(total - previo) < 1e-6 * max(1.0, abs(total)):
            break
        previo = total
    return pi, a, mu, var


def entrenar(x: np.ndarray, estados: int, iteraciones: int = ITERACIONES) -> dict[str, Any]:
    """El modelo con las filas finitas de `x` (rasgos sin estandarizar)."""
    ok = np.isfinite(x).all(axis=1)
    datos = x[ok]
    if len(datos) < 20 * estados:
        raise ValueError("no hay barras suficientes para entrenar el HMM")
    media = datos.mean(axis=0)
    desv = datos.std(axis=0)
    desv[desv == 0] = 1.0
    z = (datos - media) / desv
    # Arranque sin azar: cada estado, un tramo de cuantiles de la volatilidad.
    orden = np.argsort(z[:, 1], kind="stable")
    grupos = np.array_split(orden, estados)
    mu = np.array([z[g].mean(axis=0) for g in grupos])
    var = np.array([np.maximum(z[g].var(axis=0), VARIANZA_MIN) for g in grupos])
    a = np.full((estados, estados), (1 - PERMANENCIA) / max(estados - 1, 1))
    np.fill_diagonal(a, PERMANENCIA if estados > 1 else 1.0)
    pi = np.full(estados, 1.0 / estados)
    pi, a, mu, var = _baum_welch(z, pi, a, mu, var, iteraciones)
    # Los estados, de menos a más volátil.
    p = np.argsort(mu[:, 1], kind="stable")
    return {
        "tipo": "hmm",
        "estados": estados,
        "pi": pi[p].tolist(),
        "a": a[np.ix_(p, p)].tolist(),
        "mu": mu[p].tolist(),
        "var": var[p].tolist(),
        "media": media.tolist(),
        "desv": desv.tolist(),
        "muestras": len(datos),
    }


@njit(cache=True)
def _filtrar(
    z: np.ndarray, pi: np.ndarray, a: np.ndarray, mu: np.ndarray, var: np.ndarray, memoria: int,
    desde: int, hasta: int, estado: np.ndarray, prob: np.ndarray,
) -> None:  # fmt: skip
    n = z.shape[0]
    k = mu.shape[0]
    fin = min(hasta, n)
    ini0 = max(desde - memoria + 1, 0)
    if fin <= ini0:
        return
    # Las emisiones de cada barra no dependen de la ventana: una vez para todas.
    finita = np.empty(fin - ini0, np.bool_)
    for u in range(ini0, fin):
        finita[u - ini0] = np.isfinite(z[u, 0]) and np.isfinite(z[u, 1])
    zz = z[ini0:fin].copy()
    for u in range(fin - ini0):
        if not finita[u]:
            zz[u, 0] = 0.0
            zz[u, 1] = 0.0
    bb = _emisiones(zz, mu, var)
    malas = 0  # las barras sin dato dentro de la ventana [t - memoria + 1, t]
    alfa = np.empty(k)
    nuevo = np.empty(k)
    for t in range(desde, fin):
        ini = t - memoria + 1
        if ini < 0:
            continue
        if t == desde or ini - 1 < ini0:
            malas = 0
            for u in range(ini, t + 1):
                if not finita[u - ini0]:
                    malas += 1
        else:
            if not finita[t - ini0]:
                malas += 1
            if not finita[ini - 1 - ini0]:
                malas -= 1
        if malas > 0:
            continue
        base = ini - ini0
        tot = 0.0
        for s in range(k):
            alfa[s] = pi[s] * bb[base, s]
            tot += alfa[s]
        for s in range(k):
            alfa[s] /= tot
        for u in range(1, memoria):
            tot = 0.0
            for s in range(k):
                acc = 0.0
                for q in range(k):
                    acc += alfa[q] * a[q, s]
                nuevo[s] = acc * bb[base + u, s]
                tot += nuevo[s]
            for s in range(k):
                alfa[s] = nuevo[s] / tot if tot > 0.0 else 1.0 / k
        mejor = 0
        for s in range(1, k):
            if alfa[s] > alfa[mejor]:
                mejor = s
        estado[t] = mejor
        prob[t] = alfa[mejor]


def filtrar(
    x: np.ndarray, m: dict[str, Any], memoria: int, desde: int = 0, hasta: int | None = None,
    estado: np.ndarray | None = None, prob: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:  # fmt: skip
    """El estado más probable (0 = el más tranquilo; −1 sin dato) y su probabilidad filtrada, en
    las barras [desde, hasta), con el modelo `m`."""
    n = len(x)
    estado = np.full(n, -1, np.int64) if estado is None else estado
    prob = np.full(n, np.nan) if prob is None else prob
    z = (x - np.asarray(m["media"])) / np.asarray(m["desv"])
    _filtrar(
        np.ascontiguousarray(z), np.asarray(m["pi"], np.float64), np.asarray(m["a"], np.float64),
        np.asarray(m["mu"], np.float64), np.asarray(m["var"], np.float64), int(memoria),
        int(desde), n if hasta is None else int(hasta), estado, prob,
    )  # fmt: skip
    return estado, prob


def walk_forward(
    x: np.ndarray, estados: int, memoria: int, minimo: int, reentreno: int
) -> tuple[np.ndarray, np.ndarray]:
    """Sin modelo congelado: en la barra t se filtra con el modelo entrenado con las barras
    anteriores a su último reentreno (ventana creciente). Nada mira el futuro."""
    n = len(x)
    estado = np.full(n, -1, np.int64)
    prob = np.full(n, np.nan)
    validas = np.cumsum(np.isfinite(x).all(axis=1))
    t = int(np.searchsorted(validas, minimo)) + 1  # la primera con «minimo» barras válidas antes
    while t < n:
        fin = min(n, t + reentreno)
        try:
            m = entrenar(x[:t], estados)
        except ValueError:
            t = fin
            continue
        filtrar(x, m, memoria, t, fin, estado, prob)
        t = fin
    return estado, prob
