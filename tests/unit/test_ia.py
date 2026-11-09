"""Nodos de IA (ADR-0017, ADR-0043): walk-forward sin mirar el futuro, determinismo, que aprenden
un patrón plantado y que el modelo congelado da lo mismo que su evaluación."""

import numpy as np
import pytest

from core import ia
from core.engine.series import EVALUADORES

P = {
    "horizonte": 5,
    "umbral": 0.55,
    "ventana": 300,
    "reentreno": 60,
    "semilla": 3,
    "arboles": 8,
    "profundidad": 3,
}


def _datos(n: int = 1500, semilla: int = 1) -> tuple[np.ndarray, np.ndarray]:
    """Un rasgo que anticipa la dirección de las 5 barras siguientes, y ruido."""
    rng = np.random.default_rng(semilla)
    rasgo = rng.normal(0, 1, n)
    pasos = rng.normal(0, 1, n)
    for t in range(n - 5):
        pasos[t + 1 : t + 6] += 0.4 * rasgo[t]
    return np.column_stack([rasgo, rng.normal(0, 1, n)]), 100 + np.cumsum(pasos)


@pytest.mark.parametrize("tipo", ["ia.perceptron", "ia.bosque"])
def test_walk_forward_no_mira_el_futuro(tipo: str) -> None:
    x, c = _datos()
    entero = ia.walk_forward(tipo, x, c, P)
    for corte in (700, 1000, 1300):
        parcial = ia.walk_forward(tipo, x[:corte], c[:corte], P)
        np.testing.assert_array_equal(entero[:corte], parcial)


@pytest.mark.parametrize("tipo", ["ia.perceptron", "ia.bosque"])
def test_aprende_el_patron_plantado_y_es_determinista(tipo: str) -> None:
    x, c = _datos()
    prob = ia.walk_forward(tipo, x, c, P)
    assert np.array_equal(prob, ia.walk_forward(tipo, x, c, P), equal_nan=True)
    y = ia.etiquetas(c, 5)
    ok = np.isfinite(prob) & np.isfinite(y)
    acierto = ((prob[ok] > 0.5) == (y[ok] == 1)).mean()
    assert acierto > 0.6, acierto


@pytest.mark.parametrize("tipo", ["ia.perceptron", "ia.bosque"])
def test_el_modelo_congelado_se_evalua_igual(tipo: str) -> None:
    x, c = _datos()
    m = ia.congelar(tipo, x, c, P)
    assert m["muestras"] > 1000
    prob = ia.predecir(m, x)
    assert np.isfinite(prob[:-5]).all() and ((prob >= 0) & (prob <= 1)).all()
    # El evaluador del nodo usa el modelo congelado si viene en los parámetros.
    from tests.lookahead.test_lookahead_nodos import _mercado

    mer = _mercado("M15")
    n = mer.barra.n
    e = {"x1": x[:n, 0], "x2": x[:n, 1]}
    out = EVALUADORES[tipo](mer, e, {**P, "modelo": m})
    np.testing.assert_array_equal(out["probabilidad"], ia.predecir(m, x[:n]))
    assert (out["senal"] == (out["probabilidad"] > 0.55)).all()
