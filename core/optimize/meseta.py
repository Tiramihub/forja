"""Detección de meseta (§8): se mira la vecindad del candidato, no solo su valor."""

from dataclasses import dataclass
from typing import Literal

import numpy as np

from core.optimize.espacio import Espacio, Indice

Clase = Literal["meseta", "ladera", "pico"]


@dataclass(frozen=True)
class Meseta:
    clase: Clase
    mediana: float
    p10: float
    pct_rentables: float
    vecinos: int


def vecinos(
    e: Espacio, idx: Indice, rng: np.random.Generator, aleatorios: int = 50, radio: float = 0.10
) -> list[Indice]:
    """±1 y ±2 pasos en cada parámetro numérico (cualquier otro candidato en las opciones)
    y `aleatorios` combinaciones con todos los numéricos movidos dentro de ±`radio`."""
    e.comprobar(idx)
    out: dict[Indice, None] = {}
    for k, d in enumerate(e.dims):
        saltos = (-2, -1, 1, 2) if d.numerica else range(-len(d.valores) + 1, len(d.valores))
        for s in saltos:
            j = idx[k] + s
            if s != 0 and 0 <= j < len(d.valores):
                out.setdefault((*idx[:k], j, *idx[k + 1 :]), None)
    for _ in range(aleatorios):
        x = list(idx)
        for k, d in enumerate(e.dims):
            if not d.numerica:
                continue
            v = float(d.valores[idx[k]]) * (1 + rng.uniform(-radio, radio))
            x[k] = int(np.argmin([abs(float(w) - v) for w in d.valores]))
        out.setdefault(tuple(x), None)
    out.pop(idx, None)
    return list(out)


def fuera_del_rango(e: Espacio, idx: Indice) -> int:
    """Los pasos de ±1 y ±2 de los parámetros numéricos que caen fuera de la rejilla. Cuentan
    como vecinos no rentables, con puntuación 0 (ADR-0026): no se sabe qué hay ahí, y así un
    punto pegado al borde no gana por tener menos vecinos."""
    return sum(
        1
        for k, d in enumerate(e.dims)
        if d.numerica
        for s in (-2, -1, 1, 2)
        if not 0 <= idx[k] + s < len(d.valores)
    )


def en_el_borde(e: Espacio, idx: Indice) -> list[str]:
    """Los parámetros numéricos cuyo valor es el primero o el último de la rejilla: conviene
    ampliar el rango, porque no se sabe qué hay al otro lado."""
    return [
        d.clave
        for k, d in enumerate(e.dims)
        if d.numerica and len(d.valores) > 1 and idx[k] in (0, len(d.valores) - 1)
    ]


def clasificar(
    candidato: float,
    puntuaciones: np.ndarray,
    rentables: np.ndarray,
    min_mediana: float = 0.8,
    min_rentables: float = 0.9,
) -> Meseta:
    """Meseta si la mediana de los vecinos es al menos el 80 % del candidato y al menos el
    90 % de ellos es rentable; ladera si se cumple una; pico si ninguna. Un candidato que no
    gana nada nunca es meseta."""
    v = np.asarray(puntuaciones, np.float64)
    if len(v) == 0:
        return Meseta("pico", float("nan"), float("nan"), 0.0, 0)
    mediana = float(np.median(v))
    p10 = float(np.percentile(v, 10))
    pct = float(np.mean(rentables)) * 100
    if candidato <= 0:
        return Meseta("pico", mediana, p10, pct, len(v))
    cumple = int(mediana >= min_mediana * candidato) + int(pct >= min_rentables * 100)
    clase: Clase = ("pico", "ladera", "meseta")[cumple]
    return Meseta(clase, mediana, p10, pct, len(v))
