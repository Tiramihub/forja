"""Reporte de calidad de una partición (§4): huecos, OHLC incoherente, ceros, saltos,
cobertura y spread medio por hora. Detecta y registra; nunca corrige."""

from typing import Any

import numpy as np

from core.data.formato import ts_a_iso
from core.data.tiempo import DIA_NS, Calendario

# Un retorno es un salto anómalo si supera tantas desviaciones robustas (MAD × 1,4826).
UMBRAL_SALTO = 10.0
MAX_EJEMPLOS = 10


def _ejemplos(ts: np.ndarray, idx: np.ndarray) -> list[str]:
    return [ts_a_iso(int(ts[i])) for i in idx[:MAX_EJEMPLOS]]


def informe_calidad(
    tabla: Any, *, paso_ns: int, calendario: Calendario, punto: float | None = None
) -> dict[str, Any]:
    n = tabla.num_rows
    ts = tabla.column("ts").to_numpy()
    o, h, lo, c = (tabla.column(k).to_numpy() for k in ("open", "high", "low", "close"))
    inf: dict[str, Any] = {"filas": n, "paso_ns": paso_ns}
    if n == 0:
        return inf
    inf["desde"], inf["hasta"] = ts_a_iso(int(ts[0])), ts_a_iso(int(ts[-1]))

    # Huecos dentro del mismo día del bróker; los saltos de día (cierres de sesión, fines
    # de semana) se cuentan aparte.
    dia = calendario.dia(ts)
    dt = np.diff(ts)
    salto = np.flatnonzero(dt > paso_ns)
    mismo_dia = dia[salto] == dia[salto + 1]
    huecos = salto[mismo_dia]
    faltan = dt[huecos] // paso_ns - 1
    orden = np.argsort(-faltan, kind="stable")
    inf["huecos"] = {
        "numero": len(huecos),
        "barras_que_faltan": int(faltan.sum()),
        "mayores": [
            {"desde": ts_a_iso(int(ts[huecos[k]])), "barras": int(faltan[k])}
            for k in orden[:MAX_EJEMPLOS]
        ],
    }
    largos = salto[dt[salto] > 3.5 * DIA_NS]
    inf["huecos_largos"] = {"numero": len(largos), "desde": _ejemplos(ts, largos)}
    inf["cortes_entre_dias"] = int((~mismo_dia).sum())

    malo = (h < lo) | (h < np.maximum(o, c)) | (lo > np.minimum(o, c))
    inf["ohlc_incoherente"] = {
        "numero": int(malo.sum()),
        "ejemplos": _ejemplos(ts, np.flatnonzero(malo)),
    }
    cero = np.minimum.reduce([o, h, lo, c]) <= 0
    inf["precios_cero"] = {
        "numero": int(cero.sum()),
        "ejemplos": _ejemplos(ts, np.flatnonzero(cero)),
    }

    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.diff(np.log(np.where(c > 0, c, np.nan)))
    mad = np.nanmedian(np.abs(r - np.nanmedian(r))) * 1.4826 if len(r) else 0.0
    if mad > 0:
        anomalo = np.flatnonzero(np.abs(r) > UMBRAL_SALTO * mad) + 1
    else:
        anomalo = np.array([], dtype=np.int64)
    inf["saltos_anomalos"] = {
        "numero": len(anomalo),
        "umbral_sigmas": UMBRAL_SALTO,
        "ejemplos": _ejemplos(ts, anomalo),
    }

    laborables = np.unique(dia[(dia + 3) % 7 < 5])
    esperadas = len(laborables) * (DIA_NS // paso_ns)
    inf["cobertura_pct"] = round(100.0 * n / esperadas, 3) if esperadas else None
    inf["barras_fin_de_semana"] = int(calendario.fin_de_semana(ts).sum())

    ask_o, ask_h, ask_l, ask_c = (
        tabla.column(f"ask_{k}").to_numpy(zero_copy_only=False).astype(float)
        for k in ("open", "high", "low", "close")
    )
    # Un ask bajo el bid es un spread negativo: el motor cobraría menos de lo real. NaN: sin ask.
    with np.errstate(invalid="ignore"):
        ask_malo = (
            (ask_c < c)
            | (ask_o < o)
            | (ask_h < h)
            | (ask_l < lo)
            | (ask_h < np.maximum(ask_o, ask_c))
            | (ask_l > np.minimum(ask_o, ask_c))
        )
    inf["ask_incoherente"] = {
        "numero": int(ask_malo.sum()),
        "ejemplos": _ejemplos(ts, np.flatnonzero(ask_malo)),
    }
    spread = ask_c - c
    if punto:
        spread = spread / punto
    hora = (calendario.broker(ts) % DIA_NS) // (3600 * 10**9)
    medias: dict[str, float | None] = {}
    for k in range(24):
        v = spread[(hora == k) & np.isfinite(spread)]
        medias[f"{k:02d}"] = float(v.mean()) if len(v) else None
    inf["spread_medio_por_hora"] = medias
    inf["spread_unidad"] = "puntos" if punto else "precio"
    return inf
