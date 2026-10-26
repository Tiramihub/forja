"""ADR-0002: Numba funciona en Python 3.14 y compila sin fastmath."""

import numpy as np
from numba import njit


@njit(cache=False)
def _suma_acumulada(x: np.ndarray) -> np.ndarray:
    salida = np.empty_like(x)
    total = 0.0
    for i in range(x.shape[0]):
        total += x[i]
        salida[i] = total
    return salida


def test_numba_humo() -> None:
    x = np.array([1.0, 2.0, 3.5, -0.5])
    resultado = _suma_acumulada(x)
    np.testing.assert_array_equal(resultado, np.array([1.0, 3.0, 6.5, 6.0]))
    # Se compiló de verdad (hay al menos una firma nativa), no se ejecutó en Python.
    assert len(_suma_acumulada.signatures) == 1
