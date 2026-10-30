"""Ficha de símbolo (plan de la Fase 0, §3)."""

from typing import Any

import pytest
from pydantic import ValidationError

from core.data.ficha import FichaSimbolo, fichas_ejemplo, hash_ficha


def datos(simbolo: str = "XAUUSD") -> dict[str, Any]:
    d: dict[str, Any] = fichas_ejemplo()[simbolo].model_dump(mode="json")
    return d


def test_ficha() -> None:
    fichas = fichas_ejemplo()
    assert {"XAUUSD", "EURUSD"} <= set(fichas)  # y las del catálogo, ya aprobadas
    xau, eur = fichas["XAUUSD"], fichas["EURUSD"]
    # Costes de las notas 76 y 86 del vault, provisionales hasta tener broker.
    assert xau.fuente_ficha == eur.fuente_ficha == "manual"
    assert (xau.punto, xau.digitos, xau.contrato) == (0.01, 2, 100)
    assert (xau.comision_modo, xau.comision) == ("pct_nominal_ida_vuelta", 0.005)
    assert (xau.swap_modo, xau.swap_largo, xau.swap_corto) == ("dinero_por_lote", -28, 0)
    assert xau.triple_swap_dia == "miercoles"
    assert (eur.punto, eur.digitos, eur.contrato) == (0.00001, 5, 100_000)
    assert (eur.comision_modo, eur.comision) == ("por_lote_ida_vuelta", 6.0)
    assert eur.nota is not None and "pendiente" in eur.nota.lower()
    for f in (xau, eur):
        assert f.cierre_diario == "17:00"
        assert f.zona_sesion == "America/New_York"
        # Ida y vuelta por JSON sin pérdidas.
        assert FichaSimbolo.model_validate_json(f.model_dump_json()) == f


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("digitos", 3),  # no cuadra con punto 0.01
        ("punto", 0.0),
        ("lote_paso", 0.0),
        ("lote_min", 0.015),  # no es múltiplo de lote_paso 0.01
        ("lote_max", 0.001),  # menor que lote_min
        ("triple_swap_dia", "sabado"),
        ("zona_sesion", "Marte/Olimpo"),
        ("cierre_diario", "25:00"),
        ("divisa_beneficio", "usd"),
        ("fuente_ficha", "broker"),
        ("contrato", -1.0),
        ("comision", -1.0),
        ("simbolo", "xau/usd"),
        ("sesiones", []),
        ("sesiones", [{"dias": ["lunes"], "desde": "18:00", "hasta": "17:00"}]),
        ("sesiones", [{"dias": ["festivo"], "desde": "00:00", "hasta": "24:00"}]),
    ],
)
def test_ficha_incoherente(campo: str, valor: Any) -> None:
    d = datos()
    d[campo] = valor
    with pytest.raises(ValidationError):
        FichaSimbolo.model_validate(d)


def test_comision_ninguna_es_cero() -> None:
    d = datos()
    d["comision_modo"] = "ninguna"
    with pytest.raises(ValidationError, match="ninguna"):
        FichaSimbolo.model_validate(d)
    d["comision"] = 0.0
    FichaSimbolo.model_validate(d)


def test_hash_ficha() -> None:
    xau = fichas_ejemplo()["XAUUSD"]
    assert hash_ficha(xau) == hash_ficha(FichaSimbolo.model_validate(datos()))
    otra = xau.model_copy(update={"swap_largo": -30.0})
    assert hash_ficha(otra) != hash_ficha(xau)
    assert len(hash_ficha(xau)) == 64
