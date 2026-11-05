"""`como_tester` (ADR-0030): el tester llena en el nivel aunque haya gap. Un backtest normal, no."""

import numpy as np

from core.engine import nucleo as nu


def _datos() -> dict[str, np.ndarray]:
    return {
        "bo": np.array([100.0, 95.0]),
        "bh": np.array([100.0, 96.0]),
        "bl": np.array([100.0, 94.0]),
    }


def test_el_gap_sale_en_la_apertura_y_en_el_tester_en_el_nivel() -> None:
    d = _datos()
    a = (1.0, 99.0, 200.0, 1, False, d["bo"], d["bh"], d["bl"], d["bo"], d["bh"], d["bl"], 0.0)
    assert nu.revisar_barra(*a) == (nu.STOP, 95.0)
    assert nu.revisar_barra(*a, False) == (nu.STOP, 95.0)
    assert nu.revisar_barra(*a, True) == (nu.STOP, 99.0)


def test_el_slippage_va_en_contra_del_stop_y_no_toca_el_objetivo() -> None:
    d = _datos()
    x = (d["bo"], d["bh"], d["bl"], d["bo"], d["bh"], d["bl"])
    assert nu.revisar_barra(1.0, 99.0, 200.0, 1, False, *x, 0.5) == (nu.STOP, 94.5)
    assert nu.revisar_barra(-1.0, 95.5, 0.0, 1, False, *x, 0.5) == (nu.STOP, 96.0)
    assert nu.revisar_barra(1.0, 0.0, 95.5, 1, False, *x, 0.5) == (nu.OBJETIVO, 95.5)
    assert nu.revisar_barra(-1.0, 200.0, 95.5, 1, False, *x, 0.5) == (nu.OBJETIVO, 95.0)
