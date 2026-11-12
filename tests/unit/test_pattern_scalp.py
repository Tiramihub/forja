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


def test_la_proyeccion_se_mide_y_no_se_regala() -> None:
    """Fase 8, §5: en un paseo aleatorio la proyección no mejora al azar; con una forma plantada,
    la dirección acierta más que el 50 % en las dos mitades."""
    from core.quantlab.proyeccion import medir

    azar = medir(_serie(5000, 5), patron=20, vecinos=30, horizonte=5, memoria=1000)
    assert not azar.mejora_al_azar and azar.n > 3000
    assert abs(azar.acierto - 0.5) < 0.03 and azar.brier_azar == 0.25

    rng = np.random.default_rng(6)
    r = rng.normal(0, 0.01, 6000)
    for i in range(3, len(r)):
        if r[i - 3] < r[i - 2] < r[i - 1]:
            r[i] = abs(r[i]) + 0.01
    x = 100 * np.exp(np.cumsum(r))
    plantada = medir(x, patron=3, vecinos=30, horizonte=1, memoria=2000, peso_markov=0.0)
    assert plantada.acierto > 0.55 and plantada.p < 0.05
    assert all(m.acierto > 0.5 for m in plantada.mitades)
    assert medir(x[:30]).n == 0


def test_el_flujo_de_la_proyeccion_queda_en_el_registro(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import json

    from core.data.almacen import Almacen
    from core.flujos.proyeccion import proyeccion
    from core.trials.registro import Registro
    from core.validate.sinteticas import serie_sintetica

    Almacen(tmp_path).escribir({("XAUUSD", "H1"): serie_sintetica(dias=200, semilla=8)},
                               fuente="dukascopy")  # fmt: skip
    with Registro(tmp_path / "forja.sqlite") as reg:
        r = proyeccion("XAUUSD", "H1", almacen=Almacen(tmp_path), registro=reg,
                       params={"memoria": 500})  # fmt: skip
        assert reg.contar(r.datos["medida"] and _familia(r.datos["params"])) == 1
    guardado = json.loads((r.carpeta / "proyeccion.json").read_text(encoding="utf-8"))
    assert guardado["params"]["memoria"] == 500 and "referencia" in guardado["nota"]
    assert guardado["medida"]["n"] > 1000


def _familia(params: dict) -> str:  # type: ignore[type-arg]
    from core.flujos.proyeccion import grafo_de
    from core.graph.hash import hash_familia

    return hash_familia(grafo_de(params, "H1"))
