"""La prueba secuencial del seguimiento (plan de la fase 11, §3): sus límites a mano, el primer
cruce manda, el tope y la calibración por simulación (sin ventaja, pocos «superado»)."""

import numpy as np
import pytest

from core.binarias import equilibrio
from core.binarias.seguimiento import TOPE, Wald, estado, hipotesis_alternativa


def test_limites_a_mano() -> None:
    w = Wald(1 / 1.8, 0.6)
    assert w.arriba == pytest.approx(np.log(0.8 / 0.05))
    assert w.abajo == pytest.approx(np.log(0.2 / 0.95))
    with pytest.raises(ValueError):
        Wald(0.6, 0.6)
    assert hipotesis_alternativa(1 / 1.8) == 0.6
    assert hipotesis_alternativa(0.58) == pytest.approx(0.62)


def test_el_primer_cruce_manda() -> None:
    w = Wald(1 / 1.8, 0.6)
    gana_paso = np.log(0.6 / (1 / 1.8))
    k = int(np.ceil(w.arriba / gana_paso))  # tantos aciertos seguidos lo deciden
    s = np.r_[np.ones(k, bool), np.zeros(200, bool)]  # después pierde todo: no cambia
    e = estado(w, s)
    assert e.veredicto == "superado" and e.decidido_en == k and e.n == k + 200
    assert estado(w, s[: k - 1]).veredicto == "en_curso"
    assert estado(w, np.zeros(40, bool)).veredicto == "rechazado"
    assert estado(w, np.array([], bool)).veredicto == "en_curso"


def test_el_tope() -> None:
    w = Wald(0.5, 0.6, tope=10)
    s = np.array([1, 0] * 10, bool)  # nunca cruza en 10
    e = estado(w, s)
    assert e.veredicto == "rechazado" and e.decidido_en == 10
    assert estado(w, s[:9]).veredicto == "en_curso"


@pytest.mark.parametrize(("acierto", "minimo", "maximo"), [(1 / 1.8, 0.0, 0.07), (0.61, 0.75, 1.0)])
def test_calibracion_por_simulacion(acierto: float, minimo: float, maximo: float) -> None:
    rng = np.random.default_rng(11)
    w = Wald(equilibrio(0.8), 0.6)
    sup = [estado(w, rng.random(TOPE) < acierto).veredicto == "superado" for _ in range(1500)]
    assert minimo <= float(np.mean(sup)) <= maximo
