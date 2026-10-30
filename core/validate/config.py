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


class ConfigSensibilidad(_Modelo):
    """Capa 4. Robusto exige que pase el ±20 % (ADR-0004); ±5 y ±10 son información."""

    niveles_pct: tuple[float, ...] = (5.0, 10.0, 20.0)
    radios_aleatorios_pct: tuple[float, ...] = (10.0, 20.0)
    aleatorias: int = Field(200, ge=0)  # por cada radio
    robusto_pct: float = 70.0
    moderado_pct: float = 40.0


class ConfigMontecarlo(_Modelo):
    """Capa 5: las seis familias de §9."""

    simulaciones: int = Field(1000, ge=1)  # reordenar, bootstrap y omitir
    reejecuciones: int = Field(1000, ge=1)  # ruido en los precios (estrategia completa)
    bloque: int = Field(10, ge=1)  # bootstrap por bloques, en operaciones
    omitir_pct: tuple[float, float] = (5.0, 10.0)
    ruido_atr: float = 0.1  # sigma del ruido, en fracciones del ATR(14) de la base
    desplazamientos: int = Field(20, ge=1)
    desplazamiento_max_dias: int = 60
    ruina_pct: float = 50.0  # ruina: el capital cae por debajo de −50 %
    dd_p95_max: float = 2.0  # DD al percentil 95 < 2 × el histórico (ADR-0025)
    ruina_max_pct: float = 1.0


class ConfigMultiactivo(_Modelo):
    min_supervivencia_pct: float = 50.0  # en los activos relacionados (misma clase)


class ConfigRegimen(_Modelo):
    """Capa 7, con el clasificador provisional por reglas (pregunta 4 del plan): tendencia si
    el ADX supera el umbral, volatilidad alta si el ATR supera su mediana del último año."""

    adx_periodo: int = Field(14, ge=2)
    adx_umbral: float = 25.0
    atr_periodo: int = Field(14, ge=2)
    ventana_dias: int = Field(365, ge=30)
    concentracion_pct: float = 80.0  # aviso si un régimen da al menos esto del neto


class ConfigSignificacion(_Modelo):
    """Capa 8: azar estratificado, control de beta, Deflated Sharpe y PBO."""

    confianza: float = Field(0.95, gt=0, lt=1)  # percentil 95, corregido con Šidák
    azar_simulaciones: int = Field(1000, ge=100)  # mínimo
    azar_tope: int = Field(20_000, ge=100)
    azar_resolucion: float = 20.0  # simulaciones por cada unidad de 1/alfa
    beta_t_min: float = 2.0
    correlacion_grupo: float = Field(0.7, gt=0, lt=1)  # N efectiva
    dsr_min: float = 0.95
    pbo_particiones: int = Field(16, ge=2)
    pbo_min_variantes: int = Field(16, ge=2)
    pbo_max: float = 0.2


class ConfigVeredicto(_Modelo):
    """Capa 10 (ADR-0006): lo que pide Robusto además de aprobarlo todo."""

    robusto_min_operaciones: int = 300
    robusto_min_oos: int = 60


class ConfigValidacion(_Modelo):
    umbrales: Umbrales = Field(default_factory=Umbrales)
    walkforward: ConfigWalkForward = Field(default_factory=ConfigWalkForward)
    sensibilidad: ConfigSensibilidad = Field(default_factory=ConfigSensibilidad)
    montecarlo: ConfigMontecarlo = Field(default_factory=ConfigMontecarlo)
    multiactivo: ConfigMultiactivo = Field(default_factory=ConfigMultiactivo)
    regimen: ConfigRegimen = Field(default_factory=ConfigRegimen)
    significacion: ConfigSignificacion = Field(default_factory=ConfigSignificacion)
    veredicto: ConfigVeredicto = Field(default_factory=ConfigVeredicto)
    optimizacion: ConfigOptimizacion = Field(
        default_factory=lambda: ConfigOptimizacion(metodo="auto")
    )
    objetivo: Objetivo = Field(default_factory=Objetivo)
    # Para el reporte: las combinaciones de la optimización medidas también en la prueba.
    cementerio: bool = True
    # La reducida: sirve para probar, nunca para un veredicto. El examen la rechaza.
    reducida: bool = False

    @classmethod
    def rapida(cls) -> Self:
        """Los mismos umbrales con menos cálculo: para la CI y las pruebas. Nunca para un
        veredicto de verdad (el reporte lo dice)."""
        return cls(
            optimizacion=ConfigOptimizacion(
                metodo="auto", presupuesto=150, finalistas=5, vecinos_aleatorios=10
            ),
            sensibilidad=ConfigSensibilidad(aleatorias=20),
            montecarlo=ConfigMontecarlo(simulaciones=300, reejecuciones=8, desplazamientos=4),
            significacion=ConfigSignificacion(azar_simulaciones=200, azar_tope=2000),
            cementerio=False,
            reducida=True,
        )
