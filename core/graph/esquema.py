"""Modelos Pydantic del grafo 1.1 (docs/grafo.md; ADR-0024).

Pydantic valida la estructura (campos, tipos, valores permitidos). Las reglas que dependen
del catálogo o del grafo entero (G01-G11) están en `validar.py`, para que cada error salga
con su código.
"""

import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictFloat, StrictInt, StrictStr

Numero = StrictInt | StrictFloat
Timeframe = Literal["M1", "M5", "M15", "M30", "H1", "H4", "D1"]

# Tolerancia para comprobar que (valor - min) es múltiplo de paso.
TOLERANCIA_PASO = 1e-9
# Más allá de esto, los números de un parámetro no tienen sentido y desbordan los cálculos.
LIMITE_NUMERICO = 1e12
# Con más pasos que esto, k·paso ya no se distingue de k±1 dentro de la tolerancia.
MAX_PASOS_REPRESENTABLES = 2**52 * TOLERANCIA_PASO


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class ParamNumerico(_Modelo):
    valor: Numero
    min: Numero | None = None
    max: Numero | None = None
    paso: Numero | None = None
    optimizable: StrictBool = False

    def problemas(self) -> list[str]:
        """Incoherencias del propio parámetro, sin mirar el catálogo (regla G10)."""
        p: list[str] = []
        numeros = [x for x in (self.valor, self.min, self.max, self.paso) if x is not None]
        if any(abs(x) > LIMITE_NUMERICO for x in numeros):
            return [f"valores fuera del rango numérico admitido (±{LIMITE_NUMERICO:g})"]
        if self.min is not None and self.max is not None and self.min > self.max:
            p.append(f"min ({self.min}) mayor que max ({self.max})")
        if self.min is not None and self.valor < self.min:
            p.append(f"valor {self.valor} menor que min {self.min}")
        if self.max is not None and self.valor > self.max:
            p.append(f"valor {self.valor} mayor que max {self.max}")
        if self.paso is not None and self.paso <= 0:
            p.append(f"paso {self.paso} no positivo")
        if self.optimizable and (self.min is None or self.max is None or self.paso is None):
            p.append("un parámetro optimizable necesita min, max y paso")
        if (
            self.min is not None
            and self.paso is not None
            and self.paso > 0
            and not es_multiplo(self.valor - self.min, self.paso)
        ):
            p.append(f"valor {self.valor} no está en la rejilla min {self.min} + k·{self.paso}")
        if (
            self.optimizable
            and self.min is not None
            and self.max is not None
            and self.paso is not None
            and self.paso > 0
            and self.min <= self.max
        ):
            pasos = (self.max - self.min) / self.paso
            if pasos < 1:
                p.append("un parámetro optimizable necesita al menos dos puntos en su rejilla")
            elif pasos > MAX_PASOS_REPRESENTABLES:
                p.append(
                    f"paso {self.paso} demasiado pequeño para el rango: la rejilla no es exacta"
                )
        return p


class ParamOpcion(_Modelo):
    valor: StrictStr
    optimizable: StrictBool = False
    candidatos: list[StrictStr] | None = None  # ADR-0024: las opciones que se prueban

    def problemas(self) -> list[str]:
        """Coherencia interna; que los candidatos existan lo mira G10 con el catálogo."""
        if self.candidatos is None:
            return (
                ["un parámetro de opción optimizable necesita candidatos"]
                if self.optimizable
                else []
            )
        if not self.optimizable:
            return ["los candidatos solo tienen sentido en un parámetro optimizable"]
        p = []
        if len(self.candidatos) < 2:
            p.append("un parámetro optimizable necesita al menos dos candidatos")
        if len(set(self.candidatos)) != len(self.candidatos):
            p.append("hay candidatos repetidos")
        if self.valor not in self.candidatos:
            p.append(f"valor {self.valor!r} no está entre los candidatos")
        return p


class Nodo(_Modelo):
    id: StrictStr
    tipo: StrictStr
    entradas: dict[str, StrictStr] = Field(default_factory=dict)
    params: dict[str, ParamNumerico | ParamOpcion] = Field(default_factory=dict)
    nota: str | None = None  # no entra en el hash de lógica
    posicion: tuple[float, float] | None = None  # del lienzo; no entra en el hash de lógica


class Grafo(_Modelo):
    schema_version: Literal["1.1"]
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")
    nombre: str
    simbolo_por_defecto: str | None = None
    timeframe: Timeframe
    nodos: list[Nodo] = Field(min_length=1)
    excepcion_sin_stop: str | None = None  # justificación si no hay stop (§5)
    propietario: str | None = None  # ADR-0010


def es_multiplo(x: float, paso: float) -> bool:
    """Si x es múltiplo entero de paso, con tolerancia TOLERANCIA_PASO relativa al paso."""
    try:
        k = x / paso
        return math.isclose(k, round(k), rel_tol=0.0, abs_tol=TOLERANCIA_PASO)
    except OverflowError, ZeroDivisionError, ValueError:
        return False
