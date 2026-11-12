"""Pattern Scalp (plan de la fase 8, §4 y §6): contra un oráculo directo en NumPy, sin lookahead,
neutral en un paseo aleatorio y capaz de ver un patrón plantado."""

import numpy as np

from core.indicators.patrones import pattern_scalp


def _oraculo(x: np.ndarray, L: int, K: int, H: int, M: int, w: float, t: int) -> float:
    """Lo mismo, escrito sin pensar en la velocidad: correlación con `np.corrcoef`, orden con
    `sorted`, y Markov contando pares."""
    r = np.r_[np.nan, np.diff(np.log(x))]

    def ventana(j: int) -> np.ndarray:
        return r[j - L + 1 : j + 1]

    if t < L or not np.isfinite(ventana(t)).all():
        return float("nan")
    cand = []
    for j in range(max(L, t - M), t - H + 1):
        v = ventana(j)
        if np.isfinite(v).all() and v.std() > 0:
            cand.append((float(np.corrcoef(ventana(t), v)[0, 1]), j))
    if len(cand) < K:
        return float("nan")
    elegidos = sorted(cand, key=lambda cj: (-cj[0], -cj[1]))[:K]
    subidas = sum(x[j + H] > x[j] for _, j in elegidos)
    p_vec = (subidas + 1) / (K + 2)
    estado = np.sign(r)
    pares = [estado[i] for i in range(max(2, t - M + 1), t + 1) if estado[i - 1] == estado[t]]
    p_mk = (sum(1 for e in pares if e > 0) + 1) / (len(pares) + 3)
    return w * p_mk + (1 - w) * p_vec


def _serie(n: int, semilla: int) -> np.ndarray:
    rng = np.random.default_rng(semilla)
    return np.asarray(100 * np.exp(np.cumsum(rng.normal(0, 0.01, n))))


def test_coincide_con_el_oraculo() -> None:
    x = _serie(900, 1)
    prob, sim, camino = pattern_scalp(x, 10, 15, 3, 300, 0.4)
    for t in (5, 40, 200, 450, 899):
        esperado = _oraculo(x, 10, 15, 3, 300, 0.4, t)
        if np.isnan(esperado):
            assert np.isnan(prob[t]), t
        else:
            assert abs(prob[t] - esperado) < 1e-12, t
    assert np.nanmin(sim) > -1.0 and np.nanmax(sim) <= 1.0 + 1e-12
    assert camino.shape == (900, 3) and np.isfinite(camino[899]).all()


def test_no_mira_el_futuro() -> None:
    x = _serie(1500, 2)
    completo = pattern_scalp(x, 20, 30, 5, 500, 0.5)[0]
    for corte in (400, 800, 1200):
        cortado = pattern_scalp(x[:corte], 20, 30, 5, 500, 0.5)[0]
        np.testing.assert_array_equal(cortado, completo[:corte])


def test_neutral_en_un_paseo_aleatorio() -> None:
    """Sin nada que aprender, la probabilidad ronda 0,5 y no acierta más que el azar."""
    x = _serie(6000, 3)
    prob = pattern_scalp(x, 20, 30, 5, 2000, 0.5)[0]
    ok = np.isfinite(prob[:-5])
    sube = x[5:] > x[:-5]
    assert abs(np.nanmean(prob) - 0.5) < 0.02
    acierto = ((prob[:-5][ok] > 0.5) == sube[ok]).mean()
    assert abs(acierto - 0.5) < 0.03


def test_ve_un_patron_plantado() -> None:
    """Tras tres retornos crecientes (una forma, que es lo que mide Pearson: centra los retornos y
    no ve su signo), la serie sube con fuerza en la barra siguiente. Los vecinos lo aprenden y la
    probabilidad tras esa forma queda claramente por encima del resto."""
    rng = np.random.default_rng(4)
    r = rng.normal(0, 0.01, 6000)
    for i in range(3, len(r)):
        if r[i - 3] < r[i - 2] < r[i - 1]:
            r[i] = abs(r[i]) + 0.01
    x = 100 * np.exp(np.cumsum(r))
    prob = pattern_scalp(x, 3, 30, 1, 2000, 0.0)[0]  # solo los vecinos
    forma = np.zeros(len(r), bool)
    forma[2:] = (r[:-2] < r[1:-1]) & (r[1:-1] < r[2:])  # la forma termina en la barra t
    ok = np.isfinite(prob)
    assert np.mean(prob[forma & ok]) > np.mean(prob[~forma & ok]) + 0.15
