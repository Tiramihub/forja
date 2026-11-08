"""Las 20 estrategias de referencia de la paridad (plan de la fase 3, §6): son válidas,
operan y, entre todas, cubren todos los nodos que se pueden exportar."""

from pathlib import Path

import pytest

from core.graph.catalogo import CATALOGO
from core.graph.migrar import cargar_fichero

ESTRATEGIAS = sorted((Path(__file__).parent / "estrategias").glob("*.json"))
NO_EXPORTABLES = {"filtro.azar"}  # solo sirve para calibrar la suite


def test_son_al_menos_20_y_validas() -> None:
    # 20 de la fase 3 y una más por cada familia nueva de nodos (plan de la fase 5, respuesta 6).
    assert len(ESTRATEGIAS) >= 20
    for f in ESTRATEGIAS:
        g = cargar_fichero(f)
        assert g.timeframe == "H1" and g.simbolo_por_defecto in ("XAUUSD", "EURUSD"), f.name


def test_cubren_todos_los_nodos() -> None:
    usados = {n.tipo for f in ESTRATEGIAS for n in cargar_fichero(f).nodos}
    # Los de gestión no van aquí: un gestor no opera solo (tests/paridad/test_gestor_real.py).
    nodos = {t for t in CATALOGO.tipos() if not t.startswith(("fuente.", "gestion."))}
    assert nodos - NO_EXPORTABLES - usados == set()


@pytest.mark.parametrize("tipo", ["orden.mercado", "orden.stop", "orden.limite"])
def test_cubren_los_tipos_de_orden(tipo: str) -> None:
    assert any(n.tipo == tipo for f in ESTRATEGIAS for n in cargar_fichero(f).nodos)
