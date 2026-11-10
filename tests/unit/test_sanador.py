"""Self-Healer en el motor (ADR-0018, ADR-0044): mide los últimos cierres de su orden y, si se
degrada, recorta el lote, ajusta el stop y desactiva la condición que más pierde."""

from typing import Any

import numpy as np
import pytest

from tests.unit.test_guardian import CICLO, lotes, pausas
from tests.unit.test_motor import correr, grafo, stop


def sanador(conds: dict[str, str] | None = None, **params: float) -> dict[str, Any]:
    base = {"ventana": 5, "minimo": 3, "pf_min": 1.0, "acierto_min_pct": 0.0, "racha_max": 0,
            "factor_lote": 0.5, "factor_stop": 1.0}  # fmt: skip
    base.update(params)
    return {"id": "sanador", "tipo": "guardian.self_healer",
            "entradas": {"orden": "entrada", **(conds or {})},
            "params": {k: {"valor": v} for k, v in base.items()}}  # fmt: skip


def test_recorta_el_lote_tras_degradarse() -> None:
    """Todas pierden: con 3 cierres el profit factor es 0 y el lote de 2 pasa a 1."""
    ops = correr(CICLO * 6, grafo([stop(0.5), sanador()], riesgo=lotes(2))).operaciones
    assert [o["lotes"] for o in ops.to_pylist()] == [2, 2, 2, 1, 1, 1]


def test_ajusta_el_stop() -> None:
    ops = correr(CICLO * 5, grafo([stop(0.5), sanador(factor_stop=2.0)], riesgo=lotes(1)))
    dist = [round(o["dist_stop"], 6) for o in ops.operaciones.to_pylist()]
    assert dist[:3] == [0.5, 0.5, 0.5] and all(d == 1.0 for d in dist[3:])


def test_sin_degradar_no_toca_nada() -> None:
    con = correr(CICLO * 6, grafo([stop(0.5), sanador(pf_min=0.0)], riesgo=lotes(2)))
    sin = correr(CICLO * 6, grafo([stop(0.5)], riesgo=lotes(2)))
    assert con.operaciones.to_pylist() == sin.operaciones.to_pylist()


def test_desactiva_la_condicion_que_pierde() -> None:
    """c1 está activa en todas las entradas y todas pierden: tras degradarse se desactiva y no
    se abre nada más; el evento lleva 1 + el número de la condición."""
    r = correr(CICLO * 6, grafo([stop(0.5), sanador({"c1": "cruce"})], riesgo=lotes(2)))
    assert len(r.operaciones) == 3
    ev = [e for e in r.eventos.to_pylist() if e["evento"] == "pausa_del_guardian"]
    assert len(ev) == 3 and all(e["valor"] == 1.0 for e in ev)
    assert len(pausas(r)) == 3


def test_sanador_a_mano() -> None:
    from core.engine import nucleo as nu

    o_int = np.zeros((1, nu.N_INT), np.int64)
    o_real = np.zeros((1, nu.N_REAL))
    o_int[0, nu.I_SH_VENTANA], o_int[0, nu.I_SH_MINIMO], o_int[0, nu.I_SH_NC] = 4, 3, 2
    o_real[0, nu.R_SH_PF] = 1.5
    k = np.zeros((1, nu.K_MAX + 1))
    km = np.zeros((1, nu.K_MAX), np.int64)
    # Cierres: 100 (c1), -30 (c2), 10 (c1 y c2), -50 (c1), -40 (c2). La ventana ve los 4 últimos.
    for v, m in [(100.0, 1), (-30.0, 2), (10.0, 3), (-50.0, 1), (-40.0, 2)]:
        km[0, int(k[0, 0]) % nu.K_MAX] = m
        k[0, 1 + int(k[0, 0]) % nu.K_MAX] = v
        k[0, 0] += 1
    # PF = 10 / 120 < 1,5: degradada. c1 suma 10 − 50 = −40; c2, −30 + 10 − 40 = −60:
    # se desactiva c2.
    assert nu.sanador(0, k, km, o_int, o_real) == (True, 1)
    o_real[0, nu.R_SH_PF] = 0.0
    assert nu.sanador(0, k, km, o_int, o_real) == (False, -1)
    o_int[0, nu.I_SH_RACHA] = 2  # las dos últimas pierden
    assert nu.sanador(0, k, km, o_int, o_real) == (True, 1)
    o_int[0, nu.I_SH_RACHA] = 3
    o_real[0, nu.R_SH_ACIERTO] = 50.0  # 1 de 4 gana
    assert nu.sanador(0, k, km, o_int, o_real)[0]


@pytest.mark.parametrize("factor", [0.5, 1.0])
def test_determinista(factor: float) -> None:
    g = grafo([stop(0.5), sanador(factor_lote=factor)], riesgo=lotes(2))
    a = correr(CICLO * 6, g).operaciones.to_pylist()
    assert a == correr(CICLO * 6, g).operaciones.to_pylist()


# Un ciclo que gana: entrada en 101,1 (101 + spread) y subida que toca el objetivo de 1,0.
GANA = [
    (100.0, 100.2, 99.8, 100.0),
    (100.0, 101.0, 99.9, 101.0),
    (101.0, 102.5, 100.9, 102.4),
    (100.0, 100.2, 99.8, 100.0),
]


def eventos(r: Any, nombre: str) -> int:
    return sum(1 for e in r.eventos.to_pylist() if e["evento"] == nombre)


def test_coma_en_papel_y_vuelta() -> None:
    """Pierde 3 de 0,5 (PF 0 < 0,5): pasa a coma y las 2 pérdidas siguientes van en papel. Las
    2 primeras que ganan 1,0, también en papel, dejan la ventana de 5 en 2 ganadas y 3 pérdidas:
    PF 2 / 1,5 ≥ 1, sale de la coma y las 3 últimas vuelven a ser reales."""
    from tests.unit.test_motor import objetivo

    g = grafo([stop(0.5), objetivo(1.0), sanador(pf_coma=0.5, factor_lote=1.0)], riesgo=lotes(1))
    r = correr(CICLO * 5 + GANA * 5, g)
    ops = r.operaciones.to_pylist()
    assert eventos(r, "entrada_en_papel") == eventos(r, "cierre_en_papel") == 4
    assert [o["neto"] for o in ops] == pytest.approx([-0.5, -0.5, -0.5, 1.0, 1.0, 1.0])
    # El papel no mueve la cuenta: lo mismo que sin esas 4 operaciones.
    assert r.equity[-1] == pytest.approx(10_000 + sum(o["neto"] for o in ops))


def test_sin_coma_todo_es_real() -> None:
    from tests.unit.test_motor import objetivo

    g = grafo([stop(0.5), objetivo(1.0), sanador(factor_lote=1.0)], riesgo=lotes(1))
    r = correr(CICLO * 5 + GANA * 5, g)
    assert len(r.operaciones) == 10 and eventos(r, "entrada_en_papel") == 0


def test_g14_la_coma_solo_con_stop_y_objetivo() -> None:
    from core.graph.migrar import GrafoInvalido

    tiempo = {"id": "salida_tiempo", "tipo": "salida.tiempo", "entradas": {"orden": "entrada"},
              "params": {"modo": {"valor": "barras"}, "barras": {"valor": 5}}}  # fmt: skip
    with pytest.raises(GrafoInvalido) as e:
        grafo([stop(0.5), tiempo, sanador(pf_coma=0.5)])
    assert any(x.codigo == "G14" for x in e.value.errores)
    grafo([stop(0.5), tiempo, sanador()])  # sin coma: vale


def test_g14_exige_stop_y_objetivo() -> None:
    """Revisión del cierre de la 5b: sin stop ni objetivo, lo que va en papel no cerraría nunca."""
    from core.graph.migrar import GrafoInvalido

    with pytest.raises(GrafoInvalido) as e:
        grafo([stop(0.5), sanador(pf_coma=0.5)])  # sin objetivo
    assert any(x.codigo == "G14" and "objetivo" in x.mensaje for x in e.value.errores)


def test_el_recorte_no_deja_la_orden_sin_operar() -> None:
    """Revisión del cierre de la 5b: con un lote de 0,01 (el mínimo) y el recorte a la mitad, el
    lote quedaba por debajo del mínimo y la orden no volvía a operar, ni a salir de la coma."""
    from tests.unit.test_motor import objetivo

    g = grafo([stop(0.5), objetivo(1.0), sanador(pf_coma=0.5, factor_lote=0.5)], riesgo=lotes(0.01))
    r = correr(CICLO * 5 + GANA * 5, g)
    assert eventos(r, "rechazo_lote_minimo") == 0
    assert eventos(r, "entrada_en_papel") == 4 and len(r.operaciones) == 6


# Un ciclo con parcial: cobra el 80 % a 1R (+0,4) y el resto sale en el stop (−0,1). La posición
# gana; su último cierre, no.
PARCIAL_Y_STOP = [
    (100.0, 100.2, 99.8, 100.0),
    (100.0, 101.0, 99.9, 101.0),
    (101.0, 101.7, 101.0, 101.6),
    (101.6, 101.6, 100.4, 100.5),
    (100.0, 100.2, 99.8, 100.0),
]


def test_el_self_healer_mira_el_neto_de_toda_la_posicion() -> None:
    """Revisión del cierre de la 5b: tras un parcial, solo contaba el último cierre, y una posición
    ganadora (+0,4 − 0,1) contaba como pérdida: el Self-Healer la veía degradada."""
    parcial = {"id": "parcial", "tipo": "salida.parcial", "entradas": {"orden": "entrada"},
               "params": {"fraccion": {"valor": 0.8}, "objetivo_r": {"valor": 1.0}}}  # fmt: skip
    r = correr(PARCIAL_Y_STOP * 6, grafo([stop(0.5), parcial, sanador()], riesgo=lotes(1)))
    ops = r.operaciones.to_pylist()
    assert [o["motivo"] for o in ops[:2]] == ["parcial", "stop"]
    assert ops[0]["neto"] > 0 > ops[1]["neto"] and ops[0]["neto"] + ops[1]["neto"] > 0
    # Las 6 posiciones entran con el lote entero: ninguna se recorta.
    assert {o["lotes"] for o in ops if o["motivo"] == "parcial"} == {0.8}
