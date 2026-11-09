"""Evaluadores de los nodos del catálogo de la fase 5 (`core/graph/nodos_catalogo.py`). Solo el
pasado: el valor en t sale de las barras hasta t."""

from typing import Any

import numpy as np

from core.engine.mercado import Mercado
from core.engine.series import Salidas, evaluador


def _distancia(s: np.ndarray, tope: int) -> np.ndarray:
    """Barras desde la última vez que `s` fue cierta, sin pasar de `tope`."""
    idx = np.arange(len(s))
    ultima = np.maximum.accumulate(np.where(s, idx, -1))
    d = np.where(ultima >= 0, idx - ultima, tope)
    return np.minimum(d, tope)


@evaluador("matematica.absoluto")
def _absoluto(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    return {"valor": np.abs(e["serie"])}


@evaluador("matematica.min_max")
def _min_max(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    f = np.minimum if p["operacion"] == "min" else np.maximum
    return {"valor": f(e["a"], e["b"])}  # NaN si falta uno: np.minimum lo propaga


@evaluador("matematica.pendiente")
def _pendiente(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    n = int(p["barras"])
    x = np.asarray(e["serie"], np.float64)
    out = np.full(len(x), np.nan)
    if n < len(x):
        out[n:] = (x[n:] - x[:-n]) / n
    return {"valor": out}


@evaluador("logica.dentro_rango")
def _dentro_rango(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    x, bajo, alto = e["serie"], e["bajo"], e["alto"]
    ok = np.isfinite(x) & np.isfinite(bajo) & np.isfinite(alto)
    with np.errstate(invalid="ignore"):
        return {"senal": ok & (bajo <= x) & (x <= alto)}


@evaluador("logica.barras_desde")
def _barras_desde(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    tope = int(p["maximo"])
    return {"valor": _distancia(e["senal"].astype(bool), tope).astype(np.float64)}


@evaluador("logica.retener")
def _retener(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    n = int(p["barras"])
    return {"senal": _distancia(e["senal"].astype(bool), n) < n}
