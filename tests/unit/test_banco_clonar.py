"""Pruebas de las funciones puras de scripts/banco_clonar.py (sin red, textos inventados)."""

from __future__ import annotations

import pytest

from scripts.banco_clonar import (
    clasificar_tipo,
    decodificar,
    es_binario,
    es_fichero_licencia,
    licencia_cabecera,
    parsear_historial,
    reconocer_licencia,
)

MIT = "MIT License\n\nCopyright (c) 2024 Fulano\n\nPermission is hereby granted, free of charge, to"
GPL3 = "   GNU GENERAL PUBLIC LICENSE\n      Version 3, 29 June 2007\n"
GPL2 = "GNU GENERAL PUBLIC LICENSE\nVersion 2, June 1991\n"
AGPL = "GNU AFFERO GENERAL PUBLIC LICENSE\nVersion 3, 19 November 2007\n"
LGPL = (
    "GNU LESSER GENERAL PUBLIC LICENSE\nVersion 3, 29 June 2007\n... GNU General Public License ..."
)
APACHE = "Apache License\nVersion 2.0, January 2004\nhttp://www.apache.org/licenses/"
BSD3 = "Redistribution and use in source and binary forms, with or without ... Neither the name of"


@pytest.mark.parametrize(
    ("texto", "esperada"),
    [
        (MIT, "MIT"),
        (GPL3, "GPL-3.0"),
        (GPL2, "GPL-2.0"),
        (AGPL, "AGPL-3.0"),
        (LGPL, "LGPL-3.0"),
        (APACHE, "Apache-2.0"),
        (BSD3, "BSD-3-Clause"),
        ("Hecho por mí. Úsalo como quieras.", None),
        ("", None),
    ],
)
def test_reconocer_licencia(texto: str, esperada: str | None) -> None:
    assert reconocer_licencia(texto) == esperada


def test_gpl_que_cita_la_lgpl_al_final_sigue_siendo_gpl() -> None:
    texto = GPL3 + "\n... use the GNU Lesser General Public License instead ..."
    assert reconocer_licencia(texto) == "GPL-3.0"


@pytest.mark.parametrize(
    ("nombre", "esperado"),
    [
        ("a.ex4", True), ("A.EX5", True), ("x.dll", True), ("setup.exe", True), ("lib.so", True),
        ("lib.dylib", True), ("run.bat", True), ("run.cmd", True), ("x.ps1", True), ("p.scr", True),
        ("i.msi", True), ("t.jar", True), ("bot.mq5", False), ("lib.py", False),
        ("README.md", False),
        ("carpeta/sub/robot.EX4", True),
    ],
)  # fmt: skip
def test_es_binario(nombre: str, esperado: bool) -> None:
    assert es_binario(nombre) is esperado


def test_clasificar_ea_indicador_include() -> None:
    ea = "void OnTick(){ trade.Buy(0.1); }"
    assert clasificar_tipo("a.mq5", ea) == "ea"
    assert (
        clasificar_tipo("a.mq4", "void OnTick(){ OrderSend(Symbol(),OP_BUY,1,Ask,3,0,0); }") == "ea"
    )
    assert clasificar_tipo("i.mq5", "int OnCalculate(const int n){ return n; }") == "indicador"
    assert clasificar_tipo("l.mqh", "class A{};") == "include"
    assert clasificar_tipo("s.mq5", "void OnStart(){}") == "otro"
    assert clasificar_tipo("x.py", "print(1)") == "python"
    assert clasificar_tipo("n.ipynb", "{}") == "cuaderno"


def test_ontick_sin_ordenes_no_es_ea_y_los_comentarios_no_cuentan() -> None:
    assert clasificar_tipo("a.mq5", "void OnTick(){ Comment(1); }") == "otro"
    assert clasificar_tipo("a.mq5", "// OnTick OrderSend\nint x;") == "otro"
    assert clasificar_tipo("a.mq5", "/* OnTick trade.Buy( */ int OnCalculate(){}") == "indicador"


def test_licencia_cabecera() -> None:
    assert licencia_cabecera("// Copyright 2023, Fulano\nint x;") == "// Copyright 2023, Fulano"
    assert licencia_cabecera("int x;\nint y;") is None
    largo = "// licensed under " + "x" * 400
    assert len(licencia_cabecera(largo) or "") == 200
    fuera = "\n" * 40 + "// copyright tarde"
    assert licencia_cabecera(fuera) is None


def test_decodificar_utf16_con_bom_y_sin_bom() -> None:
    assert "OnTick" in decodificar("void OnTick(){}".encode("utf-16"))
    assert "OnTick" in decodificar("void OnTick(){}".encode("utf-16-le"))
    assert decodificar("ñandú".encode()) == "ñandú"


def test_es_fichero_licencia() -> None:
    assert es_fichero_licencia("LICENSE.md")
    assert es_fichero_licencia("licence.txt")
    assert es_fichero_licencia("COPYING")
    assert not es_fichero_licencia("README.md")


def test_parsear_historial_con_renombrado() -> None:
    salida = (
        "\x012023-01-01T00:00:00+00:00\n\nA\tviejo.mq5\n"
        "\x012023-02-01T00:00:00+00:00\n\nR100\tviejo.mq5\tnuevo.mq5\n"
        "\x012023-03-01T00:00:00+00:00\n\nM\tnuevo.mq5\nA\totro.py\n"
    )
    h = parsear_historial(salida)
    assert h["nuevo.mq5"] == ("2023-01-01T00:00:00+00:00", "2023-03-01T00:00:00+00:00")
    assert h["otro.py"] == ("2023-03-01T00:00:00+00:00", "2023-03-01T00:00:00+00:00")


def test_ea_con_envoltorio_ontimer_y_mq4_antiguo() -> None:
    assert clasificar_tipo("a.mq5", "void OnTimer(){ ea.BuyOpen(p, sl, tp); }") == "ea"
    assert clasificar_tipo("a.mq5", "void OnTick(){ OpenSell(1); }") == "ea"
    assert clasificar_tipo("a.mq4", "int start(){ OrderSend(a,b,c); return 0; }") == "ea"
    assert clasificar_tipo("a.mq5", "int start(){ OrderSend(a,b,c); return 0; }") == "otro"
    assert clasificar_tipo("a.mq5", "void OnTick(){ int OrderSendCount=1; }") == "otro"
