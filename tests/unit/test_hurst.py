"""Exponente de Hurst por R/S (core/metrics/hurst.py), contra valores de referencia."""

import math

import numpy as np
import pytest

from core.metrics.hurst import (
    MINIMO_DATOS,
    _rs,
    hurst_de_cierres,
    hurst_rs,
    perfil_hurst,
    rs_esperado,
    tamanos_bloque,
)


def ruido_gaussiano_fraccional(n: int, h: float, semilla: int) -> np.ndarray:
    """Incrementos de un movimiento browniano fraccional con exponente h (Davies-Harte, exacto)."""
    k = np.arange(n + 1)
    gamma = 0.5 * (np.abs(k + 1) ** (2 * h) - 2 * np.abs(k) ** (2 * h) + np.abs(k - 1) ** (2 * h))
    fila = np.r_[gamma, gamma[-2:0:-1]]
    lam = np.fft.fft(fila).real
    assert (lam >= -1e-9).all()
    rng = np.random.Generator(np.random.PCG64(semilla))
    m = len(fila)
    w = rng.normal(size=m) + 1j * rng.normal(size=m)
    x = np.fft.fft(np.sqrt(np.maximum(lam, 0) / m) * w)
    return x.real[:n]


def test_rs_de_un_bloque_a_mano() -> None:
    # [1, 2, 3, 4]: desviaciones −1,5 −0,5 0,5 1,5; acumuladas −1,5 −2 −1,5 0 → R = 2;
    # S = √1,25 (poblacional) → R/S = 2/√1,25.
    assert _rs(np.array([1.0, 2.0, 3.0, 4.0]), 4) == pytest.approx(2 / math.sqrt(1.25))
    # Dos bloques: la media de los dos (el segundo, el mismo con otra escala).
    x = np.array([1.0, 2.0, 3.0, 4.0, 10.0, 20.0, 30.0, 40.0])
    assert _rs(x, 4) == pytest.approx(2 / math.sqrt(1.25))


@pytest.mark.parametrize("n", [16, 64, 256])
def test_rs_esperado_cuadra_con_el_ruido_blanco(n: int) -> None:
    """Anis-Lloyd-Peters frente a una simulación: dentro de un 4 %."""
    rng = np.random.Generator(np.random.PCG64(n))
    b = rng.normal(size=(40_000 // n * 20, n))
    d = b - b.mean(axis=1, keepdims=True)
    a = np.cumsum(d, axis=1)
    simulado = float(np.mean((a.max(axis=1) - a.min(axis=1)) / b.std(axis=1)))
    assert rs_esperado(n) == pytest.approx(simulado, rel=0.04)
    assert rs_esperado(341) == pytest.approx(rs_esperado(340), rel=0.01)  # Stirling, sin salto


def test_ruido_blanco_da_medio() -> None:
    hs = [hurst_rs(np.random.default_rng(s).normal(size=4000)) for s in range(12)]
    assert np.mean([x.h for x in hs]) == pytest.approx(0.5, abs=0.04)
    # Sin corregir, el sesgo conocido de R/S.
    assert np.mean([x.h_sin_corregir for x in hs]) > 0.52


@pytest.mark.parametrize("h", [0.3, 0.7, 0.8])
def test_series_con_memoria_conocida(h: float) -> None:
    estimados = [hurst_rs(ruido_gaussiano_fraccional(8192, h, s)).h for s in range(6)]
    assert np.mean(estimados) == pytest.approx(h, abs=0.08)


def test_de_cierres_y_perfil() -> None:
    c = 100 * np.exp(np.cumsum(ruido_gaussiano_fraccional(4096, 0.8, 1) * 0.01))
    r = hurst_de_cierres(c)
    assert r.datos == 4095 and perfil_hurst(r.h) == "tendencia"
    assert perfil_hurst(0.3) == "reversion" and perfil_hurst(0.52) == "aleatorio"


def test_pocos_datos_o_sin_variacion() -> None:
    with pytest.raises(ValueError, match="al menos"):
        hurst_rs(np.ones(MINIMO_DATOS - 1))
    with pytest.raises(ValueError, match="variación"):
        hurst_rs(np.zeros(1000))
    assert tamanos_bloque(20) == []
    t = tamanos_bloque(4000)
    assert t[0] == 8 and t[-1] == 1000 and t == sorted(set(t))
