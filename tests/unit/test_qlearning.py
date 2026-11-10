"""Agente de Q-learning (ADR-0046): sin mirar el futuro, determinista, memoria finita y que
aprende un patrón plantado."""

import numpy as np

from core.engine.series import EVALUADORES
from core.ia import qlearning

P = {"tramos": 3, "memoria": 10, "ventana": 600, "reentreno": 150, "episodios": 15,
     "alpha": 0.1, "gamma": 0.5, "epsilon": 0.1, "coste_pct": 0.0, "semilla": 4}  # fmt: skip


def _datos(n: int = 2000) -> tuple[np.ndarray, np.ndarray]:
    """El rasgo anticipa el signo del retorno de la barra siguiente."""
    rng = np.random.default_rng(2)
    rasgo = rng.normal(0, 1, n)
    r = 0.002 * np.sign(np.r_[0.0, rasgo[:-1]]) + rng.normal(0, 0.0005, n)
    return np.column_stack([rasgo, rng.normal(0, 1, n)]), 100 * np.exp(np.cumsum(r))


def test_walk_forward_no_mira_el_futuro_y_es_determinista() -> None:
    x, c = _datos()
    entero = qlearning.walk_forward(x, c, P)
    np.testing.assert_array_equal(entero, qlearning.walk_forward(x, c, P))
    for corte in (900, 1500):
        parcial = qlearning.walk_forward(x[:corte], c[:corte], P)
        np.testing.assert_array_equal(entero[:corte], parcial)


def test_aprende_el_patron_plantado() -> None:
    x, c = _datos()
    pos = qlearning.walk_forward(x, c, P)[:, 0]
    ok = np.isfinite(pos)
    sig = np.sign(np.diff(np.log(c)))  # el retorno de t a t + 1
    acierto = (pos[:-1][ok[:-1]] == sig[ok[:-1]]).mean()
    assert acierto > 0.6, acierto


def test_memoria_finita() -> None:
    """La posición de t solo depende de las «memoria» barras anteriores."""
    x, c = _datos()
    m = qlearning.congelar(x, c, P)
    a = qlearning.politica(m, x, 10)
    y = x.copy()
    y[:500] = np.random.default_rng(9).normal(0, 1, (500, 2))
    b = qlearning.politica(m, y, 10)
    np.testing.assert_array_equal(a[511:], b[511:])
    assert np.isnan(a[:10]).all() and np.isfinite(a[10:]).all()


def test_el_modelo_congelado_en_el_nodo() -> None:
    x, c = _datos()
    m = qlearning.congelar(x, c, P)
    assert len(m["q"]) == 3**2 * 3 and len(m["cortes"]) == 2
    from tests.lookahead.test_lookahead_nodos import _mercado

    mer = _mercado("M15")
    n = mer.barra.n
    out = EVALUADORES["ia.qlearning"](
        mer, {"x1": x[:n, 0], "x2": x[:n, 1]}, {**P, "modelo": m, "congelado_siempre": True}
    )
    pos = qlearning.politica(m, x[:n], 10)
    np.testing.assert_array_equal(out["posicion"], pos[:, 0])
    assert (out["compra"] == ((pos[:, 0] == 1) & (pos[:, 1] != 1))).all()
    assert out["compra"].any() and out["venta"].any()
