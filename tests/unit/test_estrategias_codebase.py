"""Los grafos de los EA de la Code Base (`docs/fondeo/codebase/`) salen tal cual del script que los
reconstruye y pasan la validación del grafo: una sola fuente de verdad."""

import json
from pathlib import Path

import pytest

from core.graph.migrar import cargar_fichero
from scripts.estrategias_codebase import DESTINO, ESTRATEGIAS


@pytest.mark.parametrize("nombre", sorted(ESTRATEGIAS))
def test_el_fichero_es_el_del_script(nombre: str) -> None:
    ruta: Path = DESTINO / f"{nombre}.json"
    assert json.loads(ruta.read_text(encoding="utf-8")) == ESTRATEGIAS[nombre]
    cargar_fichero(ruta)  # valida
