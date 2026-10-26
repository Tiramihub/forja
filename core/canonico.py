"""JSON canónico y su sha256: la única forma de hashear estructuras en Forja.

Claves ordenadas, sin espacios, UTF-8 y números con `repr` de Python. Un float entero se
escribe como entero (2.0 -> 2), para que dos valores iguales den el mismo hash.
"""

import hashlib
import json
from typing import Any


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


def sha256_canonico(obj: Any) -> str:
    return hashlib.sha256(json_canonico(obj).encode("utf-8")).hexdigest()
