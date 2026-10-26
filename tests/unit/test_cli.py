"""Comandos `forja version` y `forja validar-grafo`."""

import subprocess
import sys

import pytest

import core
from cli.main import main
from tests.conftest import FIXTURES


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["version"]) == 0
    salida = capsys.readouterr().out
    assert f"forja {core.__version__}" in salida
    assert f"motor {core.MOTOR_VERSION}" in salida


def test_validar_grafo_valido(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["validar-grafo", str(FIXTURES / "grafos" / "valido_cruce_ema.json")]) == 0
    salida = capsys.readouterr().out
    assert "válido" in salida
    assert "hash_logica" in salida and "hash_familia" in salida


def test_validar_grafo_invalido(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["validar-grafo", str(FIXTURES / "grafos" / "invalido_G08.json")]) == 1
    assert "G08" in capsys.readouterr().err


def test_validar_grafo_no_existe(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["validar-grafo", "no/existe.json"]) == 2
    assert "no existe" in capsys.readouterr().err


def test_sin_comando(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        main([])


def test_ejecutable_instalado() -> None:
    """El script `forja` del entorno uv arranca."""
    r = subprocess.run(
        [sys.executable, "-m", "cli.main", "version"], capture_output=True, text=True, check=False
    )
    assert r.returncode == 0, r.stderr
    assert "forja" in r.stdout
