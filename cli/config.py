"""Rutas configurables del CLI (variables de entorno, ver `.env.example`)."""

import os
from pathlib import Path

RAIZ_DUKASCOPY_POR_DEFECTO = Path(r"D:\Cerebro\Claude\backtest")


def raiz_almacen() -> Path:
    return Path(os.environ.get("FORJA_DATA_STORE") or Path.cwd() / "data_store")


def raiz_dukascopy() -> Path:
    return Path(os.environ.get("FORJA_DUKASCOPY") or RAIZ_DUKASCOPY_POR_DEFECTO)


def aplicar_ajustes() -> str | None:
    """Pone en el entorno la ruta de MT5 de `ajustes.json` del almacén, si `FORJA_MT5` no está
    ya puesta (la variable manda). Devuelve el error si el fichero no es válido."""
    from core import ajustes

    if os.environ.get(ajustes.VARIABLE_MT5):
        return None
    try:
        ruta, origen = ajustes.ruta_mt5(raiz_almacen())
    except ajustes.ErrorAjustes as e:
        return str(e)
    if origen == "ajustes":
        os.environ[ajustes.VARIABLE_MT5] = str(ruta)
    return None
