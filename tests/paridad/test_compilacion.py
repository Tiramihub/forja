"""Compilación de verdad con MetaEditor (marca `mt5`): necesita el terminal del PC y no corre
en la CI (ADR-0009). Se lanza con `uv run pytest -m mt5`."""

from pathlib import Path

import pytest

from core.graph.migrar import cargar_fichero
from core.mql.generador import generar
from core.mql.terminal import ErrorCompilacionMql, compilar, hay_terminal

pytestmark = [
    pytest.mark.mt5,
    pytest.mark.skipif(not hay_terminal(), reason="no hay MetaEditor en este PC"),
]

ESTRATEGIAS = Path(__file__).parent / "estrategias"
CUBIERTAS = ["01_cruce_ema"]  # crece con los pasos 4 y 5 del plan


@pytest.mark.parametrize("nombre", CUBIERTAS)
def test_compila_sin_errores_ni_advertencias(nombre: str, tmp_path: Path) -> None:
    g = cargar_fichero(ESTRATEGIAS / f"{nombre}.json")
    c = compilar(generar(g), f"prueba-{g.id}", tmp_path)
    assert c.ex5.stat().st_size > 0 and c.mq5.exists()
    assert "0 errors, 0 warnings" in c.registro


def test_un_error_bloquea_la_entrega(tmp_path: Path) -> None:
    with pytest.raises(ErrorCompilacionMql, match="errores"):
        compilar("void OnTick() { esto_no_existe(); }\n", "prueba-error", tmp_path)
    assert not (tmp_path / "prueba-error.ex5").exists()
