"""Auto-Pro (ADR-0019): barrido grueso → fino y exclusiones.

**Barrido.**
1. **Grueso.** Una rejilla con como mucho 8 valores por parámetro numérico (con los dos
   extremos) y todas las opciones.
2. **Mesetas.** En esa rejilla, cada punto se puntúa por el percentil 10 de sus vecinos
   gruesos (los que caen fuera del rango cuentan como malos, ADR-0026). Se eligen las 3
   mejores con el Top diverso.
3. **Fino.** Alrededor de cada una, todos los valores de la rejilla original entre sus dos
   vecinos gruesos.

Las dos fases van dentro del presupuesto y cuentan en el registro. Después, el optimizador
sigue como con cualquier método: vecindad de los finalistas, meseta y Top 5.

**Exclusiones.** Son parámetros del grafo, así que cuentan como pruebas:
- **días:** un `filtro.dia_semana` nuevo, con optimizables los días que tienen barras;
- **horas:** un `filtro.horario` nuevo con la hora de inicio y la de fin optimizables;
- **lados:** la `direccion` de cada orden, optimizable entre los lados que admite.

Los dos filtros se combinan con la señal de cada orden. El grafo por defecto no excluye
nada.
"""

import itertools
from collections.abc import Callable
from typing import Any

import numpy as np

from core.data.tiempo import DIAS_SEMANA
from core.graph.esquema import Grafo
from core.graph.migrar import cargar
from core.optimize.espacio import Dimension, Espacio, Indice
from core.optimize.meseta import fuera_del_rango, vecinos
from core.optimize.top import top_diverso

EXCLUSIONES = frozenset({"dias", "horas", "lados"})
VALORES_GRUESOS = 8
MESETAS_FINAS = 3


def indices_gruesos(n: int, maximo: int) -> list[int]:
    """Hasta `maximo` índices repartidos de 0 a n − 1, con los dos extremos."""
    if n <= maximo:
        return list(range(n))
    return sorted({round(float(x)) for x in np.linspace(0, n - 1, maximo)})


def _ejes(e: Espacio, maximo: int) -> list[list[int]]:
    return [
        indices_gruesos(len(d.valores), maximo) if d.numerica else list(range(len(d.valores)))
        for d in e.dims
    ]


def rejilla_gruesa(e: Espacio, maximo: int = VALORES_GRUESOS) -> list[Indice]:
    return [tuple(x) for x in itertools.product(*_ejes(e, maximo))]


def _muestra(xs: list[Indice], n: int, rng: np.random.Generator) -> list[Indice]:
    if len(xs) <= n:
        return xs
    elegidos = rng.choice(len(xs), size=n, replace=False)
    return [xs[i] for i in sorted(elegidos)]


def barrido(
    e: Espacio,
    puntuar: Callable[[list[Indice]], list[float]],
    presupuesto: int,
    semilla: int,
    valores_gruesos: int = VALORES_GRUESOS,
    mesetas: int = MESETAS_FINAS,
) -> None:
    """La búsqueda del Auto-Pro: evalúa (con `puntuar`) la rejilla gruesa y la fina alrededor
    de sus mejores mesetas, sin pasar del presupuesto."""
    rng = np.random.default_rng([semilla, 9])
    ejes = _ejes(e, valores_gruesos)
    gruesa = Espacio(
        tuple(
            Dimension(d.nodo, d.param, tuple(d.valores[i] for i in eje), d.numerica)
            for d, eje in zip(e.dims, ejes, strict=True)
        ),
        tuple(0 for _ in e.dims),
    )

    def fino(x: Indice) -> Indice:
        return tuple(eje[i] for eje, i in zip(ejes, x, strict=True))

    # 1. Rejilla gruesa (si no cabe en la mitad del presupuesto, una muestra de ella).
    puntos = _muestra(
        list(itertools.product(*(range(len(eje)) for eje in ejes))), presupuesto // 2 or 1, rng
    )
    puntos = [tuple(x) for x in puntos]
    notas = dict(zip(puntos, puntuar([fino(x) for x in puntos]), strict=True))

    # 2. Las mejores mesetas de la rejilla gruesa.
    p10: list[tuple[Indice, float]] = []
    for x in puntos:
        vs = [notas[v] for v in vecinos(gruesa, x, rng, aleatorios=0) if v in notas]
        vs += [0.0] * fuera_del_rango(gruesa, x)
        p10.append((x, float(np.percentile(vs, 10)) if vs else notas[x]))
    p10.sort(key=lambda t: (-t[1], -notas[t[0]], t[0]))
    centros = top_diverso(gruesa, p10, mesetas)

    # 3. Rejilla fina alrededor de cada una, con lo que queda del presupuesto.
    hechos = {fino(x) for x in puntos}
    resto = max(0, presupuesto - len(hechos))
    for k, c in enumerate(centros):
        rangos = []
        for d, eje, i in zip(e.dims, ejes, c, strict=True):
            if d.numerica:
                rangos.append(range(eje[max(i - 1, 0)], eje[min(i + 1, len(eje) - 1)] + 1))
            else:
                rangos.append(range(eje[i], eje[i] + 1))
        nuevos = [x for x in itertools.product(*rangos) if x not in hechos]
        cupo = resto // (len(centros) - k) if len(centros) > k else 0
        nuevos = _muestra([tuple(x) for x in nuevos], cupo, rng)
        if nuevos:
            puntuar(nuevos)
            hechos.update(nuevos)
            resto -= len(nuevos)


# --- exclusiones ------------------------------------------------------------------


def _opt(valor: Any, minimo: Any, maximo: Any) -> dict[str, Any]:
    return {"valor": valor, "min": minimo, "max": maximo, "paso": 1, "optimizable": True}


def con_exclusiones(
    grafo: Grafo, exclusiones: set[str], dias: tuple[str, ...] = DIAS_SEMANA
) -> Grafo:
    """El grafo con las exclusiones pedidas como parámetros optimizables. `dias`: los que
    se optimizan, los que tienen barras. Excluir un día sin datos no cambia nada, pero
    sumaría pruebas."""
    desconocidas = set(exclusiones) - EXCLUSIONES
    if desconocidas:
        raise ValueError(f"exclusión desconocida: {', '.join(sorted(desconocidas))}")
    if not exclusiones:
        return grafo
    datos = grafo.model_dump(mode="json", exclude_none=True)
    nodos: list[dict[str, Any]] = datos["nodos"]
    filtros = []
    if "dias" in exclusiones:
        nodos.append(
            {
                "id": "excl_dias",
                "tipo": "filtro.dia_semana",
                "params": {
                    d: {"valor": "operar", "optimizable": True, "candidatos": ["operar", "excluir"]}
                    if d in dias
                    else {"valor": "operar"}
                    for d in DIAS_SEMANA
                },
            }
        )
        filtros.append("excl_dias")
    if "horas" in exclusiones:
        nodos.append(
            {
                "id": "excl_horas",
                "tipo": "filtro.horario",
                "params": {"desde_hora": _opt(0, 0, 23), "hasta_hora": _opt(24, 1, 24)},
            }
        )
        filtros.append("excl_horas")
    if len(filtros) == 2:
        nodos.append(
            {"id": "excl", "tipo": "logica.y", "entradas": {"a": filtros[0], "b": filtros[1]}}
        )
    filtro = "excl" if len(filtros) == 2 else (filtros[0] if filtros else None)

    for n in list(nodos):
        if not n["tipo"].startswith("orden."):
            continue
        if filtro is not None:
            y = f"excl_y_{n['id']}"
            nodos.append(
                {
                    "id": y,
                    "tipo": "logica.y",
                    "entradas": {"a": n["entradas"]["senal"], "b": filtro},
                }
            )
            n["entradas"]["senal"] = y
        if "lados" in exclusiones:
            if n["tipo"] == "orden.mercado":
                lados = ["largo", "corto"]  # «ambos» es para las pendientes (OCO)
            else:  # cada lado necesita su nivel
                lados = [x for x in ("largo", "corto") if f"nivel_{x}" in n["entradas"]]
                lados += ["ambos"] if len(lados) == 2 else []
            actual = n.get("params", {}).get("direccion", {}).get("valor", "largo")
            if len(lados) >= 2 and actual in lados:
                n.setdefault("params", {})["direccion"] = {
                    "valor": actual,
                    "optimizable": True,
                    "candidatos": lados,
                }
    return cargar(datos)
