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
