"""Crea un almacén de prueba con un paseo aleatorio de XAUUSD en M15 (400 días) para probar la
interfaz sin tocar el almacén real.

    uv run python scripts/almacen_sintetico.py <carpeta>
    $env:FORJA_DATA_STORE = "<carpeta>"; uv run forja web

Es un paseo aleatorio: cualquier estrategia debería salir rechazada en él.
"""

import sys
from pathlib import Path

import numpy as np
import pyarrow as pa

from core.data.almacen import Almacen

T0 = 1_704_067_200 * 10**9  # 2024-01-01 00:00 UTC
M15 = 15 * 60 * 10**9


def tabla(dias: int = 400, semilla: int = 9) -> pa.Table:
    """El paseo aleatorio, sin pausas de fin de semana, con bid y ask."""
    n = 96 * dias
    rng = np.random.Generator(np.random.PCG64(semilla))
    c = 2000 + np.cumsum(rng.normal(0, 2.0, n))
    o = np.r_[c[0], c[:-1]]
    r = np.abs(rng.normal(0, 1.0, n))
    h, lo = np.maximum(o, c) + r, np.minimum(o, c) - r
    return pa.table(
        {
            "ts": T0 + np.arange(n) * M15,
            "open": o, "high": h, "low": lo, "close": c,
            "ask_open": o + 0.3, "ask_high": h + 0.3, "ask_low": lo + 0.3, "ask_close": c + 0.3,
            "tick_volume": np.ones(n),
        }
    )  # fmt: skip


def crear(carpeta: Path, dias: int = 400, semilla: int = 9) -> None:
    Almacen(carpeta).escribir({("XAUUSD", "M15"): tabla(dias, semilla)}, fuente="dukascopy")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("uso: uv run python scripts/almacen_sintetico.py <carpeta>")
    destino = Path(sys.argv[1])
    if destino.exists() and any(destino.iterdir()):
        sys.exit(f"{destino} ya existe y no está vacía")
    crear(destino)
    print(f"almacén sintético en {destino}")
