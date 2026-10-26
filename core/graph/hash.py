"""JSON canónico y hashes del grafo.

- JSON canónico: claves ordenadas, sin espacios, números con `repr` de Python (un float
  entero se escribe como entero: 2.0 -> 2) y nodos ordenados por id.
- `hash_logica`: sin `nombre`, `propietario`, ni `nota`/`posicion` de los nodos. Va al
  registro de pruebas.
- `hash_completo`: todo, para versionar.
- `hash_familia`: como el de lógica, sin los valores de los parámetros optimizables (sus
  rangos se quedan). Agrupa variantes para el PBO (ADR-0007) y la N del Deflated Sharpe.

Los hashes se calculan sobre el grafo que devuelve `cargar()`, ya normalizado.
"""

import hashlib
import json
from typing import Any, Literal

from core.graph.esquema import Grafo

Modo = Literal["completo", "logica", "familia"]


def _numeros(obj: Any) -> Any:
    if isinstance(obj, bool):
        return obj
    if isinstance(obj, float) and obj.is_integer():
        return int(obj)
    if isinstance(obj, dict):
        return {k: _numeros(v) for k, v in obj.items()}
    if isinstance(obj, list | tuple):
        return [_numeros(v) for v in obj]
    return obj


def json_canonico(obj: Any) -> str:
    return json.dumps(
        _numeros(obj), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )


def forma(grafo: Grafo, modo: Modo) -> dict[str, Any]:
    """Diccionario que se hashea en cada modo."""
    d: dict[str, Any] = grafo.model_dump(mode="json")
    d["nodos"] = sorted(d["nodos"], key=lambda n: n["id"])
    if modo == "completo":
        return d
    d.pop("nombre")
    d.pop("propietario")
    for n in d["nodos"]:
        n.pop("nota")
        n.pop("posicion")
        if modo == "familia":
            for p in n["params"].values():
                if p.get("optimizable"):
                    p.pop("valor")
    return d


def _sha256(d: dict[str, Any]) -> str:
    return hashlib.sha256(json_canonico(d).encode("utf-8")).hexdigest()


def hash_logica(grafo: Grafo) -> str:
    return _sha256(forma(grafo, "logica"))


def hash_completo(grafo: Grafo) -> str:
    return _sha256(forma(grafo, "completo"))


def hash_familia(grafo: Grafo) -> str:
    return _sha256(forma(grafo, "familia"))
