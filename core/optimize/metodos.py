"""Métodos de búsqueda (§8): rejilla completa, Sobol y genética propia.

Todos son deterministas con su semilla. La genética no usa DEAP (sin ruedas para Python
3.14; pregunta 2 del plan de la Fase 2).
"""

import itertools
from collections.abc import Callable, Iterator

import numpy as np

from core.optimize.espacio import Espacio, Indice

Puntuar = Callable[[list[Indice]], list[float]]


def rejilla(e: Espacio) -> Iterator[Indice]:
    yield from itertools.product(*(range(len(d.valores)) for d in e.dims))


def sobol(e: Espacio, n: int, semilla: int) -> list[Indice]:
    """`n` combinaciones distintas de una secuencia de Sobol aleatorizada, redondeadas a la
    rejilla. Si el espacio tiene `n` o menos, lo devuelve entero."""
    if e.tamano <= n:
        return list(rejilla(e))
    if not e.dims:
        return [()]
    from scipy.stats import qmc  # aquí: importar scipy cuesta ~2 s en cada proceso

    lens = np.array([len(d.valores) for d in e.dims])
    gen = qmc.Sobol(d=len(e.dims), scramble=True, rng=np.random.default_rng(semilla))
    vistos: dict[Indice, None] = {}
    # Potencias de 2 (el balance de la secuencia). Más de dos seguidas no lo serían, y scipy no
    # las admite.
    for _ in range(2):
        u = gen.random_base2(max(6, int(np.ceil(np.log2(2 * n)))))
        for fila in np.minimum((u * lens).astype(np.int64), lens - 1):
            vistos.setdefault(tuple(int(x) for x in fila), None)
            if len(vistos) == n:
                return list(vistos)
    # El espacio es apenas mayor que n: lo que falte sale de la propia rejilla.
    resto = [x for x in rejilla(e) if x not in vistos]
    orden = np.random.default_rng([semilla, 2]).permutation(len(resto))
    return [*vistos, *(resto[i] for i in orden[: n - len(vistos)])]


def genetica(
    e: Espacio,
    puntuar: Puntuar,
    presupuesto: int,
    semilla: int,
    *,
    poblacion: int = 40,
    elite: int = 2,
    torneo: int = 3,
    p_mutacion: float = 0.25,
) -> dict[Indice, float]:
    """Torneo, cruce uniforme, mutación de ±1-2 pasos y élite. Puntúa cada generación de
    una vez (para el paralelismo) y nunca evalúa dos veces la misma combinación. Devuelve
    todo lo evaluado, en orden de evaluación."""
    rng = np.random.Generator(np.random.PCG64(semilla))
    lens = np.array([len(d.valores) for d in e.dims], np.int64)
    vistos: dict[Indice, float] = {}
    presupuesto = min(presupuesto, e.tamano)

    def evaluar(lote: list[Indice]) -> None:
        nuevos = list(dict.fromkeys(x for x in lote if x not in vistos))
        nuevos = nuevos[: presupuesto - len(vistos)]
        if nuevos:
            vistos.update(zip(nuevos, puntuar(nuevos), strict=True))

    inicial = sobol(e, min(poblacion, presupuesto), semilla)
    evaluar(inicial)
    pob = list(inicial)
    intentos = 0
    while len(vistos) < presupuesto and intentos < 50:
        pob.sort(key=lambda x: -vistos[x])
        hijos: list[Indice] = list(pob[:elite])
        while len(hijos) < poblacion:
            a, b = (_torneo(pob, vistos, torneo, rng) for _ in range(2))
            mascara = rng.random(len(lens)) < 0.5
            h = np.where(mascara, a, b)
            muta = rng.random(len(lens)) < p_mutacion
            salto = rng.choice(np.array([-2, -1, 1, 2]), len(lens))
            h = np.clip(h + muta * salto, 0, lens - 1)
            hijos.append(tuple(int(x) for x in h))
        antes = len(vistos)
        evaluar(hijos)
        intentos = intentos + 1 if len(vistos) == antes else 0
        pob = list(dict.fromkeys(x for x in hijos if x in vistos))
    return vistos


def _torneo(
    pob: list[Indice], vistos: dict[Indice, float], k: int, rng: np.random.Generator
) -> np.ndarray:
    elegidos = rng.choice(len(pob), size=min(k, len(pob)), replace=False)
    mejor = max((pob[i] for i in elegidos), key=lambda x: vistos[x])
    return np.array(mejor, np.int64)
