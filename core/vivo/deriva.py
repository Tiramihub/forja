"""Monitor de deriva y semáforo (§12; plan de la fase 7, §5; ADR-0019).

El rendimiento real (el papel o el EA de la demo) frente al abanico de Monte Carlo de su
validación: la curva del bootstrap de sus operaciones, con los percentiles 5, 25, 50, 75 y 95 por
número de operación (`core/validate/montecarlo.py`). Se compara operación a operación, en la misma
escala (el beneficio acumulado desde el capital de cada curva), y se interpola el abanico entre
sus puntos.

- **Deriva:** la curva real sale de la banda del 5 % al 95 %. Por abajo es lo que importa; por
  arriba también se avisa (algo cambió: el mercado o la ejecución).
- **Semáforo:** verde (no se toca), amarillo (a medio tamaño) o rojo (a papel). Forja solo propone
  el color: no cambia nada en ninguna cuenta. Lo decide Adrián.

Aquí no hay E/S: lo que se compara llega hecho.
"""

from dataclasses import dataclass, field
from typing import Literal

import numpy as np

Color = Literal["verde", "amarillo", "rojo", "sin_datos"]
MINIMO_OPERACIONES = 5  # con menos, el abanico aún no dice nada


@dataclass(frozen=True)
class Abanico:
    operacion: list[int]  # número de operación de cada punto (1, …)
    p5: list[float]
    p25: list[float]
    p50: list[float]
    p75: list[float]
    p95: list[float]
    capital: float

    @classmethod
    def de_validacion(cls, d: dict[str, list[float]], capital: float) -> Abanico:
        return cls([int(x) for x in d["operacion"]], d["p5"], d["p25"], d["p50"], d["p75"],
                   d["p95"], capital)  # fmt: skip

    def en(self, k: int) -> tuple[float, float, float, float, float]:
        """Los percentiles del beneficio acumulado tras `k` operaciones (interpolados; más allá
        del último punto, el último: el abanico no se extrapola)."""
        x = np.asarray(self.operacion, np.float64)
        return tuple(  # type: ignore[return-value]
            float(np.interp(k, x, np.asarray(p, np.float64))) - self.capital
            for p in (self.p5, self.p25, self.p50, self.p75, self.p95)
        )


@dataclass
class Deriva:
    operaciones: int
    acumulado: float  # el beneficio real tras esas operaciones
    banda: tuple[float, float, float, float, float] | None  # p5 … p95 en ese punto
    fuera: Literal["abajo", "arriba"] | None
    color: Color
    motivos: list[str] = field(default_factory=list)
    mas_alla_del_abanico: bool = False


def deriva(netos: list[float], abanico: Abanico, *, alerta_vigilancia: bool = False) -> Deriva:
    """La curva real (los netos de sus operaciones cerradas, en orden) frente al abanico."""
    n = len(netos)
    acumulado = float(np.sum(netos)) if n else 0.0
    motivos: list[str] = []
    if alerta_vigilancia:
        motivos.append("El EA no hace lo que esperaba el motor (watchdog).")
    if n < MINIMO_OPERACIONES:
        color: Color = "rojo" if alerta_vigilancia else "sin_datos"
        motivos.append(f"Solo {n} operaciones cerradas: el abanico aún no dice nada.")
        return Deriva(n, acumulado, None, None, color, motivos)
    banda = abanico.en(n)
    p5, p25, _, _, p95 = banda
    fuera: Literal["abajo", "arriba"] | None = None
    if acumulado < p5:
        fuera = "abajo"
        motivos.append("Por debajo del 5 % del abanico de la validación: deriva.")
    elif acumulado > p95:
        fuera = "arriba"
        motivos.append("Por encima del 95 % del abanico: algo cambió (mercado o ejecución).")
    if alerta_vigilancia or fuera == "abajo":
        color = "rojo"
    elif acumulado < p25:
        color = "amarillo"
        motivos.append("Entre el 5 % y el 25 % del abanico: peor de lo normal.")
    else:
        color = "verde"
    lejos = n > max(abanico.operacion)
    if lejos:
        motivos.append("Más operaciones que la validación: la banda es la de su última operación.")
    return Deriva(n, acumulado, banda, fuera, color, motivos, lejos)


PROPUESTA: dict[Color, str] = {
    "verde": "No se toca.",
    "amarillo": "Propuesta: bajar a medio tamaño.",
    "rojo": "Propuesta: pasar a papel.",
    "sin_datos": "Aún sin datos para proponer nada.",
}
