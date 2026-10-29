"""Lookahead de los indicadores (§14): con los datos cortados en t, todo hasta t sale
idéntico, bit a bit, a lo calculado con los datos completos."""

from collections.abc import Callable

import numpy as np
import pytest

from core.indicators import medias, osciladores, tendencia, volatilidad

N = 600
CORTES = (30, 61, 150, 333, 599)


def _serie() -> dict[str, np.ndarray]:
    rng = np.random.Generator(np.random.PCG64(20261028))
    c = 1800 + np.cumsum(rng.normal(0, 2, N))
    o = np.r_[c[0], c[:-1]]
    rango = np.abs(rng.normal(0, 1.5, N))
    return {"o": o, "h": np.maximum(o, c) + rango, "l": np.minimum(o, c) - rango, "c": c}


S = _serie()

Fn = Callable[[dict[str, np.ndarray]], np.ndarray | tuple[np.ndarray, ...]]
CASOS: dict[str, Fn] = {
    "sma": lambda s: medias.sma(s["c"], 20),
    "ema": lambda s: medias.ema(s["c"], 20),
    "smma": lambda s: medias.smma(s["c"], 20),
    "lwma": lambda s: medias.lwma(s["c"], 20),
    "dema": lambda s: medias.dema(s["c"], 20),
    "tema": lambda s: medias.tema(s["c"], 20),
    "rsi": lambda s: osciladores.rsi(s["c"], 14),
    "macd": lambda s: osciladores.macd(s["c"], 12, 26, 9),
    "estocastico": lambda s: osciladores.estocastico(s["h"], s["l"], s["c"], 5, 3, 3),
    "cci": lambda s: osciladores.cci(s["h"], s["l"], s["c"], 14),
    "atr": lambda s: volatilidad.atr(s["h"], s["l"], s["c"], 14),
    "bollinger": lambda s: volatilidad.bollinger(s["c"], 20, 2.0),
    "desviacion": lambda s: volatilidad.desviacion(s["c"], 20),
    "adx": lambda s: tendencia.adx(s["h"], s["l"], s["c"], 14),
    "sar": lambda s: tendencia.sar(s["h"], s["l"], 0.02, 0.2),
}


def _tupla(x: np.ndarray | tuple[np.ndarray, ...]) -> tuple[np.ndarray, ...]:
    return x if isinstance(x, tuple) else (x,)


@pytest.mark.parametrize("nombre", sorted(CASOS))
def test_lookahead_indicador(nombre: str) -> None:
    completo = _tupla(CASOS[nombre](S))
    for t in CORTES:
        cortado = _tupla(CASOS[nombre]({k: v[: t + 1] for k, v in S.items()}))
        for a, b in zip(cortado, completo, strict=True):
            np.testing.assert_array_equal(a, b[: t + 1], err_msg=f"{nombre}, corte en {t}")
