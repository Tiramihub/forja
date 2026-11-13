"""La prueba secuencial del seguimiento hacia delante (plan de la fase 11, §3, ADR-0057).

Mirar un valor p cada semana y parar cuando sale bien es hacer trampa: con suficientes miradas,
una regla sin ventaja acaba «superando». La **prueba secuencial de Wald** está hecha para mirarse
tras cada contrato:

- Compara *H0*: acierta `p0` (lo exigido: el punto de equilibrio o la tasa base, el mayor) con
  *H1*: acierta `p1` (una ventaja que vale la pena; por defecto el 60 %).
- Tras cada contrato suma el logaritmo de la razón de verosimilitudes: log(p1 / p0) si gana y
  log((1 − p1) / (1 − p0)) si pierde.
- **Superado** si la suma llega a log((1 − β) / α); **rechazado** si baja a log(β / (1 − α)) o si
  llega al tope de contratos sin decidir. Con α = 5 % y β = 20 %.
- El veredicto es el del **primer** cruce: los contratos que lleguen después se siguen anotando,
  pero no lo cambian.
"""

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np

P1 = 0.60
ALFA = 0.05
BETA = 0.20
TOPE = 800
MARGEN_MINIMO = 0.04  # si lo exigido ya pasa del 56 %, H1 es lo exigido más 4 puntos


def hipotesis_alternativa(p0: float, p1: float = P1) -> float:
    return max(p1, p0 + MARGEN_MINIMO)


@dataclass(frozen=True)
class Wald:
    p0: float
    p1: float
    alfa: float = ALFA
    beta: float = BETA
    tope: int = TOPE

    def __post_init__(self) -> None:
        if not 0.0 < self.p0 < self.p1 < 1.0:
            raise ValueError("la prueba de Wald necesita 0 < p0 < p1 < 1")

    @property
    def arriba(self) -> float:
        return float(np.log((1 - self.beta) / self.alfa))

    @property
    def abajo(self) -> float:
        return float(np.log(self.beta / (1 - self.alfa)))

    def a_dict(self) -> dict[str, Any]:
        return asdict(self) | {"arriba": self.arriba, "abajo": self.abajo}


@dataclass
class EstadoWald:
    n: int
    aciertos: int
    llr: float  # la suma tras el último contrato
    veredicto: str  # en_curso, superado o rechazado
    decidido_en: int | None  # el contrato (1, 2, ...) en que se decidió

    def a_dict(self) -> dict[str, Any]:
        return asdict(self)


def estado(w: Wald, gana: np.ndarray) -> EstadoWald:
    """El estado de la prueba con los contratos en orden de tiempo."""
    g = np.asarray(gana, bool)
    paso = np.where(g, np.log(w.p1 / w.p0), np.log((1 - w.p1) / (1 - w.p0)))
    suma = np.cumsum(paso)
    n = len(g)
    arriba = np.flatnonzero(suma >= w.arriba)
    abajo = np.flatnonzero(suma <= w.abajo)
    primero_arriba = int(arriba[0]) if len(arriba) else None
    primero_abajo = int(abajo[0]) if len(abajo) else None
    veredicto, en = "en_curso", None
    candidatos = [(i, v) for i, v in ((primero_arriba, "superado"), (primero_abajo, "rechazado"))
                  if i is not None and i < w.tope]  # fmt: skip
    if candidatos:
        i, veredicto = min(candidatos)
        en = i + 1
    elif n >= w.tope:
        veredicto, en = "rechazado", w.tope
    return EstadoWald(n, int(g.sum()), float(suma[-1]) if n else 0.0, veredicto, en)
