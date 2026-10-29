"""Importadores de fuentes externas al formato canónico (docs/datos.md)."""

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Importado:
    tabla: Any  # pa.Table canónica
    origen: list[tuple[str, str]]  # (ruta, sha256) de cada fichero leído
    informe: dict[str, Any] = field(default_factory=dict)


def sha256_fichero(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()
