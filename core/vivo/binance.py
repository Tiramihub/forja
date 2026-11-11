"""Klines en vivo de la API pública de datos de mercado de Binance, sin cuenta ni clave
(plan de la fase 7, §5): `data-api.binance.vision/api/v3/klines`, el espejo público de solo
datos de mercado.

Se piden de 1000 en 1000 desde la última barra que se tiene. La kline que aún no ha cerrado
(`close_time` posterior a ahora) nunca entra. Binance no da ask ni spread: el papel usa el spread
fijo de la ficha, como un backtest con estos datos (docs/datos.md).
"""

import json
import urllib.request
from collections.abc import Callable
from typing import Any

import numpy as np
import pyarrow as pa

from core.data.formato import a_canonico

URL = "https://data-api.binance.vision/api/v3/klines"
INTERVALOS = {"M1": "1m", "M5": "5m", "M15": "15m", "M30": "30m", "H1": "1h", "H4": "4h",
              "D1": "1d"}  # fmt: skip
POR_PETICION = 1000


class ErrorBinance(RuntimeError):
    pass


def _pedir(url: str, abrir: Callable[..., Any]) -> list[list[Any]]:
    pet = urllib.request.Request(url, headers={"User-Agent": "forja"})
    try:
        with abrir(pet, timeout=20) as r:
            datos = json.loads(r.read().decode())
    except Exception as e:  # red caída, 429, 5xx: lo dice quien llama y reintenta en la próxima
        raise ErrorBinance(f"Binance no respondió: {e}") from e
    if not isinstance(datos, list):
        raise ErrorBinance(f"Binance respondió algo inesperado: {str(datos)[:200]}")
    return datos


def klines(
    simbolo: str,
    tf: str,
    desde_ms: int,
    ahora_ms: int,
    *,
    abrir: Callable[..., Any] = urllib.request.urlopen,
    maximo: int = 200,
) -> Any:
    """Las barras cerradas de `simbolo` en `tf` desde `desde_ms` (incluida) hasta `ahora_ms`,
    en el formato canónico del almacén (bid = el precio de Binance)."""
    filas: list[list[Any]] = []
    inicio = desde_ms
    for _ in range(maximo):
        url = (f"{URL}?symbol={simbolo.upper()}&interval={INTERVALOS[tf]}&startTime={inicio}"
               f"&limit={POR_PETICION}")  # fmt: skip
        lote = _pedir(url, abrir)
        cerradas = [k for k in lote if int(k[6]) < ahora_ms]
        filas += cerradas
        if len(lote) < POR_PETICION or len(cerradas) < len(lote):
            break
        inicio = int(lote[-1][0]) + 1
    if not filas:
        columnas = ("open", "high", "low", "close", "tick_volume")
        vacia = {"ts": pa.array([], pa.int64())} | {c: pa.array([], pa.float64()) for c in columnas}
        return a_canonico(pa.table(vacia))
    a = np.array([[float(x) for x in k[1:6]] for k in filas])
    ts = np.array([int(k[0]) for k in filas], np.int64) * 10**6
    return a_canonico(pa.table({
        "ts": pa.array(ts, pa.int64()),
        "open": pa.array(a[:, 0]), "high": pa.array(a[:, 1]), "low": pa.array(a[:, 2]),
        "close": pa.array(a[:, 3]), "tick_volume": pa.array(a[:, 4]),
    }))  # fmt: skip
