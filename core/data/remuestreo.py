"""Remuestreo de la serie base al timeframe de la estrategia (§4).

Las barras se alinean al reloj del bróker (H4 y D1, al día del bróker). Antes se quitan
las barras del fin de semana del bróker. Cada barra agregada guarda qué barras base la
forman (`i0`) y cuál es la primera tras su cierre (`i1`): una señal al cierre de la barra
j se ejecuta en la apertura de la barra base `i1[j]` (sin lookahead, §2).
"""

from dataclasses import dataclass
from typing import Any

import numpy as np
import pyarrow as pa

from core.data.formato import ESQUEMA, a_canonico
from core.data.tiempo import Calendario

TF_NS = {
    "M1": 60 * 10**9,
    "M5": 5 * 60 * 10**9,
    "M15": 15 * 60 * 10**9,
    "M30": 30 * 60 * 10**9,
    "H1": 3600 * 10**9,
    "H4": 4 * 3600 * 10**9,
    "D1": 86_400 * 10**9,
}


@dataclass
class Agregado:
    base: Any  # pa.Table: la serie base ya sin fin de semana
    tabla: Any  # pa.Table canónica en el timeframe pedido
    i0: np.ndarray  # índice base de la primera barra de cada barra agregada
    i1: np.ndarray  # índice base de la primera barra tras su cierre
    fin_de_semana_quitadas: int


def _reducir_valido(x: np.ndarray, st: np.ndarray, valido: np.ndarray) -> np.ndarray:
    """True si todas las barras del grupo son válidas."""
    return np.asarray(np.minimum.reduceat(valido.astype(np.int8), st) == 1)


def remuestrear(base: Any, tf_base: str, tf: str, calendario: Calendario) -> Agregado:
    paso_base, paso = TF_NS[tf_base], TF_NS[tf]
    if paso < paso_base:
        raise ValueError(f"{tf} es menor que el timeframe base {tf_base}")
    if paso % paso_base:
        raise ValueError(f"{tf} no es múltiplo de {tf_base}")
    base = a_canonico(base)
    ts_todo = base.column("ts").to_numpy()
    laborable = ~calendario.fin_de_semana(ts_todo)
    quitadas = int((~laborable).sum())
    if quitadas:
        base = base.filter(pa.array(laborable))
    ts = base.column("ts").to_numpy()
    n = len(ts)
    if tf == tf_base:
        idx = np.arange(n, dtype=np.int64)
        return Agregado(base, base, idx, idx + 1, quitadas)

    reloj = calendario.broker(ts)
    clave = np.floor_divide(reloj, paso)
    st = np.flatnonzero(np.r_[True, clave[1:] != clave[:-1]]) if n else np.array([], np.int64)
    en = np.r_[st[1:], n].astype(np.int64)
    col = {k: base.column(k).to_numpy(zero_copy_only=False) for k in ESQUEMA.names}

    salida: dict[str, Any] = {}
    salida["ts"] = ts[st] - (reloj[st] - clave[st] * paso)
    salida["open"] = col["open"][st]
    salida["high"] = np.maximum.reduceat(col["high"], st) if n else col["high"]
    salida["low"] = np.minimum.reduceat(col["low"], st) if n else col["low"]
    salida["close"] = col["close"][en - 1] if n else col["close"]
    salida["tick_volume"] = np.add.reduceat(col["tick_volume"], st) if n else col["tick_volume"]

    ask_valido = base.column("ask_open").is_valid().to_numpy(zero_copy_only=False)
    ok = _reducir_valido(ask_valido, st, ask_valido) if n else np.array([], bool)
    for k, red in (("ask_open", None), ("ask_high", np.maximum), ("ask_low", np.minimum)):
        x = np.nan_to_num(col[k].astype(float), nan=0.0)
        v = x[st] if red is None else red.reduceat(x, st)
        salida[k] = pa.array(v, pa.float64(), mask=~ok)
    salida["ask_close"] = pa.array(
        np.nan_to_num(col["ask_close"].astype(float))[en - 1] if n else [], pa.float64(), mask=~ok
    )
    sp = col["spread"].astype(float)
    if n:
        sp_max = np.fmax.reduceat(sp, st)
        salida["spread"] = pa.array(
            np.nan_to_num(sp_max).astype(np.int32), pa.int32(), mask=np.isnan(sp_max)
        )
    else:
        salida["spread"] = pa.array([], pa.int32())
    tabla = pa.table({k: salida[k] for k in ESQUEMA.names}, schema=ESQUEMA)
    return Agregado(base, a_canonico(tabla), st.astype(np.int64), en, quitadas)
