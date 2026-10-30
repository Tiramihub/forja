"""Optimizador (§8): busca, mira la vecindad de los mejores y entrega el centro de la región
estable, no el mejor punto.

No sabe de backtests: recibe `evaluar`, que puntúa un lote de combinaciones (en serie o en
paralelo, ver `core/optimize/evaluador.py`). Cada combinación se evalúa una sola vez.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from core.optimize.autopro import barrido
from core.optimize.espacio import Espacio, Indice, Valor
from core.optimize.meseta import Meseta, clasificar, fuera_del_rango, vecinos
from core.optimize.metodos import genetica, rejilla, sobol
from core.optimize.top import top_diverso


class ConfigOptimizacion(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    # auto: la rejilla completa si cabe en el presupuesto; si no, Sobol. autopro: barrido
    # grueso → fino (core/optimize/autopro.py).
    metodo: Literal["auto", "rejilla", "sobol", "genetica", "autopro"] = "rejilla"
    # Por defecto, las 9.000 del Auto-Pro local de StratOS. Más pruebas son más riesgo de
    # seleccionar suerte: todas suman a la N del veredicto.
    presupuesto: int = Field(9000, ge=1)
    finalistas: int = Field(20, ge=1)  # los mejores a los que se les mira la vecindad
    vecinos_aleatorios: int = Field(50, ge=0)
    top: int = Field(5, ge=1)


@dataclass(frozen=True)
class Evaluado:
    idx: Indice
    valores: dict[str, Valor]
    puntuacion: float
    rentable: bool  # beneficio neto positivo
    metricas: dict[str, Any]
    retornos: np.ndarray | None = None  # diarios, para la matriz del PBO


@dataclass(frozen=True)
class Candidato:
    idx: Indice
    valores: dict[str, Valor]
    puntuacion: float
    meseta: Meseta


@dataclass
class ResultadoOptimizacion:
    espacio: Espacio
    config: ConfigOptimizacion
    evaluados: dict[Indice, Evaluado] = field(default_factory=dict)
    candidatos: list[Candidato] = field(default_factory=list)  # ordenados por p10
    top: list[Candidato] = field(default_factory=list)
    evaluadas_busqueda: int = 0

    @property
    def evaluadas(self) -> int:
        return len(self.evaluados)


Evaluar = Callable[[list[Indice]], list[Evaluado]]


def optimizar(
    e: Espacio, evaluar: Evaluar, config: ConfigOptimizacion, semilla: int
) -> ResultadoOptimizacion:
    r = ResultadoOptimizacion(e, config)

    def lote(idxs: list[Indice]) -> list[Evaluado]:
        nuevos = [x for x in dict.fromkeys(idxs) if x not in r.evaluados]
        if nuevos:
            for ev in evaluar(nuevos):
                r.evaluados[ev.idx] = ev
        return [r.evaluados[x] for x in idxs]

    # 1. Búsqueda.
    metodo = config.metodo
    if metodo == "auto":
        metodo = "rejilla" if e.tamano <= config.presupuesto else "sobol"
    if metodo == "rejilla":
        if e.tamano > config.presupuesto:
            raise ValueError(
                f"la rejilla completa tiene {e.tamano} combinaciones, más que el presupuesto "
                f"({config.presupuesto}): usa sobol o genetica, o sube el presupuesto"
            )
        lote(list(rejilla(e)))
    elif metodo == "sobol":
        lote(sobol(e, config.presupuesto, semilla))
    elif metodo == "autopro":
        barrido(e, lambda xs: [ev.puntuacion for ev in lote(xs)], config.presupuesto, semilla)
    else:
        genetica(e, lambda xs: [ev.puntuacion for ev in lote(xs)], config.presupuesto, semilla)
    r.evaluadas_busqueda = len(r.evaluados)

    # 2. Vecindad de los finalistas, evaluada en un solo lote.
    finalistas = sorted(r.evaluados.values(), key=lambda ev: (-ev.puntuacion, ev.idx))
    finalistas = finalistas[: config.finalistas]
    rng = np.random.default_rng([semilla, 1])
    vecindad = {f.idx: vecinos(e, f.idx, rng, config.vecinos_aleatorios) for f in finalistas}
    lote([x for vs in vecindad.values() for x in vs])

    # 3. Clasificación y orden por el percentil 10 de la vecindad.
    for f in finalistas:
        vs = [r.evaluados[x] for x in vecindad[f.idx]]
        fuera = fuera_del_rango(e, f.idx)  # vecinos que no existen: cuentan como malos
        m = clasificar(
            f.puntuacion,
            np.array([v.puntuacion for v in vs] + [0.0] * fuera),
            np.array([v.rentable for v in vs] + [False] * fuera, np.bool_),
        )
        r.candidatos.append(Candidato(f.idx, f.valores, f.puntuacion, m))
    r.candidatos.sort(key=lambda c: (-_finito(c.meseta.p10), -c.puntuacion, c.idx))
    elegidos = top_diverso(e, [(c.idx, _finito(c.meseta.p10)) for c in r.candidatos], config.top)
    por_idx = {c.idx: c for c in r.candidatos}
    r.top = [por_idx[x] for x in elegidos]
    return r


def _finito(x: float) -> float:
    return x if np.isfinite(x) else -np.inf
