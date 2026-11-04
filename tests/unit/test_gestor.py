"""El grafo «gestor» (ADR-0019, plan de la fase 3 §9): lleva posiciones ya abiertas, sin abrir
ninguna. El validador lo admite, el motor no puede simularlo y el generador lo exporta."""

import json
from pathlib import Path
from typing import Any

import pytest

from core.engine.compilar import ErrorCompilacion, compilar
from core.graph.migrar import cargar
from core.graph.validar import validar, validar_datos
from core.mql.generador import ErrorExportacion, generar, grafo_de_mq

REFERENCIA = Path(__file__).resolve().parents[1] / "paridad" / "estrategias" / "01_cruce_ema.json"


def _param(valor: Any) -> dict[str, Any]:
    return {"valor": valor}


NODOS = [
    {
        "id": "stop",
        "tipo": "gestion.stop",
        "params": {"distancia": _param(15.0), "unidad": _param("precio")},
    },
    {"id": "be", "tipo": "gestion.breakeven", "params": {"activar_r": _param(1.0)}},
    {"id": "trailing", "tipo": "gestion.trailing", "params": {"multiplo": _param(3.0)}},
]


def _estrategia() -> dict[str, Any]:
    datos: dict[str, Any] = json.loads(REFERENCIA.read_text(encoding="utf-8"))
    return datos


def _datos_validos() -> dict[str, Any]:
    return _estrategia() | {"id": "gestor-prueba", "nodos": NODOS}


def test_el_validador_admite_un_gestor_sin_ordenes() -> None:
    assert validar(cargar(_datos_validos())) == []


def test_un_gestor_no_lleva_ordenes() -> None:
    datos = _estrategia()
    datos["nodos"].append(NODOS[0])
    errores = validar_datos(datos)
    assert [e.codigo for e in errores] == ["G12"] and errores[0].nodo == "stop"


def test_el_motor_no_simula_un_gestor() -> None:
    with pytest.raises(ErrorCompilacion, match="ninguna orden"):
        compilar(cargar(_datos_validos()), None)  # type: ignore[arg-type]


def test_el_gestor_no_abre_nada() -> None:
    g = cargar(_datos_validos())
    texto = generar(g)
    assert texto.isascii()
    for abrir in ("comercio.Buy", "comercio.Sell", "BuyStop", "OrderSend"):
        assert abrir not in texto
    assert generar(g) == texto
    assert generar(grafo_de_mq(texto)) == texto


def test_un_gestor_aun_no_va_en_mql4() -> None:
    with pytest.raises(ErrorExportacion, match="solo se exporta a MQL5"):
        generar(cargar(_datos_validos()), "mql4")


def test_la_ayuda_de_la_prueba_solo_entra_si_se_pide() -> None:
    g = cargar(_datos_validos())
    texto = generar(g, auxiliar={"magico": 0, "sentido": 1, "lotes": 0.01})
    assert "comercio.Buy(0.01, _Symbol);" in texto and "comercio.SetExpertMagicNumber(0);" in texto
