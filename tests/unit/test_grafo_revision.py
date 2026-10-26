"""Regresiones de la revisión independiente de las reglas del grafo (cierre de la Fase 0).

`validar_datos` nunca lanza: todo dato raro acaba en un error con código.
"""

import copy
import json
from typing import Any

import pytest

from core.graph.hash import hash_logica
from core.graph.migrar import GrafoInvalido, cargar
from core.graph.validar import validar_datos


def nodo(datos: dict[str, Any], id_: str) -> dict[str, Any]:
    encontrado: dict[str, Any] = next(n for n in datos["nodos"] if n["id"] == id_)
    return encontrado


def codigos(datos: dict[str, Any]) -> list[str]:
    return [e.codigo for e in validar_datos(datos)]


@pytest.mark.parametrize(
    ("id_", "param", "valor"),
    [
        (
            "stop",
            "multiplo",
            {"valor": 2.0, "min": 0.5, "max": 5, "paso": 1e-320, "optimizable": True},
        ),
        ("ema_rapida", "periodo", {"valor": 10**400, "min": 5, "max": 100, "paso": 1}),
        ("ema_rapida", "periodo", {"valor": 20, "min": -(10**30), "max": 100, "paso": 1}),
    ],
)
def test_numeros_extremos_dan_g10(
    grafo_valido: dict[str, Any], id_: str, param: str, valor: Any
) -> None:
    nodo(grafo_valido, id_)["params"][param] = valor
    assert codigos(grafo_valido) == ["G10"]


def test_cadena_larga_no_agota_la_pila(grafo_valido: dict[str, Any]) -> None:
    cadena = [
        {
            "id": f"e{i}",
            "tipo": "indicador.ema",
            "entradas": {"serie": "precio.close" if i == 0 else f"e{i - 1}"},
            "params": {"periodo": {"valor": 2}},
        }
        for i in range(3000)
    ]
    grafo_valido["nodos"].extend(cadena)
    nodo(grafo_valido, "cruce")["entradas"]["a"] = "e2999"
    nodo(grafo_valido, "e0")["entradas"]["serie"] = "e2999"  # y un ciclo de 3000 nodos
    errores = validar_datos(grafo_valido)
    assert [e.codigo for e in errores] == ["G06", "G07"]  # el ciclo, y ema_rapida suelta


def test_id_con_salto_de_linea(grafo_valido: dict[str, Any]) -> None:
    nodo(grafo_valido, "ema_lenta")["id"] = "ema_lenta\n"
    nodo(grafo_valido, "cruce")["entradas"]["b"] = "ema_lenta\n"
    assert codigos(grafo_valido) == ["G01"]


def test_nodo_con_nombre_de_fuente_no_rompe_precio(grafo_valido: dict[str, Any]) -> None:
    nodo(grafo_valido, "ema_lenta")["id"] = "precio"
    nodo(grafo_valido, "cruce")["entradas"]["b"] = "precio"
    # "precio" y precio.close sigue siendo la fuente para ema_rapida; el nodo "precio" queda suelto.
    assert sorted(set(codigos(grafo_valido))) == ["G01", "G07"]
    assert "G04" not in codigos(grafo_valido)
    assert "G06" not in codigos(grafo_valido)


@pytest.mark.parametrize(
    ("entrada", "ref", "esperado"),
    [("extra", "cruce", ["G03"]), ("serie", "cruce.xyz", ["G04"])],
)
def test_aristas_invalidas_no_crean_ciclos(
    grafo_valido: dict[str, Any], entrada: str, ref: str, esperado: list[str]
) -> None:
    nodo(grafo_valido, "ema_rapida")["entradas"][entrada] = ref
    assert codigos(grafo_valido) == esperado


@pytest.mark.parametrize("valor", ["yes", 1])
def test_optimizable_es_bool_estricto(grafo_valido: dict[str, Any], valor: Any) -> None:
    nodo(grafo_valido, "stop")["params"]["multiplo"]["optimizable"] = valor
    assert codigos(grafo_valido) == ["G00"]


@pytest.mark.parametrize(
    "rejilla",
    [
        {"valor": 2.0, "min": 2.0, "max": 2.0, "paso": 0.25, "optimizable": True},  # un punto
        {"valor": 2.0, "min": 0.5, "max": 5, "paso": 1e-300, "optimizable": True},
    ],
)
def test_rejillas_sin_sentido(grafo_valido: dict[str, Any], rejilla: dict[str, Any]) -> None:
    nodo(grafo_valido, "stop")["params"]["multiplo"] = rejilla
    assert codigos(grafo_valido) == ["G10"]


@pytest.mark.parametrize(
    "fuente",
    [b"\xff\xfe{", "[" * 100_000, "[1, 2]", '{"a": 1, "a": 2}'],
    ids=["no_utf8", "anidado", "lista", "clave_repetida"],
)
def test_cargar_nunca_deja_escapar_excepciones_crudas(fuente: str | bytes) -> None:
    with pytest.raises(GrafoInvalido, match="G00"):
        cargar(fuente)


def test_claves_repetidas(grafo_valido: dict[str, Any]) -> None:
    texto = json.dumps(grafo_valido)[:-1] + ', "timeframe": "D1"}'
    with pytest.raises(GrafoInvalido, match="repetida"):
        cargar(texto)


def test_migracion_que_falla(grafo_valido: dict[str, Any]) -> None:
    grafo_valido["schema_version"] = "0.9"

    def rota(d: dict[str, Any]) -> dict[str, Any]:
        raise KeyError("nodos")

    for migracion in (rota, lambda d: None):
        with pytest.raises(GrafoInvalido, match="G00"):
            cargar(grafo_valido, migraciones={"0.9": migracion})  # type: ignore[dict-item]


def test_excepcion_vacia_es_none(grafo_valido: dict[str, Any]) -> None:
    con_vacia = copy.deepcopy(grafo_valido)
    con_vacia["excepcion_sin_stop"] = "  "
    assert hash_logica(cargar(con_vacia)) == hash_logica(cargar(grafo_valido))
