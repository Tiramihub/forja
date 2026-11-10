"""Portafolio (plan de la fase 6, §2): correlaciones, contribución al riesgo y pesos con matrices
conocidas; el walk-forward de los pesos sin mirar el futuro; el Monte Carlo conserva la
correlación entre estrategias."""

import numpy as np
import pytest

from core import portfolio as pf


def _independientes(
    n: int = 3000, vols: tuple[float, ...] = (0.01, 0.02), semilla: int = 1
) -> np.ndarray:
    rng = np.random.default_rng(semilla)
    return np.column_stack([rng.normal(0.0002, v, n) for v in vols])


def test_correlaciones() -> None:
    rng = np.random.default_rng(2)
    a = rng.normal(0, 0.01, 2000)
    r = np.column_stack([a, a + rng.normal(0, 0.002, 2000), rng.normal(0, 0.01, 2000)])
    c = pf.correlaciones(r)
    assert c["pearson"][0, 1] > 0.95 and abs(c["pearson"][0, 2]) < 0.1
    assert c["spearman"][0, 1] > 0.95
    assert pf.redundantes(c["pearson"]) == [(0, 1, pytest.approx(c["pearson"][0, 1]))]


def test_contribucion_al_riesgo() -> None:
    """Independientes, con volatilidades 1 y 2 y pesos iguales: las partes son 1/5 y 4/5."""
    r = _independientes(200_000, (0.01, 0.02))
    c = pf.contribucion_riesgo(r, np.array([0.5, 0.5]))
    np.testing.assert_allclose(c["parte"], [0.2, 0.8], atol=0.01)
    assert float(np.sum(c["parte"])) == pytest.approx(1.0)


def test_pesos_paridad_y_minima_varianza() -> None:
    """Independientes: la paridad de riesgo va con 1/σ (2/3 y 1/3) y la mínima varianza con 1/σ²
    (4/5 y 1/5)."""
    r = _independientes(200_000, (0.01, 0.02))
    np.testing.assert_allclose(pf.pesos(r, "paridad_riesgo"), [2 / 3, 1 / 3], atol=0.01)
    np.testing.assert_allclose(pf.pesos(r, "minima_varianza"), [0.8, 0.2], atol=0.01)
    np.testing.assert_allclose(pf.pesos(r, "iguales"), [0.5, 0.5])


def test_walk_forward_de_los_pesos_sin_mirar_el_futuro() -> None:
    r = _independientes(1200, (0.01, 0.02, 0.015))
    entero = pf.walk_forward_pesos(r, "minima_varianza", entrenamiento=252, prueba=63)
    corto = pf.walk_forward_pesos(r[:900], "minima_varianza", entrenamiento=252, prueba=63)
    for a, b in zip(corto.tramos[:-1], entero.tramos, strict=False):
        assert a.pesos == b.pesos and a.desde == b.desde
    assert set(entero.optimizado) == {"retorno", "retorno_anual", "volatilidad", "sharpe", "max_dd"}


def test_el_montecarlo_conserva_la_correlacion() -> None:
    """Dos estrategias opuestas a partes iguales se anulan cada día: remuestrear días enteros da
    un conjunto plano. Remuestrear cada una por su lado no lo daría."""
    rng = np.random.default_rng(4)
    a = rng.normal(0, 0.01, 1000)
    mc = pf.montecarlo(np.column_stack([a, -a]), np.array([0.5, 0.5]), simulaciones=500)
    assert all(abs(v) < 1e-12 for v in mc.retorno.values()) and mc.p_perdida == 0.0
    mc2 = pf.montecarlo(np.column_stack([a, a]), np.array([0.5, 0.5]), simulaciones=500)
    assert mc2.retorno["p95"] - mc2.retorno["p5"] > 0.1


def test_drawdowns_y_episodios() -> None:
    r = np.zeros((10, 2))
    r[2:5, 0] = -0.02  # la primera cae del día 2 al 4
    r[3:6, 1] = -0.01  # la segunda del 3 al 5
    r[6:, :] = 0.05
    c = pf.coincidencia_drawdowns(r, umbral=0.005)
    assert 0 < c[0, 1] < 1
    ep = pf.peores_episodios(r, np.array([0.5, 0.5]), n=1)[0]
    assert ep.profundidad < 0 and ep.aportes[0] < ep.aportes[1] < 0


def test_deja_uno_fuera_y_riesgo_repartido() -> None:
    r = _independientes(500, (0.01, 0.02, 0.015))
    loo = pf.deja_uno_fuera(r, "iguales")
    assert len(loo) == 3 and all("sharpe" in m for m in loo)
    assert pf.repartir_riesgo(3.0, np.array([0.5, 0.25, 0.25])) == [1.5, 0.75, 0.75]


def test_los_pesos_no_dependen_de_la_escala() -> None:
    """Revisión: con varianzas diarias diminutas el optimizador se paraba en 1/N."""
    r = _independientes(50_000, (0.001, 0.002, 0.004))
    w = pf.pesos(r * 0.01, "paridad_riesgo")
    np.testing.assert_allclose(w, pf.pesos(r, "paridad_riesgo"), atol=0.01)
    assert w[0] > w[1] > w[2]
