"""Configuración de la suite de validación (§9): umbrales y tamaños, todos configurables.

Los umbrales del embudo y de la sensibilidad salen del vídeo de StratOS; los demás son puntos
de partida que se ajustan con la calibración (§14), y el ajuste queda en
`docs/calibracion.md`.
"""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field

from core.optimize.objetivo import Objetivo
from core.optimize.optimizador import ConfigOptimizacion


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ConfigWalkForward(_Modelo):
    modos: tuple[Literal["rodante", "anclado"], ...] = ("rodante", "anclado")
    is_anios: float = Field(4.0, gt=0)
    oos_anios: float = Field(1.0, gt=0)
    # Si la historia no da para tantas ventanas, se encogen manteniendo la proporción.
    min_ventanas: int = Field(3, ge=2)


class Umbrales(_Modelo):
    """La tabla "Umbrales por defecto" de §9 (capas del embudo)."""

    sharpe_oos_min: float = 0.5
    dd_max_pct: float = 35.0
    suerte_sharpe: float = 3.0
    suerte_operaciones: int = 100
    oos_is_max: float = 1.5
    wfe_min: float = 0.5
    min_operaciones_oos: int = 30
    min_operaciones: int = 100
    sharpe_is_min: float = 0.0
    pf_min: float = 1.2
    wf_rentables_min_pct: float = 60.0


class ConfigValidacion(_Modelo):
    umbrales: Umbrales = Field(default_factory=Umbrales)
    walkforward: ConfigWalkForward = Field(default_factory=ConfigWalkForward)
    optimizacion: ConfigOptimizacion = Field(
        default_factory=lambda: ConfigOptimizacion(metodo="auto")
    )
    objetivo: Objetivo = Field(default_factory=Objetivo)

    @classmethod
    def rapida(cls) -> Self:
        """Los mismos umbrales con menos cálculo: para la CI y las pruebas. Nunca para un
        veredicto de verdad (el reporte lo dice)."""
        return cls(
            optimizacion=ConfigOptimizacion(
                metodo="auto", presupuesto=150, finalistas=5, vecinos_aleatorios=10
            ),
        )
