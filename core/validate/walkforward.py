"""Capa 2 de la suite (§9): walk-forward rodante y anclado.

Cada ventana se reoptimiza en su entrenamiento con la regla de meseta (se queda el centro
de la mejor meseta) y se mide en la prueba que viene después. Los tramos de prueba se unen
en una sola curva fuera de muestra. Todo queda dentro del tramo anterior al corte.

WFE = retorno anualizado fuera de muestra / retorno anualizado dentro de muestra (las
medias de las ventanas).
"""

from dataclasses import dataclass, field
from typing import Literal

import numpy as np

from core.optimize.espacio import Valor
from core.optimize.optimizador import ConfigOptimizacion
from core.validate.config import ConfigWalkForward
from core.validate.contexto import Contexto
from core.validate.tramos import MetricasTramo, metricas_tramo

Modo = Literal["rodante", "anclado"]
ANIO_NS = int(365.25 * 86_400 * 10**9)


@dataclass(frozen=True)
class Ventana:
    k: int
    modo: Modo
    is_desde: int
    is_hasta: int
    oos_desde: int
    oos_hasta: int


def ventanas(
    desde: int, hasta: int, cfg: ConfigWalkForward, modo: Modo
) -> tuple[list[Ventana], bool]:
    """Las ventanas de [desde, hasta) y si hubo que encogerlas porque no cabían
    `min_ventanas` con los años pedidos (se mantiene la proporción entrenamiento:prueba)."""
    total = hasta - desde
    proporcion = cfg.is_anios / cfg.oos_anios
    largo = int(cfg.oos_anios * ANIO_NS)
    n = int(total // largo - proporcion) if largo > 0 else 0
    reducidas = n < cfg.min_ventanas
    if reducidas:
        n = cfg.min_ventanas
        largo = int(total / (proporcion + n))
    entrenamiento = round(proporcion * largo)
    # Las ventanas acaban justo en `hasta`: la última prueba llega hasta el final.
    inicio = hasta - n * largo - entrenamiento
    out = []
    for k in range(n):
        oos_desde = inicio + entrenamiento + k * largo
        is_desde = desde if modo == "anclado" else oos_desde - entrenamiento
        out.append(Ventana(k, modo, max(desde, is_desde), oos_desde, oos_desde, oos_desde + largo))
    return out, reducidas


@dataclass
class VentanaEvaluada:
    ventana: Ventana
    valores: dict[str, Valor]
    is_: MetricasTramo
    oos: MetricasTramo


@dataclass
class ResultadoWF:
    modo: Modo
    reducidas: bool
    ventanas: list[VentanaEvaluada] = field(default_factory=list)
    dias_oos: np.ndarray = field(default_factory=lambda: np.array([], np.int64))
    retornos_oos: np.ndarray = field(default_factory=lambda: np.array([]))

    @property
    def pct_rentables(self) -> float:
        if not self.ventanas:
            return 0.0
        return 100.0 * sum(v.oos.rentable for v in self.ventanas) / len(self.ventanas)

    @property
    def wfe(self) -> float | None:
        """None si el retorno dentro de muestra no es positivo: entonces no hay nada que
        conservar fuera de muestra y la eficiencia no tiene sentido."""
        if not self.ventanas:
            return None
        dentro = float(np.mean([v.is_.retorno_anual_pct for v in self.ventanas]))
        fuera = float(np.mean([v.oos.retorno_anual_pct for v in self.ventanas]))
        return fuera / dentro if dentro > 0 else None


def walkforward(
    ctx: Contexto, cfg: ConfigWalkForward, opt: ConfigOptimizacion
) -> dict[str, ResultadoWF]:
    out: dict[str, ResultadoWF] = {}
    for modo in cfg.modos:
        vs, reducidas = ventanas(ctx.desde, ctx.fin, cfg, modo)
        res = ResultadoWF(modo, reducidas)
        dias, rds = [], []
        for v in vs:
            if ctx.espacio.dims:
                elegida = ctx.optimizar(v.is_desde, v.is_hasta, f"wf_{v.k}", opt).elegida()
            else:
                elegida = ctx.espacio.actual
            ej = ctx.ejecutar(elegida, v.is_desde, v.oos_hasta)
            m_is = metricas_tramo(ej, v.is_desde, v.is_hasta)
            m_oos = metricas_tramo(ej, v.oos_desde, v.oos_hasta)
            res.ventanas.append(VentanaEvaluada(v, ctx.espacio.valores(elegida), m_is, m_oos))
            d0, d1 = ej.calendario.dia(np.array([v.oos_desde, v.oos_hasta - 1], np.int64))
            en = (ej.dias >= d0) & (ej.dias <= d1)
            dias.append(ej.dias[en])
            rds.append(ej.retornos[en])
        if vs:
            res.dias_oos, res.retornos_oos = np.concatenate(dias), np.concatenate(rds)
        out[modo] = res
    return out
