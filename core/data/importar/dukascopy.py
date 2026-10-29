"""Importador de los CSV de Dukascopy del vault (`SIMBOLO_<periodo>_bid.csv` y `_ask.csv`).

Formato: `timestamp,open,high,low,close,volume` con la hora en UTC (`+00:00`). El vault
solo se lee (ADR-0008). Las barras de relleno de Dukascopy (planas y con volumen 0) se
eliminan y se cuentan: lo que falta se registra, no se inventa (§4).
"""

import re
from datetime import datetime
from pathlib import Path

import numpy as np
import polars as pl
import pyarrow as pa

from core.data.formato import a_canonico
from core.data.importar import Importado, sha256_fichero

_PRECIOS = ("open", "high", "low", "close")

# Carpetas del vault (ADR-0008) y el timeframe de cada una.
CARPETAS = {"data_m15": "M15", "data_m15_otros": "M15", "data_idx": "M1"}


def localizar(raiz: Path, simbolo: str) -> tuple[Path, str]:
    """Carpeta del vault donde están los CSV del símbolo y su timeframe."""
    for nombre, tf in CARPETAS.items():
        carpeta = Path(raiz) / nombre
        if carpeta.is_dir() and ficheros(carpeta, simbolo):
            return carpeta, tf
    raise FileNotFoundError(f"no hay CSV de {simbolo} en {raiz}")


def ficheros(carpeta: Path, simbolo: str) -> list[tuple[Path, Path | None]]:
    """Pares (bid, ask) del símbolo, ordenados por periodo."""
    patron = re.compile(rf"^{re.escape(simbolo)}_(\d{{4}}(?:-\d{{2}})?)_bid\.csv$")
    pares = []
    for bid in carpeta.iterdir():
        m = patron.match(bid.name)
        if m:
            ask = bid.with_name(bid.name[: -len("_bid.csv")] + "_ask.csv")
            pares.append((m.group(1), bid, ask if ask.exists() else None))
    return [(b, a) for _, b, a in sorted(pares)]


def leer(ruta: Path) -> pl.DataFrame:
    df = pl.read_csv(ruta, schema_overrides={"timestamp": pl.String})
    if df.height == 0:
        return pl.DataFrame(
            schema={"ts": pl.Int64, **dict.fromkeys((*_PRECIOS, "volume"), pl.Float64)}
        )
    ts = df["timestamp"].str.to_datetime("%Y-%m-%d %H:%M:%S%z", time_unit="ns")
    return df.select(
        ts.dt.convert_time_zone("UTC").cast(pl.Int64).alias("ts"),
        *(pl.col(c).cast(pl.Float64) for c in (*_PRECIOS, "volume")),
    )


def _juntar(trozos: list[pl.DataFrame]) -> tuple[pl.DataFrame, int]:
    """Concatena, ordena y quita duplicados idénticos. Falla si se repite un ts con datos
    distintos."""
    df = pl.concat(trozos).sort("ts")
    unicos = df.unique(maintain_order=True)
    if unicos["ts"].n_unique() != unicos.height:
        raise ValueError("hay barras con el mismo ts y datos distintos")
    return unicos, df.height - unicos.height


def importar(
    carpeta: Path,
    simbolo: str,
    *,
    desde: datetime | None = None,
    hasta: datetime | None = None,
) -> Importado:
    pares = ficheros(Path(carpeta), simbolo)
    if not pares:
        raise FileNotFoundError(f"no hay ficheros de {simbolo} en {carpeta}")
    origen = []
    bids, asks = [], []
    for bid, ask in pares:
        origen.append((str(bid), sha256_fichero(bid)))
        bids.append(leer(bid))
        if ask is not None:
            origen.append((str(ask), sha256_fichero(ask)))
            asks.append(leer(ask))
    b, dup_b = _juntar(bids)
    if asks:
        a, _ = _juntar(asks)
        a = a.select("ts", *(pl.col(c).alias(f"ask_{c}") for c in _PRECIOS))
        b = b.join(a, on="ts", how="left")
    else:
        b = b.with_columns(*(pl.lit(None, pl.Float64).alias(f"ask_{c}") for c in _PRECIOS))
    if desde is not None:
        b = b.filter(pl.col("ts") >= int(desde.timestamp() * 10**9))
    if hasta is not None:
        b = b.filter(pl.col("ts") < int(hasta.timestamp() * 10**9))

    plana = (pl.col("open") == pl.col("high")) & (pl.col("high") == pl.col("low"))
    plana = plana & (pl.col("low") == pl.col("close")) & (pl.col("volume") == 0)
    n_relleno = int(b.select(plana.sum()).item())
    b = b.filter(~plana)
    sin_ask = int(b["ask_open"].null_count())

    tabla = pa.table(
        {
            "ts": pa.array(b["ts"].to_numpy(), pa.int64()),
            **{c: pa.array(b[c].to_numpy(), pa.float64()) for c in _PRECIOS},
            **{f"ask_{c}": pa.array(b[f"ask_{c}"].to_list(), pa.float64()) for c in _PRECIOS},
            "tick_volume": pa.array(b["volume"].to_numpy().astype(np.float64), pa.float64()),
        }
    )
    informe = {
        "fuente": "dukascopy",
        "ficheros": len(origen),
        "barras_relleno_eliminadas": n_relleno,
        "duplicados_eliminados": dup_b,
        "barras_sin_ask": sin_ask,
    }
    return Importado(a_canonico(tabla), origen, informe)
