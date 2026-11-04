"""Los modelos congelados (ADR-0017, plan de la fase 3 §8): código determinista, ASCII y con la
misma lógica que la evaluación en Python. El valor en MT5 lo comprueba el golden."""

import pytest

from core.mql.generador import PLANTILLAS
from core.mql.ir import ErrorExportacion
from core.mql.modelos import Arbol, Bosque, Pesos, TablaQ, codigo_modelo, estado_q, evaluar
from tests.paridad import modelos_referencia as r


def test_las_plantillas_son_las_de_los_modelos() -> None:
    assert {f.stem for f in (PLANTILLAS / "modelos").glob("*.j2")} == {
        "bosque",
        "pesos",
        "tablaq",
        "onnx",
    }


@pytest.mark.parametrize("nombre", ["bosque", "perceptron", "logistica", "tabla_q", "onnx"])
def test_el_codigo_es_determinista_y_ascii(nombre: str) -> None:
    m = r.todos()[nombre]
    texto = codigo_modelo(m, "modelo")
    assert texto == codigo_modelo(m, "modelo")
    assert texto.isascii() and "double modelo(const double &x[])" in texto


def test_el_arbol_va_a_la_izquierda_en_el_umbral() -> None:
    a = Arbol((0, -1, -1), (1.0, 0.0, 0.0), (1, -1, -1), (2, -1, -1), (0.0, 10.0, 20.0))
    m = Bosque((a,))
    assert evaluar(m, (1.0,)) == 10.0
    assert evaluar(m, (1.0000001,)) == 20.0
    assert "if(x[0] <= 1.0)" in codigo_modelo(m, "b")


def test_el_bosque_promedia_sus_arboles() -> None:
    hoja = (-1,), (0.0,), (-1,), (-1,)
    m = Bosque((Arbol(*hoja, (1.0,)), Arbol(*hoja, (2.0,))))
    assert evaluar(m, (0.0,)) == 1.5


def test_las_activaciones() -> None:
    assert evaluar(Pesos((2.0,), -1.0), (1.0,)) == 1.0
    assert evaluar(Pesos((2.0,), -1.0, "sigmoide"), (0.5,)) == 0.5
    assert evaluar(Pesos((2.0,), -1.0, "escalon"), (0.5,)) == 0.0
    assert evaluar(Pesos((2.0,), -1.0, "escalon"), (0.75,)) == 1.0


def test_el_estado_y_la_accion_de_la_tabla_q() -> None:
    m = TablaQ(
        ((0.0,), (0.0, 1.0)),
        ((1.0, 0.0), (0.0, 1.0), (1.0, 2.0), (5.0, 0.0), (0.0, 0.0), (0.0, 7.0)),
    )
    assert estado_q(m, (-1.0, -1.0)) == 0
    assert estado_q(m, (-1.0, 0.0)) == 1  # un valor en el corte va al estado de arriba
    assert estado_q(m, (0.0, 1.0)) == 5
    assert evaluar(m, (0.0, 1.0)) == 1.0
    assert evaluar(m, (0.0, -1.0)) == 0.0
    assert evaluar(m, (0.0, 0.0)) == 0.0  # en el empate, la primera acción


def test_onnx_no_tiene_version_mql4() -> None:
    with pytest.raises(ErrorExportacion, match="solo funciona en MT5"):
        codigo_modelo(r.onnx_lineal(), "red", "mql4")
    assert "double modelo" in codigo_modelo(r.bosque(), "modelo", "mql4")


def test_un_nombre_que_no_sirve() -> None:
    with pytest.raises(ErrorExportacion, match="no sirve"):
        codigo_modelo(r.bosque(), "mal nombre")
