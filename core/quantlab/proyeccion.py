"""La proyección de Pattern Scalp, medida (plan de la fase 8, §5; ADR-0019 y ADR-0053).

Las «velas del futuro» de StratOS aquí son el **camino medio** de los tramos parecidos en las *H*
barras siguientes. Se dibujan como proyección y este módulo mide cuánto aciertan, como cualquier
señal del Quant Lab, sin dar nada por bueno:

- **Dirección:** la probabilidad por encima o por debajo de 0,5 frente a si el cierre de *t + H*
  quedó por encima del de *t*. Acierto frente al 50 % con su valor p (binomial, aproximación
  normal, una cola).
- **Calibración:** puntuación de Brier de la probabilidad frente a la de decir siempre 0,5 (0,25).
- **Camino:** error absoluto medio del camino proyectado frente al de no proyectar nada (camino 0,
  que es lo que espera un paseo aleatorio).
- **Por mitades**, para ver si lo que hay se sostiene.

El modelo solo usa el pasado (los vecinos con desenlace conocido): todo es walk-forward. La
proyección nunca entra en el motor.
"""

import math
from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np

from core.indicators.patrones import pattern_scalp

ALFA = 0.05


@dataclass
class Tramo:
    nombre: str
    n: int
    acierto: float
    p: float
    brier: float


@dataclass
class MedidaProyeccion:
    n: int
    acierto: float  # fracción de direcciones acertadas
    p: float  # valor p de acertar más que el 50 % por azar
    brier: float
    brier_azar: float  # 0,25: decir siempre 0,5
    error_camino: float  # error absoluto medio del camino, en retorno log
    error_nulo: float  # el del camino 0
    mitades: list[Tramo]
    mejora_al_azar: bool
    explicacion: list[str] = field(default_factory=list)

    def a_dict(self) -> dict[str, Any]:
        return asdict(self)


def _p_binomial(aciertos: int, n: int) -> float:
    if n == 0:
        return 1.0
    z = (aciertos - n / 2) / math.sqrt(n / 4)
    return 0.5 * math.erfc(z / math.sqrt(2))


def _tramo(nombre: str, prob: np.ndarray, real: np.ndarray) -> Tramo:
    n = len(prob)
    if n == 0:
        return Tramo(nombre, 0, float("nan"), 1.0, float("nan"))
    acierta = (prob > 0.5) == real
    return Tramo(nombre, n, float(acierta.mean()), _p_binomial(int(acierta.sum()), n),
                 float(np.mean((prob - real) ** 2)))  # fmt: skip


def medir(
    c: np.ndarray,
    *,
    patron: int = 20,
    vecinos: int = 30,
    horizonte: int = 5,
    memoria: int = 2000,
    peso_markov: float = 0.5,
) -> MedidaProyeccion:
    """La proyección de Pattern Scalp sobre los cierres `c` (ya cortados antes del holdout)."""
    c = np.asarray(c, np.float64)
    prob, _, camino = pattern_scalp(c, patron, vecinos, horizonte, memoria, peso_markov)
    n = len(c)
    t = np.flatnonzero(np.isfinite(prob[: max(0, n - horizonte)]))
    if len(t) == 0:
        return MedidaProyeccion(0, float("nan"), 1.0, float("nan"), 0.25, float("nan"),
                                float("nan"), [], False,
                                ["No hay barras con proyección: hace falta más historia."])  # fmt: skip
    p = prob[t]
    real = c[t + horizonte] > c[t]
    total = _tramo("todo", p, real)
    mitad = len(t) // 2
    mitades = [_tramo("primera mitad", p[:mitad], real[:mitad]),
               _tramo("segunda mitad", p[mitad:], real[mitad:])]  # fmt: skip
    pasos = np.arange(1, horizonte + 1)
    efectivo = np.log(c[t[:, None] + pasos[None, :]] / c[t[:, None]])
    error = float(np.nanmean(np.abs(camino[t] - efectivo)))
    nulo = float(np.nanmean(np.abs(efectivo)))
    mejora = (total.p < ALFA and total.brier < 0.25 and error < nulo
              and all(m.acierto > 0.5 for m in mitades))  # fmt: skip
    explicacion = [
        f"Dirección: {100 * total.acierto:.1f} % de aciertos en {total.n} barras (valor p "
        f"{total.p:.3f} frente al 50 %).",
        f"Calibración: Brier {total.brier:.4f} frente a 0,25 de decir siempre 0,5.",
        f"Camino: error medio {error:.5f} frente a {nulo:.5f} de no proyectar nada.",
    ]
    if mejora:
        explicacion.append("La proyección acierta más que el azar en todo el periodo y en las dos "
                           "mitades. Aun así, es una proyección: no una predicción.")  # fmt: skip
    else:
        explicacion.append("La proyección no mejora al azar de forma consistente: se dibuja como "
                           "referencia, sin valor para decidir.")  # fmt: skip
    return MedidaProyeccion(total.n, total.acierto, total.p, total.brier, 0.25, error, nulo,
                            mitades, bool(mejora), explicacion)  # fmt: skip
