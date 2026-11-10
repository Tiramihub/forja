"""El LSTM (ADR-0047): determinista, sin mirar el futuro, aprende un patrón plantado y su ONNX
congelado es lo que evalúa el nodo."""

import numpy as np

from core.engine.series import EVALUADORES
from core.ia import etiquetas, lstm

P = {"horizonte": 3, "umbral": 0.55, "ventana": 600, "reentreno": 300, "semilla": 2,
     "secuencia": 8, "ocultas": 6, "epocas": 6}  # fmt: skip


def _datos(n: int = 1500) -> tuple[np.ndarray, np.ndarray]:
    """Un rasgo que, sumado en las 3 últimas barras, anticipa el retorno de las 3 siguientes."""
    rng = np.random.default_rng(3)
    rasgo = rng.normal(0, 1, n)
    pasos = rng.normal(0, 1, n)
    for t in range(2, n - 3):
        pasos[t + 1 : t + 4] += 0.25 * rasgo[t - 2 : t + 1].sum()
    return np.column_stack([rasgo, rng.normal(0, 1, n)]), 100 + np.cumsum(pasos)


def test_determinista_y_sin_mirar_el_futuro() -> None:
    x, c = _datos()
    a = lstm.walk_forward(x, c, P)
    np.testing.assert_array_equal(a, lstm.walk_forward(x, c, P))
    np.testing.assert_array_equal(a[:1100], lstm.walk_forward(x[:1100], c[:1100], P))


def test_aprende_el_patron_plantado() -> None:
    x, c = _datos()
    prob = lstm.walk_forward(x, c, P)
    y = etiquetas(c, 3)
    ok = np.isfinite(prob) & np.isfinite(y)
    assert ok.sum() > 500
    assert ((prob[ok] > 0.5) == (y[ok] == 1)).mean() > 0.6


def test_el_onnx_congelado_en_el_nodo() -> None:
    x, c = _datos()
    m = lstm.congelar(x, c, P)
    assert m["secuencia"] == 8 and m["rasgos"] == 2 and len(m["onnx"]) < 50_000
    from tests.lookahead.test_lookahead_nodos import _mercado

    mer = _mercado("M15")
    n = mer.barra.n
    out = EVALUADORES["ia.lstm"](
        mer, {"x1": x[:n, 0], "x2": x[:n, 1]}, {**P, "modelo": m, "congelado_siempre": True}
    )
    np.testing.assert_array_equal(out["probabilidad"], lstm.predecir(m, x[:n]))
    assert np.isnan(out["probabilidad"][:7]).all() and np.isfinite(out["probabilidad"][7:]).all()
