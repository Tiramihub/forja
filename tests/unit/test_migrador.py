"""Migrador de versiones del grafo (plan de la Fase 0, §1)."""

import copy
from typing import Any

import pytest

from core.graph.hash import hash_logica
from core.graph.migrar import MIGRACIONES, VERSION_ACTUAL, GrafoInvalido, cargar, migrar


def _0_8_a_0_9(datos: dict[str, Any]) -> dict[str, Any]:
    """Juguete: en la 0.8 la orden se llamaba "orden.a_mercado"."""
    for n in datos["nodos"]:
        if n["tipo"] == "orden.a_mercado":
            n["tipo"] = "orden.mercado"
    datos["schema_version"] = "0.9"
    return datos


def _0_9_a_1_0(datos: dict[str, Any]) -> dict[str, Any]:
    """Juguete: en la 0.9 el parámetro del stop se llamaba "multiplicador"."""
    for n in datos["nodos"]:
        params = n.get("params", {})
        if "multiplicador" in params:
            params["multiplo"] = params.pop("multiplicador")
    datos["schema_version"] = "1.0"
    return datos


JUGUETE = {"0.8": _0_8_a_0_9, "0.9": _0_9_a_1_0, **MIGRACIONES}


def version_0_8(grafo_valido: dict[str, Any]) -> dict[str, Any]:
    viejo = copy.deepcopy(grafo_valido)
    viejo["schema_version"] = "0.8"
    for n in viejo["nodos"]:
        if n["id"] == "entrada":
            n["tipo"] = "orden.a_mercado"
        if n["id"] == "stop":
            n["params"]["multiplicador"] = n["params"].pop("multiplo")
    return viejo


def test_version_actual() -> None:
    assert VERSION_ACTUAL == "1.1"
    assert set(MIGRACIONES) == {"1.0"}  # ADR-0024


def test_de_1_0_a_1_1_no_cambia_la_logica(grafo_valido: dict[str, Any]) -> None:
    """La migración solo sube la versión: los hashes de lógica y de familia no cambian."""
    from core.graph.hash import hash_familia

    assert grafo_valido["schema_version"] == "1.0"
    g10 = cargar(grafo_valido)
    nuevo = copy.deepcopy(grafo_valido) | {"schema_version": "1.1"}
    g11 = cargar(nuevo)
    assert g10.schema_version == g11.schema_version == "1.1"
    assert hash_logica(g10) == hash_logica(g11)
    assert hash_familia(g10) == hash_familia(g11)


def test_migrador(grafo_valido: dict[str, Any]) -> None:
    viejo = version_0_8(grafo_valido)
    original = copy.deepcopy(viejo)
    grafo = cargar(viejo, migraciones=JUGUETE)
    assert grafo.schema_version == VERSION_ACTUAL
    assert viejo == original  # no muta la entrada
    # La migración no cambia la lógica: mismo hash que el grafo escrito en 1.0.
    assert hash_logica(grafo) == hash_logica(cargar(grafo_valido))

    # Si el grafo viejo tenía otra lógica, el hash sí cambia.
    otro = version_0_8(grafo_valido)
    stop = next(n for n in otro["nodos"] if n["id"] == "stop")
    stop["params"]["multiplicador"]["valor"] = 3.0
    assert hash_logica(cargar(otro, migraciones=JUGUETE)) != hash_logica(cargar(grafo_valido))


def test_migrar_en_cadena_parcial(grafo_valido: dict[str, Any]) -> None:
    viejo = version_0_8(grafo_valido)
    viejo["schema_version"] = "0.9"
    next(n for n in viejo["nodos"] if n["id"] == "entrada")["tipo"] = "orden.mercado"
    assert migrar(viejo, JUGUETE)["schema_version"] == VERSION_ACTUAL


def test_version_sin_migracion(grafo_valido: dict[str, Any]) -> None:
    grafo_valido["schema_version"] = "0.5"
    with pytest.raises(GrafoInvalido, match=r"0\.5"):
        cargar(grafo_valido, migraciones=JUGUETE)


def test_version_futura(grafo_valido: dict[str, Any]) -> None:
    grafo_valido["schema_version"] = "2.0"
    with pytest.raises(GrafoInvalido, match=r"2\.0"):
        cargar(grafo_valido)


def test_migracion_que_no_avanza(grafo_valido: dict[str, Any]) -> None:
    grafo_valido["schema_version"] = "0.9"
    with pytest.raises(GrafoInvalido, match="no avanza"):
        cargar(grafo_valido, migraciones={"0.9": lambda d: d})


def test_sin_version(grafo_valido: dict[str, Any]) -> None:
    del grafo_valido["schema_version"]
    with pytest.raises(GrafoInvalido, match="schema_version"):
        cargar(grafo_valido)
