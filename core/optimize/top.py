"""Top 5 diverso (§8): el mejor de cada grupo de candidatos cercanos, para no entregar cinco
vecinos del mismo pico."""

import math

from core.optimize.espacio import Espacio, Indice


def mismo_grupo(e: Espacio, a: Indice, b: Indice, radio: float = 0.10, pasos: int = 2) -> bool:
    """En cada parámetro numérico, a menos de ±`pasos` (la vecindad de la meseta) o del
    `radio` de su rango, lo que sea mayor; en las opciones, el mismo candidato."""
    for i, j, d in zip(a, b, e.dims, strict=True):
        if not d.numerica:
            if i != j:
                return False
            continue
        tolerancia = max(pasos, math.ceil(radio * (len(d.valores) - 1)))
        if abs(i - j) > tolerancia:
            return False
    return True


def top_diverso(
    e: Espacio, candidatos: list[tuple[Indice, float]], k: int = 5, radio: float = 0.10
) -> list[Indice]:
    """Recorre los candidatos de mejor a peor (a igualdad, por índice) y se queda con los
    que no caen en el grupo de uno ya elegido."""
    mejor: dict[Indice, float] = {}
    for idx, p in candidatos:
        if idx not in mejor or p > mejor[idx]:
            mejor[idx] = p
    elegidos: list[Indice] = []
    for idx in sorted(mejor, key=lambda x: (-mejor[x], x)):
        if all(not mismo_grupo(e, idx, y, radio) for y in elegidos):
            elegidos.append(idx)
            if len(elegidos) == k:
                break
    return elegidos
