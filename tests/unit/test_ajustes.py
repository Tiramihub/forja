"""Ajustes de la instalación (core/ajustes.py)."""

import os
from pathlib import Path

import pytest

from core.ajustes import (
    MT5_POR_DEFECTO,
    Ajustes,
    ErrorAjustes,
    estado_mt5,
    guardar,
    leer,
    ruta_mt5,
)
from core.engine.motor import SLIPPAGE_VALOR, Config


def test_sin_fichero_son_los_de_por_defecto(tmp_path: Path) -> None:
    a = leer(tmp_path)
    assert a == Ajustes()
    assert (a.slippage, a.capital) == (Config().slippage, Config().capital)
    assert a.valor_slippage() == SLIPPAGE_VALOR[Config().slippage]


def test_guardar_y_leer(tmp_path: Path) -> None:
    a = Ajustes(ruta_mt5=r"E:\MT5", slippage="fijo", slippage_valor=2.0, capital=5000)
    guardar(tmp_path / "almacen", a)
    assert leer(tmp_path / "almacen") == a
    assert a.valor_slippage() == 2.0
    assert not list((tmp_path / "almacen").glob("*.tmp"))


def test_un_fichero_roto_falla_con_su_motivo(tmp_path: Path) -> None:
    (tmp_path / "ajustes.json").write_text('{"capital": -1}', encoding="utf-8")
    with pytest.raises(ErrorAjustes, match=r"ajustes\.json"):
        leer(tmp_path)
    (tmp_path / "ajustes.json").write_text("{", encoding="utf-8")
    with pytest.raises(ErrorAjustes):
        leer(tmp_path)


def test_sin_costes_no_es_un_ajuste() -> None:
    with pytest.raises(ValueError):
        Ajustes.model_validate({"sin_costes": True})
    with pytest.raises(ValueError):
        Ajustes(slippage_valor=-1)
    with pytest.raises(ValueError):
        Ajustes(ruta_mt5="   ")


def test_la_variable_de_entorno_manda(tmp_path: Path) -> None:
    assert ruta_mt5(tmp_path, {}) == (Path(MT5_POR_DEFECTO), "por_defecto")
    guardar(tmp_path, Ajustes(ruta_mt5=r"E:\MT5"))
    assert ruta_mt5(tmp_path, {}) == (Path(r"E:\MT5"), "ajustes")
    assert ruta_mt5(tmp_path, {"FORJA_MT5": r"F:\Otro"}) == (Path(r"F:\Otro"), "entorno")


def test_estado_mt5(tmp_path: Path) -> None:
    assert estado_mt5(tmp_path) == {"terminal": False, "metaeditor": False}
    (tmp_path / "MetaEditor64.exe").write_bytes(b"")
    assert estado_mt5(tmp_path) == {"terminal": False, "metaeditor": True}


def test_el_terminal_lee_la_ruta_en_cada_llamada(monkeypatch: pytest.MonkeyPatch) -> None:
    from core.mql import terminal

    monkeypatch.setenv("FORJA_MT5", r"X:\uno")
    assert terminal.mt5() == Path(r"X:\uno")
    monkeypatch.setenv("FORJA_MT5", r"X:\dos")
    assert terminal.mt5() == Path(r"X:\dos")
    monkeypatch.delenv("FORJA_MT5")
    assert terminal.mt5() == Path(MT5_POR_DEFECTO)


def test_el_cli_aplica_la_ruta_de_los_ajustes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from cli.config import aplicar_ajustes

    monkeypatch.setenv("FORJA_DATA_STORE", str(tmp_path))
    monkeypatch.delenv("FORJA_MT5", raising=False)
    assert aplicar_ajustes() is None and "FORJA_MT5" not in os.environ
    guardar(tmp_path, Ajustes(ruta_mt5=r"E:\MT5"))
    assert aplicar_ajustes() is None
    assert os.environ["FORJA_MT5"] == r"E:\MT5"
    monkeypatch.setenv("FORJA_MT5", r"F:\manda")
    assert aplicar_ajustes() is None
    assert os.environ["FORJA_MT5"] == r"F:\manda"
    monkeypatch.delenv("FORJA_MT5")
    (tmp_path / "ajustes.json").write_text("{", encoding="utf-8")
    assert aplicar_ajustes()
