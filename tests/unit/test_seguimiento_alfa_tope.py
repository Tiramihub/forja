"""El seguimiento admite nivel de error (alfa) y tope de contratos por regla congelada (plan de la
fase 15, §7.7); sin pedirlos, la prueba es la de siempre (alfa 0,05 y tope 800)."""

from pathlib import Path
from typing import Any

import pytest

from cli.main import main
from core.binarias.seguimiento import ALFA, TOPE
from core.flujos.binarias import binaria_regla
from core.flujos.seguimiento import actualizar_seguimiento, nuevo_seguimiento
from core.trials.registro import Registro
from tests.unit.test_seguimiento import _fin, _preparar


def test_los_valores_por_defecto_no_cambian(tmp_path: Path) -> None:
    assert (ALFA, TOPE) == (0.05, 800)
    a, ruta, _ = _preparar(tmp_path, "EURUSD", efecto=True)
    with Registro(a.raiz / "forja.sqlite") as reg:
        b = binaria_regla(ruta, "EURUSD", "M15", almacen=a, registro=reg, vencimiento=1)
        s = nuevo_seguimiento(b.carpeta, almacen=a, registro=reg)
    w = s.datos["wald"]
    assert (w["alfa"], w["beta"], w["tope"]) == (0.05, 0.2, 800)


def test_alfa_y_tope_se_fijan_al_congelar_y_se_respetan(tmp_path: Path) -> None:
    a, ruta, fuente = _preparar(tmp_path, "EURUSD", efecto=True)
    with Registro(a.raiz / "forja.sqlite") as reg:
        b = binaria_regla(ruta, "EURUSD", "M15", almacen=a, registro=reg, vencimiento=1)
        s = nuevo_seguimiento(b.carpeta, almacen=a, registro=reg, alfa=0.01, tope=1500)
        w = s.datos["wald"]
        assert (w["alfa"], w["tope"]) == (0.01, 1500)
        assert w["arriba"] > 2.77  # un alfa menor exige más pruebas para decir «superado»
        u = actualizar_seguimiento(s.carpeta, almacen=a, registro=reg, fuente=fuente,
                                   hasta=_fin(fuente))  # fmt: skip
        assert u.datos["wald"] == w  # actualizar no cambia lo congelado
        assert u.datos["estado"]["veredicto"] == "superado"


def test_un_tope_corto_rechaza_al_llegar_a_el(tmp_path: Path) -> None:
    a, ruta, fuente = _preparar(tmp_path, "GBPUSD", efecto=False)
    with Registro(a.raiz / "forja.sqlite") as reg:
        b = binaria_regla(ruta, "GBPUSD", "M15", almacen=a, registro=reg, vencimiento=1)
        s = nuevo_seguimiento(b.carpeta, almacen=a, registro=reg, tope=10)
        u = actualizar_seguimiento(s.carpeta, almacen=a, registro=reg, fuente=fuente,
                                   hasta=_fin(fuente))  # fmt: skip
    e = u.datos["estado"]
    assert e["veredicto"] == "rechazado" and e["decidido_en"] <= 10


def test_valores_no_validos(tmp_path: Path) -> None:
    a, ruta, _ = _preparar(tmp_path, "EURUSD", efecto=True)
    with Registro(a.raiz / "forja.sqlite") as reg:
        b = binaria_regla(ruta, "EURUSD", "M15", almacen=a, registro=reg, vencimiento=1)
        for malo in ({"alfa": 0.0}, {"alfa": 1.0}, {"tope": 0}):
            with pytest.raises(ValueError):
                nuevo_seguimiento(b.carpeta, almacen=a, registro=reg, **malo)


def test_la_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any) -> None:
    a, ruta, _ = _preparar(tmp_path, "EURUSD", efecto=True)
    with Registro(a.raiz / "forja.sqlite") as reg:
        b = binaria_regla(ruta, "EURUSD", "M15", almacen=a, registro=reg, vencimiento=1)
    monkeypatch.setenv("FORJA_DATA_STORE", str(a.raiz))
    assert main(["seguimiento", "nuevo", str(b.carpeta), "--alfa", "0.01", "--tope", "1500"]) == 0
    assert "en curso" in capsys.readouterr().out
    from core.flujos.seguimiento import seguimientos

    [c] = seguimientos(a)
    import json

    w = json.loads((c / "seguimiento.json").read_text(encoding="utf-8"))["wald"]
    assert (w["alfa"], w["tope"]) == (0.01, 1500)


def test_un_seguimiento_no_se_congela_desde_el_contrato_4(tmp_path: Path) -> None:
    """El seguimiento sigue con el contrato 3: congelar una medida del 4 mezclaría las dos."""
    a, ruta, _ = _preparar(tmp_path, "EURUSD", efecto=True)
    with Registro(a.raiz / "forja.sqlite") as reg:
        b = binaria_regla(ruta, "EURUSD", "M15", almacen=a, registro=reg, vencimiento=1,
                          contrato="4")  # fmt: skip
        assert b.datos["contrato"] == "4"
        with pytest.raises(ValueError, match="contrato 3"):
            nuevo_seguimiento(b.carpeta, almacen=a, registro=reg)
