import json
from pathlib import Path
from typing import Any

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


def leer_grafo(nombre: str) -> dict[str, Any]:
    datos: dict[str, Any] = json.loads((FIXTURES / "grafos" / nombre).read_text(encoding="utf-8"))
    return datos


@pytest.fixture
def grafo_valido() -> dict[str, Any]:
    return leer_grafo("valido_cruce_ema.json")
