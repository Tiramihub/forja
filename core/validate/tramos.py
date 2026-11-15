"""Métricas de un tramo de tiempo sacadas de una sola ejecución (capas 1-3 de §9).

Una ejecución sobre entrenamiento + prueba se parte por tiempo: las operaciones por su
entrada y los retornos diarios por su día del bróker. Así los dos tramos se miden igual y la
prueba arrastra los indicadores ya calentados con datos anteriores (pasados, no futuros).
"""

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from core.data.tiempo import DIA_NS, Calendario
from core.metrics.metricas import ANUALIZACION


@dataclass(frozen=True)
class Ejecucion:
    operaciones: Any  # pa.Table del motor
    dias: np.ndarray  # día del bróker de cada retorno diario
    retornos: np.ndarray  # retornos diarios de la cuenta
    clase: str
    calendario: Calendario
    descartes: dict[str, int] = field(default_factory=dict)  # los del motor (fase 14)


@dataclass(frozen=True)
class MetricasTramo:
    desde: int
    hasta: int
    operaciones: int
    neto: float
    pf: float | None
    sharpe: float | None
    retorno_anual_pct: float
    max_dd_pct: float
    neto_sin_mejor_anio: float
    neto_sin_mejores_5pct: float

    @property
    def rentable(self) -> bool:
        return self.neto > 0


def metricas_tramo(ej: Ejecucion, desde_ns: int, hasta_ns: int) -> MetricasTramo:
    ops = ej.operaciones
    entrada = ops.column("entrada_ts").to_numpy() if ops.num_rows else np.array([], np.int64)
    sel = (entrada >= desde_ns) & (entrada < hasta_ns)
    neto = ops.column("neto").to_numpy()[sel] if ops.num_rows else np.array([])
    salida = ops.column("salida_ts").to_numpy()[sel] if ops.num_rows else np.array([], np.int64)

    d0, d1 = ej.calendario.dia(np.array([desde_ns, hasta_ns - 1], np.int64))
    en = (ej.dias >= d0) & (ej.dias <= d1)
    rd = ej.retornos[en]
    rd = rd[np.isfinite(rd)]

    ganancias, perdidas = neto[neto > 0].sum(), -neto[neto < 0].sum()
    pf = float(ganancias / perdidas) if perdidas > 0 else (None if ganancias == 0 else float("inf"))
    sd = float(rd.std(ddof=1)) if len(rd) > 1 else 0.0
    sharpe = float(rd.mean() / sd * np.sqrt(ANUALIZACION[ej.clase])) if sd > 0 else None
    curva = np.cumprod(1 + rd) if len(rd) else np.array([1.0])
    pico = np.maximum.accumulate(np.r_[1.0, curva])
    max_dd = float(np.max(1 - np.r_[1.0, curva] / pico)) * 100
    anios = (hasta_ns - desde_ns) / (365.25 * DIA_NS)
    crecimiento = float(curva[-1])
    retorno_anual = (
        (crecimiento ** (1 / anios) - 1) * 100 if anios > 0 and crecimiento > 0 else -100.0
    )

    total = float(neto.sum())
    if len(neto):
        anio = salida.astype("datetime64[ns]").astype("datetime64[Y]")
        por_anio = [float(neto[anio == a].sum()) for a in np.unique(anio)]
        sin_mejor_anio = total - max(por_anio)
        k = int(np.ceil(0.05 * len(neto)))
        sin_mejores = total - float(np.sort(neto)[::-1][:k].sum())
    else:
        sin_mejor_anio = sin_mejores = 0.0
    return MetricasTramo(
        desde=desde_ns,
        hasta=hasta_ns,
        operaciones=int(sel.sum()),
        neto=total,
        pf=pf,
        sharpe=sharpe,
        retorno_anual_pct=retorno_anual,
        max_dd_pct=max_dd,
        neto_sin_mejor_anio=sin_mejor_anio,
        neto_sin_mejores_5pct=sin_mejores,
    )
