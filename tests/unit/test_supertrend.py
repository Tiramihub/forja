"""Supertrend de Forja (ADR-0038): la recursión de siempre sobre una ventana finita."""

import math

import numpy as np
import pytest

from core.indicators.tendencia import supertrend, ventana_supertrend
from core.indicators.volatilidad import atr


def _referencia(h, lo, c, periodo, mult):  # type: ignore[no-untyped-def]
    """La definición escrita a mano, en Python puro, barra a barra."""
    a = atr(h, lo, c, periodo)
    w = ventana_supertrend(periodo)
    n = len(c)
    linea = [math.nan] * n
    alcista = [False] * n
    for t in range(n):
        s = t - w + 1
        if s < 0 or any(math.isnan(a[i]) for i in range(s, t + 1)):
            continue
        arriba = (h[s] + lo[s]) / 2 + mult * a[s]
        abajo = (h[s] + lo[s]) / 2 - mult * a[s]
        sube = True
        for i in range(s + 1, t + 1):
            ab = (h[i] + lo[i]) / 2 + mult * a[i]
            bb = (h[i] + lo[i]) / 2 - mult * a[i]
            arriba = ab if (ab < arriba or c[i - 1] > arriba) else arriba
            abajo = bb if (bb > abajo or c[i - 1] < abajo) else abajo
            sube = (c[i] >= abajo) if sube else (c[i] > arriba)
        linea[t] = abajo if sube else arriba
        alcista[t] = sube
    return np.array(linea), np.array(alcista)


def _velas(n: int = 900, semilla: int = 3) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.Generator(np.random.PCG64(semilla))
    c = 100 + np.cumsum(rng.normal(0, 1, n))
    h = c + np.abs(rng.normal(0, 0.6, n))
    lo = c - np.abs(rng.normal(0, 0.6, n))
    return h, lo, c


@pytest.mark.parametrize(("periodo", "mult"), [(10, 3.0), (5, 1.5), (14, 2.0)])
def test_igual_que_la_definicion_a_mano(periodo: int, mult: float) -> None:
    h, lo, c = _velas()
    linea, alcista = supertrend(h, lo, c, periodo, mult)
    ref_l, ref_a = _referencia(h, lo, c, periodo, mult)
    np.testing.assert_array_equal(linea, ref_l)
    np.testing.assert_array_equal(alcista, ref_a)


def test_calentamiento() -> None:
    h, lo, c = _velas()
    linea, alcista = supertrend(h, lo, c, 10, 3.0)
    # El ATR de MT5 empieza en la barra `periodo`; la ventana, 100 barras después.
    primero = 10 + ventana_supertrend(10) - 1
    assert np.isnan(linea[:primero]).all() and not alcista[:primero].any()
    assert np.isfinite(linea[primero:]).all()


def test_memoria_finita_no_depende_de_donde_empiece_el_historico() -> None:
    """Lo que hace posible la paridad: el valor de t solo mira las últimas barras. La tendencia
    sale idéntica; la línea, salvo el redondeo de la suma móvil del ATR (como en MT5)."""
    h, lo, c = _velas()
    linea, alcista = supertrend(h, lo, c, 10, 3.0)
    corte = 300
    l2, a2 = supertrend(h[corte:], lo[corte:], c[corte:], 10, 3.0)
    desde = 10 + ventana_supertrend(10) - 1  # ya calentado en la serie recortada
    np.testing.assert_array_equal(alcista[corte + desde :], a2[desde:])
    np.testing.assert_allclose(linea[corte + desde :], l2[desde:], rtol=1e-12)


def test_tendencia_clara() -> None:
    n = 400
    c = np.linspace(100, 200, n)
    h, lo = c + 0.5, c - 0.5
    linea, alcista = supertrend(h, lo, c, 10, 3.0)
    assert alcista[200:].all() and (linea[200:] < c[200:]).all()
    linea, alcista = supertrend(h[::-1], lo[::-1], c[::-1], 10, 3.0)
    assert not alcista[200:].any() and (linea[200:] > c[::-1][200:]).all()


def test_la_ventana() -> None:
    assert ventana_supertrend(1) == 50
    assert ventana_supertrend(10) == 100
    assert ventana_supertrend(200) == 2000
