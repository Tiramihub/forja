"""Claude Code y Ollama de verdad (ADR-0049). Se lanzan con `uv run pytest -m ia tests/ia`."""

import shutil

import pytest

from copiloto.proveedores import ClaudeCode, NoDisponible, Ollama

pytestmark = pytest.mark.ia

ESQUEMA = {
    "type": "object",
    "properties": {"suma": {"type": "integer"}, "explicacion": {"type": "string"}},
    "required": ["suma", "explicacion"],
    "additionalProperties": False,
}
SISTEMA = "Respondes en español, solo con el JSON del esquema."


@pytest.mark.skipif(shutil.which("claude") is None, reason="Claude Code no está instalado")
def test_claude_code_responde_con_el_esquema() -> None:
    r = ClaudeCode().pedir(SISTEMA, "¿Cuánto es 17 + 25?", ESQUEMA)
    assert r.proveedor == "claude_code" and r.datos["suma"] == 42


def test_ollama_responde_con_el_esquema() -> None:
    try:
        r = Ollama().pedir(SISTEMA, "¿Cuánto es 17 + 25?", ESQUEMA)
    except NoDisponible as e:
        pytest.skip(str(e))
    assert r.proveedor == "ollama" and r.datos["suma"] == 42
