"""Aviso de progreso de los flujos largos (plan de la Fase 4, §1).

Un flujo largo acepta `progreso: Progreso | None`. El CLI le pasa uno que imprime y la API, uno
que publica el avance del trabajo. Sin él, el flujo hace exactamente lo mismo: el aviso no cambia
ningún resultado.
"""

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Avance:
    etapa: str
    paso: int  # de 1 a `pasos`
    pasos: int
    detalle: str = ""

    def __post_init__(self) -> None:
        if not 1 <= self.paso <= self.pasos:
            raise ValueError(f"paso {self.paso} de {self.pasos}")

    @property
    def fraccion(self) -> float:
        return self.paso / self.pasos


Progreso = Callable[[Avance], None]


def avisar(progreso: Progreso | None, etapa: str, paso: int, pasos: int, detalle: str = "") -> None:
    if progreso is not None:
        progreso(Avance(etapa, paso, pasos, detalle))
