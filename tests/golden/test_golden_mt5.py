"""Prueba golden de los 15 indicadores contra MetaTrader 5 (§14: error relativo < 1e-6).

Los valores de MT5 salen de `scripts/golden_mt5.py`. Ese script carga las mismas velas
(XAUUSD H1 2023-2024) en un símbolo personalizado y vuelca los indicadores nativos.
"""

import gzip
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest

from core.indicators import medias, osciladores, tendencia, volatilidad

DATOS = Path(__file__).parent / "datos"
# MT5 marca los valores vacíos con EMPTY_VALUE (DBL_MAX) o con 0 al principio.
VACIO_MT5 = 1e300
TOLERANCIA = 1e-6
# Barras iniciales que no se comparan: el calentamiento más largo (TEMA 20 = 57 barras) con
# margen. Ninguna fórmula depende de una semilla distinta, así que basta con eso.
CALENTAMIENTO = 100


def _cargar() -> tuple[dict[str, np.ndarray], dict[str, np.ndarray]]:
    v = np.loadtxt(DATOS / "golden_velas.csv.gz", delimiter=",")
    velas = {"ts": v[:, 0], "o": v[:, 1], "h": v[:, 2], "l": v[:, 3], "c": v[:, 4]}
    with gzip.open(DATOS / "golden_valores.csv.gz", "rt", encoding="ascii") as f:
        cabecera = f.readline().strip().split(",")
    datos = np.loadtxt(DATOS / "golden_valores.csv.gz", delimiter=",", skiprows=1)
    mt5 = {nombre: datos[:, k] for k, nombre in enumerate(cabecera)}
    assert np.array_equal(mt5["unix_s"], velas["ts"])
    return velas, mt5


if not (DATOS / "golden_valores.csv.gz").exists():
    pytest.skip("faltan los golden de MT5 (scripts/golden_mt5.py)", allow_module_level=True)

VELAS, MT5 = _cargar()
V = VELAS

CASOS: dict[str, Callable[[], np.ndarray]] = {
    "sma_20": lambda: medias.sma(V["c"], 20),
    "ema_20": lambda: medias.ema(V["c"], 20),
    "ema_50": lambda: medias.ema(V["c"], 50),
    "smma_20": lambda: medias.smma(V["c"], 20),
    "lwma_20": lambda: medias.lwma(V["c"], 20),
    "dema_20": lambda: medias.dema(V["c"], 20),
    "tema_20": lambda: medias.tema(V["c"], 20),
    "rsi_14": lambda: osciladores.rsi(V["c"], 14),
    "rsi_7": lambda: osciladores.rsi(V["c"], 7),
    "macd_linea": lambda: osciladores.macd(V["c"], 12, 26, 9)[0],
    "macd_senal": lambda: osciladores.macd(V["c"], 12, 26, 9)[1],
    "estocastico_k": lambda: osciladores.estocastico(V["h"], V["l"], V["c"], 5, 3, 3)[0],
    "estocastico_d": lambda: osciladores.estocastico(V["h"], V["l"], V["c"], 5, 3, 3)[1],
    "cci_14": lambda: osciladores.cci(V["h"], V["l"], V["c"], 14),
    "atr_14": lambda: volatilidad.atr(V["h"], V["l"], V["c"], 14),
    "bollinger_superior": lambda: volatilidad.bollinger(V["c"], 20, 2.0)[0],
    "bollinger_media": lambda: volatilidad.bollinger(V["c"], 20, 2.0)[1],
    "bollinger_inferior": lambda: volatilidad.bollinger(V["c"], 20, 2.0)[2],
    "adx_mas_di": lambda: tendencia.adx(V["h"], V["l"], V["c"], 14)[0],
    "adx_menos_di": lambda: tendencia.adx(V["h"], V["l"], V["c"], 14)[1],
    "adx_adx": lambda: tendencia.adx(V["h"], V["l"], V["c"], 14)[2],
    "sar_002_02": lambda: tendencia.sar(V["h"], V["l"], 0.02, 0.2),
    "desviacion_20": lambda: volatilidad.desviacion(V["c"], 20),
}


def test_todos_los_indicadores_tienen_golden() -> None:
    assert set(CASOS) == set(MT5) - {"unix_s"}


@pytest.mark.parametrize("nombre", sorted(CASOS))
def test_golden(nombre: str) -> None:
    nuestro = CASOS[nombre]()
    suyo = MT5[nombre]
    assert nuestro.shape == suyo.shape
    sel = np.arange(len(suyo)) >= CALENTAMIENTO
    sel &= np.abs(suyo) < VACIO_MT5
    # La última barra del SAR: MT5 aún no ha revisado su giro (ver core/indicators/tendencia).
    if nombre.startswith("sar"):
        sel[-1] = False
    a, b = nuestro[sel], suyo[sel]
    assert np.isfinite(a).all(), f"{nombre}: NaN donde MT5 tiene valor"
    error = np.abs(a - b) / np.maximum(np.abs(b), 1.0)
    peor = int(np.argmax(error))
    assert error.max() < TOLERANCIA, (
        f"{nombre}: error relativo {error.max():.3e} en la barra {np.flatnonzero(sel)[peor]} "
        f"(Forja {a[peor]!r}, MT5 {b[peor]!r})"
    )
