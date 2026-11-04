"""Modelos congelados en MQL (ADR-0017, plan de la fase 3 §8).

Un modelo se entrena en Python, en walk-forward, y al exportar se congela: el EA no aprende. Aquí
está cada forma de congelarlo, con su evaluación en Python, que debe coincidir con la de MT5:
- **bosque:** cada árbol, como `if` anidados; la salida es la media de sus hojas;
- **pesos:** una capa lineal, con activación lineal, sigmoide o escalón (perceptrón);
- **tabla Q:** la acción con más valor en el estado; el estado sale de los cortes de cada rasgo;
- **ONNX:** el modelo en bytes, solo en MT5. Un LSTM no tiene versión MQL4.

Los nodos de IA que los usan llegan en las fases 5 y 6.
"""

import base64
import math
from bisect import bisect_right
from dataclasses import dataclass
from typing import Literal

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from core.mql.generador import PLANTILLAS
from core.mql.ir import ErrorExportacion


@dataclass(frozen=True)
class Arbol:
    """Arrays paralelos por nodo. Una hoja lleva `rasgo` -1; `x[rasgo] <= umbral` va a `izq`."""

    rasgo: tuple[int, ...]
    umbral: tuple[float, ...]
    izq: tuple[int, ...]
    der: tuple[int, ...]
    valor: tuple[float, ...]


@dataclass(frozen=True)
class Bosque:
    arboles: tuple[Arbol, ...]


@dataclass(frozen=True)
class Pesos:
    pesos: tuple[float, ...]
    sesgo: float
    activacion: Literal["lineal", "sigmoide", "escalon"] = "lineal"


@dataclass(frozen=True)
class TablaQ:
    cortes: tuple[tuple[float, ...], ...]  # por rasgo; n cortes dan n + 1 estados
    q: tuple[tuple[float, ...], ...]  # estado -> valor de cada acción


@dataclass(frozen=True)
class Onnx:
    bytes_b64: str  # un vector de float de entrada y un valor de float de salida
    entradas: int


Modelo = Bosque | Pesos | TablaQ | Onnx


def _evaluar_arbol(a: Arbol, x: tuple[float, ...]) -> float:
    i = 0
    while a.rasgo[i] >= 0:
        i = a.izq[i] if x[a.rasgo[i]] <= a.umbral[i] else a.der[i]
    return a.valor[i]


def estado_q(m: TablaQ, x: tuple[float, ...]) -> int:
    estado = 0
    for cortes, v in zip(m.cortes, x, strict=True):
        estado = estado * (len(cortes) + 1) + bisect_right(cortes, v)
    return estado


def evaluar(m: Modelo, x: tuple[float, ...]) -> float:
    """La referencia en Python de lo que debe devolver MT5."""
    if isinstance(m, Pesos | TablaQ) and any(math.isnan(v) for v in x):
        return math.nan  # MQL: EMPTY_VALUE. Una entrada sin valor no da señal.
    if isinstance(m, Bosque):
        return math.fsum(_evaluar_arbol(a, x) for a in m.arboles) / len(m.arboles)
    if isinstance(m, Pesos):
        z = math.fsum(p * v for p, v in zip(m.pesos, x, strict=True)) + m.sesgo
        if m.activacion == "sigmoide":
            return 1.0 / (1.0 + math.exp(max(-z, -700.0))) if z < 700.0 else 1.0
        if m.activacion == "escalon":
            return 1.0 if z > 0.0 else 0.0
        return z
    if isinstance(m, TablaQ):
        fila = m.q[estado_q(m, x)]
        return float(fila.index(max(fila)))
    raise ErrorExportacion("un modelo ONNX se evalúa con su propio motor, no aquí")


def _d(x: float) -> str:
    """Un double de MQL: la misma precisión que Python, con el punto siempre."""
    texto = repr(float(x))
    return texto if ("." in texto or "e" in texto) else texto + ".0"


def _rama(a: Arbol, i: int, nivel: int) -> list[str]:
    sangria = "   " * nivel
    if a.rasgo[i] < 0:
        return [f"{sangria}return {_d(a.valor[i])};"]
    return [
        f"{sangria}if(x[{a.rasgo[i]}] <= {_d(a.umbral[i])})",
        f"{sangria}  {{",
        *_rama(a, a.izq[i], nivel + 1),
        f"{sangria}  }}",
        f"{sangria}else",
        f"{sangria}  {{",
        *_rama(a, a.der[i], nivel + 1),
        f"{sangria}  }}",
    ]


def _entorno() -> Environment:
    env = Environment(
        loader=FileSystemLoader(PLANTILLAS),
        undefined=StrictUndefined,
        autoescape=False,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )
    env.filters["d"] = _d
    return env


def codigo_modelo(m: Modelo, nombre: str, lenguaje: str = "mql5") -> str:
    """La función MQL `double <nombre>(const double &x[])`, y lo que necesite alrededor."""
    if not nombre.isidentifier() or not nombre.isascii():
        raise ErrorExportacion(f"«{nombre}» no sirve como nombre en MQL")
    if isinstance(m, Onnx) and lenguaje != "mql5":
        raise ErrorExportacion(f"{nombre}: un modelo ONNX solo funciona en MT5, no en {lenguaje}")
    plantilla = _entorno().get_template("modelos/" + type(m).__name__.lower() + ".j2")
    if isinstance(m, Bosque):
        arboles = ["\n".join(_rama(a, 0, 1)) for a in m.arboles]
        return plantilla.render(nombre=nombre, arboles=arboles)
    if isinstance(m, Pesos):
        return plantilla.render(nombre=nombre, m=m)
    if isinstance(m, TablaQ):
        radices = [len(c) + 1 for c in m.cortes]
        return plantilla.render(nombre=nombre, m=m, radices=radices)
    return plantilla.render(nombre=nombre, m=m, datos=base64.b64decode(m.bytes_b64))
