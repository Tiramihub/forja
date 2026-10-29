"""Comandos `forja version` y `forja validar-grafo`."""

import subprocess
import sys
from pathlib import Path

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


def test_datos_importar_calidad_listar(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    vault = tmp_path / "vault" / "data_m15_otros"
    vault.mkdir(parents=True)
    filas = ["timestamp,open,high,low,close,volume"]
    filas += [
        f"2024-01-08 1{h}:{m:02d}:00+00:00,2000,2001,1999,2000.5,1.0"
        for h in range(4)
        for m in (0, 15, 30, 45)
    ]
    (vault / "XAUUSD_2024_bid.csv").write_text("\n".join(filas) + "\n", encoding="utf-8")
    monkeypatch.setenv("FORJA_DUKASCOPY", str(tmp_path / "vault"))
    monkeypatch.setenv("FORJA_DATA_STORE", str(tmp_path / "almacen"))
    assert main(["datos", "importar", "--fuente", "dukascopy", "--simbolo", "xauusd"]) == 0
    salida = capsys.readouterr().out
    assert "XAUUSD M15: dataset" in salida
    dataset_id = salida.split("dataset ")[1].split(",")[0]
    # Importar otra vez el mismo contenido no duplica.
    assert main(["datos", "importar", "--fuente", "dukascopy", "--simbolo", "XAUUSD"]) == 0
    assert "ya está en el almacén" in capsys.readouterr().out
    assert main(["datos", "calidad", dataset_id]) == 0
    assert '"filas": 16' in capsys.readouterr().out
    assert main(["datos", "listar"]) == 0
    assert dataset_id in capsys.readouterr().out
    assert main(["datos", "calidad", "0" * 16]) == 2
    assert main(["datos", "importar", "--fuente", "dukascopy", "--simbolo", "NADA"]) == 2
    assert main(["datos", "importar", "--fuente", "binance", "--simbolo", "BTCUSDT"]) == 2
