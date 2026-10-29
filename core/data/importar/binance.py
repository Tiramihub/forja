"""Importador de los klines de los ficheros públicos de Binance (data.binance.vision).

Cada fichero (CSV, o ZIP con un CSV dentro) es un mes de velas de un par y un intervalo:
open_time, open, high, low, close, volume, close_time, quote_volume, trades, ... La hora de
apertura viene en milisegundos (en microsegundos desde 2025); se detecta por su tamaño.

Binance no da ask ni spread en los klines: el motor necesitará un spread fijo en puntos
(`spread_puntos`) para estos datos, y el reporte lo dirá.
"""

import io
import zipfile
from pathlib import Path

import numpy as np
import polars as pl
import pyarrow as pa

from core.data.formato import a_canonico
from core.data.importar import Importado, sha256_fichero

COLUMNAS = ["open_time", "open", "high", "low", "close", "volume", "close_time",
            "quote_volume", "trades", "taker_base", "taker_quote", "ignorar"]  # fmt: skip


def _leer(ruta: Path) -> pl.DataFrame:
    if ruta.suffix.lower() == ".zip":
        with zipfile.ZipFile(ruta) as z:
            nombre = next(n for n in z.namelist() if n.endswith(".csv"))
            contenido = z.read(nombre)
    else:
        contenido = ruta.read_bytes()
    primera = contenido.split(b"\n", 1)[0]
    cabecera = not primera[:1].isdigit()
    df = pl.read_csv(io.BytesIO(contenido), has_header=cabecera, new_columns=COLUMNAS)
    return df.select(
        pl.col("open_time").cast(pl.Int64),
        *(pl.col(c).cast(pl.Float64) for c in COLUMNAS[1:6]),
    )


def a_ns(t: np.ndarray) -> np.ndarray:
    """ms o µs desde 1970 -> ns."""
    t = np.asarray(t, np.int64)
    microsegundos = t > 10**14
    resultado: np.ndarray = np.where(microsegundos, t * 1000, t * 10**6)
    return resultado


def importar(ficheros: list[Path]) -> Importado:
    if not ficheros:
        raise FileNotFoundError("no hay ficheros de Binance que importar")
    trozos = [_leer(Path(f)) for f in sorted(ficheros)]
    df = pl.concat(trozos).unique(subset="open_time", keep="first").sort("open_time")
    ts = a_ns(df["open_time"].to_numpy())
    tabla = pa.table(
        {
            "ts": pa.array(ts, pa.int64()),
            **{
                c: pa.array(df[c].to_numpy().astype(np.float64))
                for c in ("open", "high", "low", "close")
            },
            "tick_volume": pa.array(df["volume"].to_numpy().astype(np.float64)),
        }
    )
    origen = [(str(f), sha256_fichero(Path(f))) for f in sorted(ficheros)]
    informe = {"fuente": "binance", "ficheros": len(origen), "barras": int(df.height)}
    return Importado(a_canonico(tabla), origen, informe)
