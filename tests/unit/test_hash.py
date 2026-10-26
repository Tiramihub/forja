"""Hashes del grafo: test_hash_invariante y test_hash_familia (plan de la Fase 0, §1)."""

import copy
from typing import Any

from core.graph.hash import hash_completo, hash_familia, hash_logica, json_canonico
from core.graph.migrar import cargar


def nodo(datos: dict[str, Any], id_: str) -> dict[str, Any]:
    encontrado: dict[str, Any] = next(n for n in datos["nodos"] if n["id"] == id_)
    return encontrado


def test_hash_invariante(grafo_valido: dict[str, Any]) -> None:
    base = cargar(grafo_valido)

    cosmetico = copy.deepcopy(grafo_valido)
    cosmetico["nombre"] = "Otro nombre"
    cosmetico["propietario"] = "adrian"
    nodo(cosmetico, "cruce")["nota"] = "cruce alcista"
    nodo(cosmetico, "cruce")["posicion"] = [120.5, 40.0]
    cosmetico["nodos"].reverse()  # el orden de los nodos en el fichero no importa
    otro = cargar(cosmetico)
    assert hash_logica(otro) == hash_logica(base)
    assert hash_familia(otro) == hash_familia(base)
    assert hash_completo(otro) != hash_completo(base)

    cambiado = copy.deepcopy(grafo_valido)
    nodo(cambiado, "ema_rapida")["params"]["periodo"]["valor"] = 21
    assert hash_logica(cargar(cambiado)) != hash_logica(base)

    fijo = copy.deepcopy(grafo_valido)
    nodo(fijo, "riesgo")["params"]["riesgo_pct"]["valor"] = 2.0
    assert hash_logica(cargar(fijo)) != hash_logica(base)


def test_hash_numeros_equivalentes(grafo_valido: dict[str, Any]) -> None:
    """2 y 2.0 son el mismo valor y dan el mismo hash."""
    entero = copy.deepcopy(grafo_valido)
    nodo(entero, "stop")["params"]["multiplo"]["valor"] = 2
    assert hash_logica(cargar(entero)) == hash_logica(cargar(grafo_valido))


def test_hash_familia(grafo_valido: dict[str, Any]) -> None:
    base = cargar(grafo_valido)
    variante = copy.deepcopy(grafo_valido)
    nodo(variante, "ema_rapida")["params"]["periodo"]["valor"] = 25
    nodo(variante, "stop")["params"]["multiplo"]["valor"] = 3.0
    v = cargar(variante)
    assert hash_familia(v) == hash_familia(base)
    assert hash_logica(v) != hash_logica(base)

    # Cambiar el rango de un optimizable sí cambia la familia.
    rango = copy.deepcopy(grafo_valido)
    nodo(rango, "ema_rapida")["params"]["periodo"]["max"] = 200
    assert hash_familia(cargar(rango)) != hash_familia(base)

    # Cambiar un parámetro no optimizable también la cambia.
    fijo = copy.deepcopy(grafo_valido)
    nodo(fijo, "riesgo")["params"]["riesgo_pct"]["valor"] = 0.5
    assert hash_familia(cargar(fijo)) != hash_familia(base)

    # Y cambiar la estructura, también.
    corto = copy.deepcopy(grafo_valido)
    nodo(corto, "entrada")["params"]["direccion"]["valor"] = "corto"
    assert hash_familia(cargar(corto)) != hash_familia(base)


def test_json_canonico() -> None:
    assert json_canonico({"b": 1, "a": [2.0, 0.1, "ñ"]}) == '{"a":[2,0.1,"ñ"],"b":1}'


def test_hashes_son_sha256(grafo_valido: dict[str, Any]) -> None:
    grafo = cargar(grafo_valido)
    for h in (hash_logica(grafo), hash_completo(grafo), hash_familia(grafo)):
        assert len(h) == 64
        int(h, 16)
