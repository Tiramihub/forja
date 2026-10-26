"""Formato canónico de las barras (docs/datos.md): esquema Arrow fijo, validación y hash.

El hash del contenido no lee el fichero Parquet, porque dos escrituras idénticas pueden dar
bytes distintos (metadatos, compresión). Hashea las columnas en el orden del esquema, fila
a fila y en binario little-endian.
"""

import hashlib
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

VERSION_FORMATO = 1

TIMEFRAMES = ("M1", "M5", "M15", "M30", "H1", "H4", "D1")
Timeframe = Literal["M1", "M5", "M15", "M30", "H1", "H4", "D1"]

ESQUEMA = pa.schema(
    [
        pa.field("ts", pa.int64(), nullable=False),  # ns UTC, apertura de la barra
        pa.field("open", pa.float64(), nullable=False),  # bid
        pa.field("high", pa.float64(), nullable=False),
        pa.field("low", pa.float64(), nullable=False),
        pa.field("close", pa.float64(), nullable=False),
        pa.field("ask_open", pa.float64(), nullable=True),  # cuando la fuente da ask
        pa.field("ask_high", pa.float64(), nullable=True),
        pa.field("ask_low", pa.float64(), nullable=True),
        pa.field("ask_close", pa.float64(), nullable=True),
        pa.field("tick_volume", pa.float64(), nullable=False),
        pa.field("spread", pa.int32(), nullable=True),  # puntos, cuando no hay ask
    ]
)
COLUMNAS_ASK = ("ask_open", "ask_high", "ask_low", "ask_close")

# Rango plausible de `ts` en ns. Detecta segundos o microsegundos guardados como int64:
# un ts de 2026 en microsegundos, leído como ns, cae en enero de 1970.
TS_MIN_NS = int(datetime(1971, 1, 1, tzinfo=UTC).timestamp()) * 10**9
TS_MAX_NS = int(datetime(2100, 1, 1, tzinfo=UTC).timestamp()) * 10**9

_DTYPE_NUMPY = {pa.int64(): "<i8", pa.float64(): "<f8", pa.int32(): "<i4"}
_PREFIJO_HASH = b"forja-dataset-v1\n"


class ErrorFormato(ValueError):
    pass


def _ts(columna: Any) -> Any:
    tipo = columna.type
    if pa.types.is_timestamp(tipo):
        if tipo.unit != "ns" or tipo.tz not in ("UTC", "+00:00"):
            raise ErrorFormato(f"columna ts: {tipo}; se esperaba int64 en ns UTC")
        return columna.cast(pa.int64())
    if tipo != pa.int64():
        raise ErrorFormato(f"columna ts: tipo {tipo}; se esperaba int64 en ns UTC")
    return columna


def a_canonico(tabla: Any) -> Any:
    """Valida una tabla y la devuelve con el esquema canónico exacto.

    Las columnas opcionales que faltan se rellenan con nulos. Lanza `ErrorFormato` si algo
    no cuadra: columnas desconocidas, tipos distintos, nulos o valores no finitos en
    columnas obligatorias, `ts` fuera de ns UTC, desordenado o duplicado, o ask a medias.
    """
    nombres = list(tabla.column_names)
    desconocidas = [n for n in nombres if n not in ESQUEMA.names]
    if desconocidas:
        raise ErrorFormato(f"columnas desconocidas: {', '.join(desconocidas)}")
    if len(set(nombres)) != len(nombres):
        raise ErrorFormato("columnas repetidas")
    n = tabla.num_rows
    columnas = []
    for campo in ESQUEMA:
        if campo.name not in nombres:
            if not campo.nullable:
                raise ErrorFormato(f"falta la columna obligatoria {campo.name}")
            columnas.append(pa.nulls(n, campo.type))
            continue
        col = tabla.column(campo.name)
        if campo.name == "ts":
            col = _ts(col)
        elif col.type == pa.null() and campo.nullable:
            col = col.cast(campo.type)
        elif col.type != campo.type:
            raise ErrorFormato(f"columna {campo.name}: tipo {col.type}; se esperaba {campo.type}")
        if not campo.nullable and col.null_count:
            raise ErrorFormato(f"columna {campo.name}: tiene {col.null_count} nulos")
        if pa.types.is_floating(campo.type) and pc.any(pc.invert(pc.is_finite(col))).as_py():
            raise ErrorFormato(f"columna {campo.name}: tiene valores no finitos (NaN o inf)")
        columnas.append(col.combine_chunks())
    t = pa.Table.from_arrays(columnas, schema=ESQUEMA)

    ts = t.column("ts").to_numpy()
    if n:
        if ts.min() < TS_MIN_NS or ts.max() >= TS_MAX_NS:
            raise ErrorFormato(
                "columna ts fuera de rango (1971-2100): ¿segundos o microsegundos en vez de ns?"
            )
        if n > 1 and not bool(np.all(np.diff(ts) > 0)):
            raise ErrorFormato("columna ts no está ordenada de forma estricta (o hay duplicados)")
    validez = [t.column(c).is_valid().to_numpy(zero_copy_only=False) for c in COLUMNAS_ASK]
    if any(not np.array_equal(validez[0], v) for v in validez[1:]):
        raise ErrorFormato(
            f"columnas {', '.join(COLUMNAS_ASK)}: en cada barra vienen las cuatro o ninguna"
        )
    return t


def _bytes_filas(tabla: Any) -> bytes:
    """Filas en binario little-endian, columnas en el orden del esquema.

    Cada columna anulable va precedida de un byte de validez (1 = hay valor) y sus nulos
    se escriben como 0.
    """
    campos: list[tuple[str, str]] = []
    valores: list[Any] = []
    for campo in ESQUEMA:
        col = tabla.column(campo.name)
        if campo.nullable:
            campos.append((f"{campo.name}__valido", "u1"))
            valores.append(col.is_valid().to_numpy(zero_copy_only=False).astype("u1"))
            col = pc.fill_null(col, pa.scalar(0, campo.type))
        dtype = _DTYPE_NUMPY[campo.type]
        campos.append((campo.name, dtype))
        valores.append(col.to_numpy().astype(dtype))
    filas = np.empty(tabla.num_rows, dtype=np.dtype(campos))  # empaquetado, sin relleno
    for (nombre, _), v in zip(campos, valores, strict=True):
        filas[nombre] = v
    return filas.tobytes()


def hash_contenido(particiones: Mapping[tuple[str, str], Any]) -> str:
    """Sha256 del contenido de un dataset: sus (símbolo, timeframe) en orden, cada uno con
    una cabecera (símbolo, timeframe, número de filas) seguida de sus filas."""
    h = hashlib.sha256(_PREFIJO_HASH)
    for simbolo, tf in sorted(particiones):
        t = a_canonico(particiones[(simbolo, tf)])
        h.update(f"{simbolo}\x1f{tf}\x1f{t.num_rows}\n".encode())
        h.update(_bytes_filas(t))
    return h.hexdigest()


def escribir_parquet(tabla: Any, ruta: Path, *, compresion: str = "zstd") -> None:
    pq.write_table(a_canonico(tabla), ruta, compression=compresion)


def leer_parquet(ruta: Path) -> Any:
    return a_canonico(pq.read_table(ruta))


def ts_a_iso(ts_ns: int) -> str:
    """ns UTC -> '2024-12-31T22:00:00Z' (con fracción de segundo solo si la hay)."""
    s, ns = divmod(ts_ns, 10**9)
    base = datetime.fromtimestamp(s, tz=UTC).strftime("%Y-%m-%dT%H:%M:%S")
    return f"{base}.{ns:09d}Z" if ns else f"{base}Z"
