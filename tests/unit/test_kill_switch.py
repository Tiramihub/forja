"""guardian.kill_switch en el motor (plan de la fase 6, §3): escalones de drawdown de la cuenta,
cada uno con su acción. Ciclos de test_guardian: cada uno pierde 0,5 por lote."""

from typing import Any

import numpy as np

from core.engine import nucleo as nu
from tests.unit.test_guardian import CICLO, lotes
from tests.unit.test_motor import correr, grafo, stop
from tests.unit.test_sanador import eventos


def ks(*escalones: tuple[float, str]) -> dict[str, Any]:
    params: dict[str, Any] = {}
    for i in range(4):
        u, a = escalones[i] if i < len(escalones) else (0.0, "ninguna")
        params[f"umbral_{i + 1}"] = {"valor": u}
        params[f"accion_{i + 1}"] = {"valor": a}
    return {"id": "ks", "tipo": "guardian.kill_switch", "entradas": {"orden": "entrada"},
            "params": params}  # fmt: skip


def test_riesgo_a_la_mitad_y_sin_entradas_nuevas() -> None:
    """400 lotes pierden 200 por ciclo (2 %). Con el 3 % el riesgo baja a la mitad (200 lotes, y
    las pérdidas a 100) y con el 7 % no se abre nada más."""
    g = grafo([stop(0.5), ks((3.0, "riesgo_mitad"), (7.0, "sin_nuevas"))], riesgo=lotes(400))
    ops = correr(CICLO * 10, g).operaciones.to_pylist()
    assert [round(o["lotes"]) for o in ops] == [400, 400, 200, 200, 200]
    r = correr(CICLO * 10, g)
    assert eventos(r, "pausa_del_guardian") == 5


def test_detener_es_para_siempre() -> None:
    g = grafo([stop(0.5), ks((5.0, "detener"))], riesgo=lotes(400))
    r = correr(CICLO * 10, g)
    assert len(r.operaciones) == 3 and eventos(r, "pausa_del_guardian") == 7


def test_kill_switch_a_mano() -> None:
    k = np.array(
        [1.0, 8.0, nu.KS_MITAD, 12.0, nu.KS_SIN_NUEVAS, 15.0, nu.KS_CERRAR, 20.0, nu.KS_DETENER]
    )
    e = np.array([10_000.0, 0.0, 0.0, 1.0, 0.0])
    assert not nu.kill_switch(10_500.0, k, e) and e[0] == 10_500.0 and e[3] == 1.0
    assert not nu.kill_switch(9_600.0, k, e) and e[3] == 0.5 and e[4] == 0  # −8,6 %
    assert not nu.kill_switch(9_200.0, k, e) and e[4] == 1  # −12,4 %: sin nuevas
    assert nu.kill_switch(8_900.0, k, e)  # −15,2 %: cerrar todo al entrar
    assert not nu.kill_switch(8_900.0, k, e)  # sigue en el escalón: ya se cerró
    assert not nu.kill_switch(9_800.0, k, e) and e[4] == 0 and e[3] == 1.0  # se recupera
    assert nu.kill_switch(8_300.0, k, e) and e[1] == 1  # −20,9 %: detenida
    assert not nu.kill_switch(10_600.0, k, e) and e[4] == 1  # sigue detenida


def test_un_solo_kill_switch_por_grafo() -> None:
    import pytest

    from core.graph.migrar import GrafoInvalido

    with pytest.raises(GrafoInvalido):
        grafo([stop(0.5), ks((5.0, "detener")), {**ks((9.0, "detener")), "id": "ks2"}],
              riesgo=lotes(400))  # fmt: skip


def test_un_escalon_sin_umbral_no_existe() -> None:
    """Un umbral 0 entre dos escalones no aplica su acción (sería «siempre»)."""
    g = grafo([stop(0.5), ks((3.0, "riesgo_mitad"), (0.0, "detener"), (7.0, "sin_nuevas"))],
              riesgo=lotes(400))  # fmt: skip
    ops = correr(CICLO * 10, g).operaciones.to_pylist()
    assert [round(o["lotes"]) for o in ops] == [400, 400, 200, 200, 200]


def test_escalones_desordenados_no_validan() -> None:
    import pytest

    from core.graph.migrar import GrafoInvalido

    with pytest.raises(GrafoInvalido, match="G16"):
        grafo([stop(0.5), ks((7.0, "sin_nuevas"), (3.0, "riesgo_mitad"))], riesgo=lotes(400))
    with pytest.raises(GrafoInvalido, match="G16"):
        grafo([stop(0.5), ks((3.0, "ninguna"))], riesgo=lotes(400))
