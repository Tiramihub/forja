"""JSON canónico y hashes del grafo.

- JSON canónico: claves ordenadas, sin espacios, números con `repr` de Python (un float
  entero se escribe como entero: 2.0 -> 2) y nodos ordenados por id.
- `hash_logica`: sin `schema_version`, `nombre`, `propietario`, ni `nota`/`posicion` de
  los nodos. Va al registro de pruebas. La versión del formato no es lógica: migrar un
  grafo no cambia su identidad en el registro.
- Los campos de una opción que no se usan (`optimizable` falso, sin `candidatos`) no entran
  en ningún hash, así que el grafo 1.1 da los mismos hashes que daba el 1.0 (ADR-0024).
- `hash_completo`: todo, para versionar.
- `hash_familia`: la estructura del grafo, sin el `id`, el símbolo por defecto, la
  justificación sin stop ni el valor de ningún parámetro, fijo u optimizable (ADR-0027). Los
  rangos y los candidatos se quedan. Agrupa variantes para el PBO (ADR-0007) y la N del
  Deflated Sharpe: probar a mano otro valor, o el mismo grafo con otro nombre, suma a la
  misma N.

Los hashes se calculan sobre el grafo que devuelve `cargar()`, ya normalizado.
"""

from typing import Any, Literal

from core.canonico import json_canonico, sha256_canonico
from core.graph.esquema import Grafo

__all__ = ["forma", "hash_completo", "hash_familia", "hash_logica", "json_canonico"]

Modo = Literal["completo", "logica", "familia"]


def forma(grafo: Grafo, modo: Modo) -> dict[str, Any]:
    """Diccionario que se hashea en cada modo."""
    d: dict[str, Any] = grafo.model_dump(mode="json")
    d["nodos"] = sorted(d["nodos"], key=lambda n: n["id"])
    for n in d["nodos"]:
        # Sin modelo congelado (ADR-0043), el nodo da los hashes de siempre.
        if n.get("modelo") is None or modo == "familia":
            n.pop("modelo", None)
        for p in n["params"].values():
            if "candidatos" in p and p["candidatos"] is None:
                del p["candidatos"]
                if not p["optimizable"]:
                    del p["optimizable"]
    # El lienzo (ADR-0039): sin él, el hash completo de siempre; nunca en la lógica ni la familia.
    if d.get("lienzo") is None or modo != "completo":
        d.pop("lienzo", None)
    if modo == "completo":
        return d
    d.pop("schema_version")
    d.pop("nombre")
    d.pop("propietario")
    for n in d["nodos"]:
        n.pop("nota")
        n.pop("posicion")
        if modo == "familia":
            for p in n["params"].values():
                p.pop("valor")
    if modo == "familia":
        for campo in ("id", "simbolo_por_defecto", "excepcion_sin_stop"):
            d.pop(campo, None)
    return d


def hash_logica(grafo: Grafo) -> str:
    return sha256_canonico(forma(grafo, "logica"))


def hash_completo(grafo: Grafo) -> str:
    return sha256_canonico(forma(grafo, "completo"))


def hash_familia(grafo: Grafo) -> str:
    return sha256_canonico(forma(grafo, "familia"))
