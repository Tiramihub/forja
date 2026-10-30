"""Regresión cruzada con el oráculo de la nota 86 (ADR-0011): T12, T13 y T34 ejecutadas en
Forja sobre los mismos datos dan las mismas operaciones que `nota86/techain.py`.

Es local: necesita los datasets importados de Dukascopy en `data_store/`. En la CI se salta.
El oráculo está en `tests/fixtures/oraculo/` (scripts/oraculo_nota86.py).
"""

import pytest

from core.data.almacen import Almacen
from core.flujos.descarga import PREFIJO_NOTA
from tests.oraculo.comparar import RAIZ, REGLAS, comparar

ALMACEN = Almacen(RAIZ / "data_store")
DISPONIBLES = {
    s
    for m in ALMACEN.listar()
    if m.fuente == "dukascopy" and not (m.nota or "").startswith(PREFIJO_NOTA)
    for s in m.simbolos
}


@pytest.mark.parametrize("regla", sorted(REGLAS))
def test_oraculo(regla: str) -> None:
    simbolo, _ = REGLAS[regla]
    if simbolo not in DISPONIBLES:
        pytest.skip(f"falta el dataset de {simbolo} (forja datos importar)")
    c = comparar(regla, ALMACEN)
    assert c.oraculo > 1000
    assert not c.solo_oraculo, f"{len(c.solo_oraculo)} operaciones solo en el oráculo"
    assert not c.solo_forja, f"{len(c.solo_forja)} operaciones solo en Forja"
    assert not c.distintas, c.distintas[:5]
    assert c.coinciden == c.oraculo == c.forja
