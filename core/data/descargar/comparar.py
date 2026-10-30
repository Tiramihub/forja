"""Comparación barra a barra de lo descargado con un dataset del almacén (docs/datos.md).

La usan la prueba con red y `scripts/comparar_descarga.py` para comprobar que el
descargador de Dukascopy da las mismas barras que los CSV del vault: mismos precios bid y
ask, mismo divisor. Una discrepancia no es un error de redondeo: es un divisor, una hora o
un lado mal puestos, y obliga a parar.
"""

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import polars as pl

COLUMNAS_PRECIO = ("open", "high", "low", "close", "ask_open", "ask_high", "ask_low", "ask_close")
NS_MINUTO = 60 * 10**9


def a_marco(tabla: Any) -> pl.DataFrame:
    return pl.from_arrow(tabla)  # type: ignore[return-value]


def remuestrear_utc(m1: pl.DataFrame, minutos: int) -> pl.DataFrame:
    """M1 -> M`minutos` con cubos alineados al reloj UTC. Una barra agregada es nula en ask
    si falta el ask de alguna de sus barras M1 (como en `core/data/remuestreo.py`)."""
    paso = minutos * NS_MINUTO
    d = m1.sort("ts").with_columns(((pl.col("ts") // paso) * paso).alias("cubo"))
    agregadas = d.group_by("cubo", maintain_order=True).agg(
        pl.col("open").first(),
        pl.col("high").max(),
        pl.col("low").min(),
        pl.col("close").last(),
        pl.col("ask_open").first(),
        pl.col("ask_high").max(),
        pl.col("ask_low").min(),
        pl.col("ask_close").last(),
        pl.col("ask_open").null_count().alias("_sin_ask"),
        pl.col("tick_volume").sum(),
    )
    ask = ("ask_open", "ask_high", "ask_low", "ask_close")
    agregadas = agregadas.with_columns(
        *(pl.when(pl.col("_sin_ask") > 0).then(None).otherwise(pl.col(c)).alias(c) for c in ask)
    )
    return agregadas.rename({"cubo": "ts"}).drop("_sin_ask")


@dataclass
class Comparacion:
    simbolo: str
    comunes: int
    solo_descargadas: int
    solo_referencia: int
    por_columna: dict[str, dict[str, float]] = field(default_factory=dict)

    @property
    def peor_diferencia_puntos(self) -> float:
        return max((v["maximo_puntos"] for v in self.por_columna.values()), default=0.0)

    @property
    def pct_iguales(self) -> float:
        """% mínimo de barras iguales (a media décima de punto) entre las ocho columnas."""
        return min((v["pct_iguales"] for v in self.por_columna.values()), default=100.0)


def comparar_barras(
    descargadas: pl.DataFrame, referencia: pl.DataFrame, *, simbolo: str, punto: float
) -> Comparacion:
    """Une por `ts` y mide, columna a columna, la diferencia en puntos del instrumento."""
    j = descargadas.join(referencia, on="ts", how="inner", suffix="_ref")
    resultado = Comparacion(
        simbolo,
        j.height,
        descargadas.height - j.height,
        referencia.height - j.height,
    )
    for c in COLUMNAS_PRECIO:
        ambos = j.filter(pl.col(c).is_not_null() & pl.col(f"{c}_ref").is_not_null())
        if ambos.height == 0:
            continue
        dif = np.abs(ambos[c].to_numpy() - ambos[f"{c}_ref"].to_numpy()) / punto
        resultado.por_columna[c] = {
            "barras": float(ambos.height),
            "pct_iguales": float(100.0 * np.mean(dif < 0.5)),
            "maximo_puntos": float(dif.max()),
            "p99_puntos": float(np.percentile(dif, 99)),
        }
    return resultado
