"""Grupos (macro-nodos) y notas del lienzo en el grafo (ADR-0039): solo vista."""

from pathlib import Path

import pytest

from core.graph.esquema import Grafo
from core.graph.hash import hash_completo, hash_familia, hash_logica
from core.graph.migrar import GrafoInvalido, cargar, cargar_fichero
from core.mql.generador import generar

REF = Path("tests/paridad/estrategias/01_cruce_ema.json")


def con_lienzo(**lienzo: object) -> Grafo:
    d = cargar_fichero(REF).model_dump(mode="json", exclude_none=True)
    d["lienzo"] = lienzo
    return cargar(d)


def test_sin_lienzo_el_hash_es_el_de_siempre() -> None:
    g = cargar_fichero(REF)
    d = g.model_dump(mode="json", exclude_none=True)
    assert "lienzo" not in d
    assert hash_completo(cargar(d)) == hash_completo(g)
    # Un grafo guardado antes de esta versión da el mismo hash al leerlo ahora.
    assert hash_completo(g) == hash_completo(cargar(REF.read_text(encoding="utf-8")))


def test_el_lienzo_no_cambia_la_logica_ni_la_familia() -> None:
    g = cargar_fichero(REF)
    h = con_lienzo(
        grupos=[
            {
                "id": "medias",
                "nombre": "Medias",
                "nodos": ["rapida", "lenta"],
                "plegado": True,
                "posicion": [10.0, 20.0],
            }
        ],  # fmt: skip
        notas=[{"id": "n1", "texto": "Probar con 30", "posicion": [0.0, 0.0]}],
    )
    assert hash_logica(h) == hash_logica(g) and hash_familia(h) == hash_familia(g)
    assert hash_completo(h) != hash_completo(g)  # es otra versión, como mover un nodo
    # El generador ignora el lienzo: el código del EA es el mismo salvo el grafo incrustado.
    a, b = generar(g).splitlines(), generar(h).splitlines()
    fuera = [x for x in a if not x.startswith("// ") and "hash_completo" not in x.lower()]
    dentro = [x for x in b if not x.startswith("// ") and "hash_completo" not in x.lower()]
    assert fuera == dentro


@pytest.mark.parametrize(
    ("lienzo", "motivo"),
    [
        ({"grupos": [{"id": "g", "nombre": "G", "nodos": ["no_existe"]}]}, "no existe"),
        (
            {
                "grupos": [
                    {"id": "a", "nombre": "A", "nodos": ["rapida"]},
                    {"id": "b", "nombre": "B", "nodos": ["rapida"]},
                ]
            },  # fmt: skip
            "dos grupos",
        ),
        (
            {
                "notas": [
                    {"id": "n", "texto": "", "posicion": [0, 0]},
                    {"id": "n", "texto": "", "posicion": [1, 1]},
                ]
            },
            "mismo id",
        ),  # fmt: skip
        ({"grupos": [{"id": "g", "nombre": "G", "nodos": []}]}, "at least 1"),
    ],
)
def test_lienzo_incoherente(lienzo: dict[str, object], motivo: str) -> None:
    with pytest.raises(GrafoInvalido, match=motivo):
        con_lienzo(**lienzo)
