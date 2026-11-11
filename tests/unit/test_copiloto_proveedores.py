"""Los proveedores del Copilot (ADR-0049), con lanzadores falsos: ni Claude Code ni Ollama."""

import json
import subprocess
from typing import Any

import pytest

from copiloto.proveedores import ClaudeCode, ConReserva, NoDisponible, Ollama, Respuesta

ESQUEMA = {"type": "object", "properties": {"valor": {"type": "integer"}}, "required": ["valor"]}


class Lanzador:
    def __init__(self, salida: dict[str, Any] | str, codigo: int = 0) -> None:
        self.salida = salida if isinstance(salida, str) else json.dumps(salida)
        self.codigo = codigo
        self.llamadas: list[dict[str, Any]] = []

    def __call__(self, cmd: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        self.llamadas.append({"cmd": cmd, **kw})
        return subprocess.CompletedProcess(cmd, self.codigo, self.salida, "")


BIEN = {"type": "result", "subtype": "success", "is_error": False, "result": '{"valor":2}',
        "structured_output": {"valor": 2}, "total_cost_usd": 0.03}  # fmt: skip


def test_claude_code_sin_herramientas_ni_clave(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "no-se-usa")
    lanzar = Lanzador(BIEN)
    r = ClaudeCode(ejecutable="claude", lanzar=lanzar).pedir("sistema", "hola", ESQUEMA)
    assert r.datos == {"valor": 2} and r.proveedor == "claude_code"
    assert r.modelo == "claude-opus-5-5" and r.coste_referencia_usd == 0.03
    llamada = lanzar.llamadas[0]
    cmd = llamada["cmd"]
    assert cmd[cmd.index("--tools") + 1] == ""
    assert "--no-session-persistence" in cmd and "--strict-mcp-config" in cmd
    assert cmd[cmd.index("--setting-sources") + 1] == ""  # sin el CLAUDE.md del usuario
    assert json.loads(cmd[cmd.index("--json-schema") + 1]) == ESQUEMA
    assert "ANTHROPIC_API_KEY" not in llamada["env"]  # nunca gasta dinero de la API
    assert llamada["input"] == "hola"


def test_claude_code_con_web_solo_busca_y_lee() -> None:
    lanzar = Lanzador(BIEN)
    ClaudeCode(ejecutable="claude", lanzar=lanzar).pedir("s", "m", ESQUEMA, web=True)
    cmd = lanzar.llamadas[0]["cmd"]
    assert cmd[cmd.index("--tools") + 1] == "WebSearch,WebFetch"
    assert cmd[cmd.index("--allowedTools") + 1] == "WebSearch,WebFetch"


@pytest.mark.parametrize(
    "salida",
    [
        {"type": "result", "subtype": "success", "is_error": True, "result": "límite de uso"},
        {"type": "result", "subtype": "error_max_turns", "is_error": False},
        {"type": "result", "subtype": "success", "is_error": False, "result": "sin esquema"},
        "no es JSON",
    ],
)
def test_claude_code_que_falla_no_esta_disponible(salida: dict[str, Any] | str) -> None:
    with pytest.raises(NoDisponible):
        ClaudeCode(ejecutable="claude", lanzar=Lanzador(salida, 1)).pedir("s", "m", ESQUEMA)


def test_claude_code_que_tarda_demasiado() -> None:
    def lento(cmd: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])

    with pytest.raises(NoDisponible, match="tardó"):
        ClaudeCode(ejecutable="claude", lanzar=lento, tiempo_max=1).pedir("s", "m", ESQUEMA)


def test_ollama_con_salida_estructurada() -> None:
    vistos: list[dict[str, Any]] = []

    def enviar(url: str, cuerpo: dict[str, Any] | None, tiempo: float) -> dict[str, Any]:
        vistos.append({"url": url, **(cuerpo or {})})
        return {"message": {"role": "assistant", "content": '{"valor": 3}'}}

    r = Ollama(enviar=enviar).pedir("sistema", "hola", ESQUEMA, web=True)
    assert r.datos == {"valor": 3} and r.proveedor == "ollama" and r.modelo == "gemma4:12b-it-qat"
    assert vistos[0]["url"].endswith("/api/chat") and vistos[0]["format"] == ESQUEMA
    assert "no busca en la web" in r.avisos[0]


class Falso:
    def __init__(self, nombre: str, falla: str | None = None) -> None:
        self.nombre, self.falla, self.veces = nombre, falla, 0

    def pedir(
        self, sistema: str, mensaje: str, esquema: dict[str, Any], *, web: bool = False
    ) -> Respuesta:
        self.veces += 1
        if self.falla:
            raise NoDisponible(self.falla)
        return Respuesta({"valor": 1}, self.nombre, f"modelo-{self.nombre}", 0.1)


def test_ollama_solo_si_claude_code_no_puede() -> None:
    claude, local = Falso("claude_code"), Falso("ollama")
    r = ConReserva(claude, local).pedir("s", "m", ESQUEMA)
    assert r.proveedor == "claude_code" and local.veces == 0 and not r.avisos
    caido = Falso("claude_code", "Claude Code: límite de uso")
    r = ConReserva(caido, local).pedir("s", "m", ESQUEMA)
    assert r.proveedor == "ollama" and "límite de uso" in r.avisos[0] and "más flojo" in r.avisos[0]
    with pytest.raises(NoDisponible, match="tampoco"):
        ConReserva(caido, Falso("ollama", "Ollama no responde")).pedir("s", "m", ESQUEMA)


def test_la_busqueda_web_tiene_mas_tiempo() -> None:
    lanzar = Lanzador(BIEN)
    cc = ClaudeCode(ejecutable="claude", lanzar=lanzar)
    cc.pedir("s", "m", ESQUEMA)
    cc.pedir("s", "m", ESQUEMA, web=True)
    assert [x["timeout"] for x in lanzar.llamadas] == [cc.tiempo_max, cc.tiempo_max_web]
    assert cc.tiempo_max_web > cc.tiempo_max
