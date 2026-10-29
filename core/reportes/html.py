"""Reporte HTML autocontenido de un backtest, con las pestañas del Backtest Runner de
StratOS (ADR-0019): Resumen, Curva de equity, Regímenes, Operaciones, Análisis, Riesgo y
Montecarlo. ECharts va incrustado para que funcione sin internet.

Forja nunca promete rentabilidad: el reporte dice siempre que es una simulación sobre datos
pasados, muestra cuántas pruebas hay registradas y marca en rojo un backtest sin costes.
"""

import json
from importlib import resources
from typing import Any

import numpy as np
from jinja2 import Environment, select_autoescape

from core.data.formato import ts_a_iso

MAX_PUNTOS = 4000
MAX_FILAS = 1000


def _muestrear(ts: np.ndarray, v: np.ndarray) -> list[list[Any]]:
    paso = max(1, len(v) // MAX_PUNTOS)
    idx = np.r_[np.arange(0, len(v), paso), len(v) - 1] if len(v) else np.array([], int)
    return [[int(ts[i] // 10**6), round(float(v[i]), 2)] for i in np.unique(idx)]


def _plantilla() -> str:
    return resources.files("core.reportes").joinpath("plantilla.html").read_text(encoding="utf-8")


def _echarts() -> str:
    ruta = resources.files("core.reportes").joinpath("vendor", "echarts.min.js")
    return ruta.read_text(encoding="utf-8")


def generar(
    *,
    titulo: str,
    resultado: Any,
    metricas: dict[str, Any],
    manifiesto: dict[str, Any],
    pruebas_registradas: int,
    contexto: dict[str, Any],
) -> str:
    ops = resultado.operaciones
    eq = resultado.equity
    ts = resultado.equity_ts
    pico = np.maximum.accumulate(eq) if len(eq) else eq
    dd = (eq - pico) / pico * 100 if len(eq) else eq
    filas = ops.slice(0, MAX_FILAS).to_pylist()
    for f in filas:
        f["entrada"] = ts_a_iso(f.pop("entrada_ts"))
        f["salida"] = ts_a_iso(f.pop("salida_ts"))
    datos = {
        "equity": _muestrear(ts, eq),
        "drawdown": _muestrear(ts, dd),
        "por_anio": metricas["rentabilidad"]["por_anio"],
        "mapa": metricas["desgloses"].get("mapa_dia_hora", []),
        "mae": ops.column("mae").to_numpy().round(4).tolist()[:5000] if ops.num_rows else [],
        "mfe": ops.column("mfe").to_numpy().round(4).tolist()[:5000] if ops.num_rows else [],
        "gana": (ops.column("neto").to_numpy() > 0).tolist()[:5000] if ops.num_rows else [],
        "neto": ops.column("neto").to_numpy().round(2).tolist() if ops.num_rows else [],
    }
    env = Environment(autoescape=select_autoescape(default=True, default_for_string=True))
    env.filters["num"] = _numero
    return env.from_string(_plantilla()).render(
        titulo=titulo,
        m=metricas,
        ctx=contexto,
        sin_costes=resultado.sin_costes,
        pruebas=pruebas_registradas,
        operaciones=filas,
        total_operaciones=ops.num_rows,
        max_filas=MAX_FILAS,
        eventos=resultado.eventos.slice(0, 200).to_pylist(),
        total_eventos=resultado.eventos.num_rows,
        manifiesto=json.dumps(manifiesto, indent=2, ensure_ascii=False),
        datos=json.dumps(datos),
        echarts=_echarts(),
    )


def _numero(v: Any, dec: int = 2) -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        if not np.isfinite(v):
            return "∞" if v > 0 else "—"
        return f"{v:,.{dec}f}".replace(",", " ").replace(".", ",")
    return str(v)
