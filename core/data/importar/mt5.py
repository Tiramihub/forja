"""Importador del CSV de `mql/export_scripts/exportar_datos.mq5` (barras del bróker).

MT5 da la hora del servidor. Se pasa a UTC con la zona del servidor:
- `ny+7`: el servidor típico de MT5, NY + 7 h (el día cierra a las 17:00 NY; cambia de hora
  con EE. UU.);
- `eet`: hora de Europa del Este (Europe/Athens; cambia de hora con la UE);
- `fijo:<horas>`: un desfase constante respecto a UTC.

Las barras de MT5 son bid y traen `spread` en puntos; no traen ask.
"""

from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
import pyarrow as pa

from core.data.formato import a_canonico
from core.data.importar import Importado, sha256_fichero


def cabecera(ruta: Path) -> dict[str, str]:
    datos = {}
    with ruta.open(encoding="ascii", errors="replace") as f:
        for linea in f:
            if not linea.startswith("#"):
                break
            if "=" in linea:
                k, v = linea[1:].strip().split("=", 1)
                datos[k.strip()] = v.strip()
    return datos


def a_utc(servidor_s: np.ndarray, zona: str) -> np.ndarray:
    """Segundos de hora del servidor -> ns UTC."""
    local = pl.Series(np.asarray(servidor_s, np.int64) * 10**9).cast(pl.Datetime("ns"))
    if zona.startswith("fijo:"):
        horas = float(zona.split(":", 1)[1])
        utc: np.ndarray = local.cast(pl.Int64).to_numpy() - int(horas * 3600 * 10**9)
        return utc
    if zona == "ny+7":
        local = local.dt.offset_by("-7h")
        tz = "America/New_York"
    elif zona == "eet":
        tz = "Europe/Athens"
    else:
        raise ValueError(f"zona del servidor desconocida: {zona!r} (ny+7, eet o fijo:<horas>)")
    convertido = local.dt.replace_time_zone(tz, ambiguous="earliest", non_existent="null")
    if convertido.null_count():
        raise ValueError(f"hay horas que no existen en la zona {tz}: ¿zona del servidor errónea?")
    resultado: np.ndarray = convertido.dt.convert_time_zone("UTC").cast(pl.Int64).to_numpy()
    return resultado


def importar(ruta: Path, *, zona_servidor: str = "ny+7") -> Importado:
    ruta = Path(ruta)
    meta = cabecera(ruta)
    df = pl.read_csv(ruta, comment_prefix="#")
    ts = a_utc(df["time_servidor"].to_numpy(), zona_servidor)
    orden = np.argsort(ts, kind="stable")
    col: dict[str, Any] = {
        "ts": pa.array(ts[orden], pa.int64()),
        **{
            c: pa.array(df[c].to_numpy().astype(np.float64)[orden])
            for c in ("open", "high", "low", "close")
        },
        "tick_volume": pa.array(df["tick_volume"].to_numpy().astype(np.float64)[orden]),
        "spread": pa.array(df["spread"].to_numpy().astype(np.int32)[orden], pa.int32()),
    }
    informe = {
        "fuente": "mt5",
        "servidor": meta.get("servidor"),
        "zona_servidor": zona_servidor,
        "desfase_servidor_actual_s": meta.get("desfase_servidor_actual_s"),
        "barras": int(df.height),
    }
    return Importado(a_canonico(pa.table(col)), [(str(ruta), sha256_fichero(ruta))], informe)
