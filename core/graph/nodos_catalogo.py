"""Nodos del catálogo de la fase 5 (plan de la fase 5, §3): lógica nueva, indicadores nativos y
calculados y los reconstruidos de StratOS con definición pública. Cada uno tiene su evaluador
(`core/engine/series_catalogo.py`), su golden en el tester, su prueba de lookahead y sus dos
plantillas MQL.
"""

from core.graph.catalogo import Catalogo, EspecParam, TipoNodo
from core.graph.tipos import TipoPuerto as P

EXPORTABLES = frozenset(
    {
        "logica.barras_desde",
        "logica.dentro_rango",
        "logica.retener",
        "matematica.absoluto",
        "matematica.min_max",
        "matematica.pendiente",
    }
)


def _int(minimo: int, maximo: int, defecto: int, desc: str = "") -> EspecParam:
    return EspecParam(tipo="int", min=minimo, max=maximo, por_defecto=defecto, descripcion=desc)


def _opcion(opciones: tuple[str, ...], defecto: str, desc: str = "") -> EspecParam:
    return EspecParam(tipo="opcion", opciones=opciones, por_defecto=defecto, descripcion=desc)


def registrar(c: Catalogo) -> None:
    for nodo in _nodos():
        c.registrar(nodo)
    c.marcar_exportables(EXPORTABLES)


def _nodos() -> list[TipoNodo]:
    return [
        # --- lógica y matemática ----------------------------------------------------------
        TipoNodo(
            tipo="matematica.absoluto",
            categoria="matematica",
            entradas={"serie": P.SERIE},
            salidas={"valor": P.SERIE},
            descripcion="Valor absoluto de la serie, barra a barra.",
        ),
        TipoNodo(
            tipo="matematica.min_max",
            categoria="matematica",
            entradas={"a": P.SERIE, "b": P.SERIE},
            salidas={"valor": P.SERIE},
            params={"operacion": _opcion(("min", "max"), "max")},
            descripcion="El menor o el mayor de a y b, barra a barra; sin uno de los dos, NaN.",
        ),
        TipoNodo(
            tipo="matematica.pendiente",
            categoria="matematica",
            entradas={"serie": P.SERIE},
            salidas={"valor": P.SERIE},
            params={"barras": _int(1, 1000, 5)},
            descripcion="Cuánto cambia la serie por barra: (x[t] − x[t−N]) / N.",
        ),
        TipoNodo(
            tipo="logica.dentro_rango",
            categoria="logica",
            entradas={"serie": P.SERIE, "bajo": P.SERIE, "alto": P.SERIE},
            salidas={"senal": P.SENAL},
            descripcion="Cierto si bajo ≤ serie ≤ alto; falso si falta alguno.",
        ),
        TipoNodo(
            tipo="logica.barras_desde",
            categoria="logica",
            entradas={"senal": P.SENAL},
            salidas={"valor": P.SERIE},
            params={"maximo": _int(1, 5000, 100, "Tope: más allá, vale esto")},
            descripcion=(
                "Barras desde la última vez que la señal fue cierta (0 en esa misma barra), con "
                "un tope: si no lo fue en las últimas «maximo» barras, vale «maximo». El tope "
                "hace que el EA lo calcule igual con las barras que tiene."
            ),
        ),
        TipoNodo(
            tipo="logica.retener",
            categoria="logica",
            entradas={"senal": P.SENAL},
            salidas={"senal": P.SENAL},
            params={"barras": _int(1, 1000, 3)},
            descripcion=(
                "Cierta si la señal lo fue en alguna de las últimas N barras, esta incluida."
            ),
        ),
    ]
