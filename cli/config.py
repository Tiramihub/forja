"""Rutas configurables del CLI (variables de entorno, ver `.env.example`)."""

import os
from pathlib import Path

RAIZ_DUKASCOPY_POR_DEFECTO = Path(r"D:\Cerebro\Claude\backtest")


def raiz_almacen() -> Path:
    return Path(os.environ.get("FORJA_DATA_STORE") or Path.cwd() / "data_store")


def raiz_dukascopy() -> Path:
    return Path(os.environ.get("FORJA_DUKASCOPY") or RAIZ_DUKASCOPY_POR_DEFECTO)
