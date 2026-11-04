"""Nodos de gestión de operaciones manuales (ADR-0019, plan de la fase 3 §9).

Llevan las posiciones abiertas del símbolo sin abrir ninguna: las manuales (mágico 0) o las de un
mágico dado. Un grafo con ellos es un «gestor»: no lleva órdenes, y el motor no puede simularlo,
porque no tiene operaciones manuales que gestionar. Solo se exporta.
"""

from core.graph.catalogo import Catalogo, EspecParam, TipoNodo


def _magico() -> EspecParam:
    return EspecParam(
        tipo="int",
        min=0,
        max=2_147_483_647,
        por_defecto=0,
        descripcion="Mágico de las posiciones que lleva; 0 = las abiertas a mano",
    )


def _unidad() -> EspecParam:
    return EspecParam(
        tipo="opcion",
        opciones=("precio", "puntos"),
        por_defecto="precio",
        descripcion="Unidad de la distancia",
    )


def _numero(minimo: float, maximo: float, defecto: float | None = None) -> EspecParam:
    return EspecParam(tipo="float", min=minimo, max=maximo, por_defecto=defecto)


def _nodos() -> list[TipoNodo]:
    return [
        TipoNodo(
            tipo="gestion.stop",
            categoria="gestion",
            params={"distancia": _numero(1e-9, 1e9), "unidad": _unidad(), "magico": _magico()},
            descripcion="Pone un stop a esa distancia a la posición que no lleva ninguno.",
        ),
        TipoNodo(
            tipo="gestion.objetivo",
            categoria="gestion",
            params={"distancia": _numero(1e-9, 1e9), "unidad": _unidad(), "magico": _magico()},
            descripcion="Pone un objetivo a esa distancia a la posición que no lleva ninguno.",
        ),
        TipoNodo(
            tipo="gestion.trailing",
            categoria="gestion",
            params={
                "multiplo": _numero(0.1, 100.0),
                "periodo_atr": EspecParam(tipo="int", min=1, max=1_000, por_defecto=14),
                "magico": _magico(),
            },
            descripcion="El stop sigue al cierre de cada barra a un múltiplo del ATR.",
        ),
        TipoNodo(
            tipo="gestion.breakeven",
            categoria="gestion",
            params={
                "activar_r": _numero(0.1, 100.0, 1.0),
                "margen_r": _numero(0.0, 10.0, 0.0),
                "magico": _magico(),
            },
            descripcion="Lleva el stop a la entrada (+ margen) al llegar a N R.",
        ),
        TipoNodo(
            tipo="gestion.parcial",
            categoria="gestion",
            params={
                "fraccion": _numero(0.01, 0.99, 0.5),
                "objetivo_r": _numero(0.1, 100.0, 1.0),
                "magico": _magico(),
            },
            descripcion="Cierra una fracción de la posición al llegar a N R.",
        ),
    ]


def registrar(c: Catalogo) -> None:
    for nodo in _nodos():
        c.registrar(nodo)
    c.marcar_exportables(n.tipo for n in _nodos())
