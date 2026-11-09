"""Guardian en el motor (plan de la fase 5, §2): pausas por pérdidas seguidas y por drawdown del
balance. Escenarios calculados a mano sobre barras M15."""

from datetime import datetime
from typing import Any

from tests.unit.test_motor import M15, T0, correr, grafo, stop

# Un ciclo de 4 barras: plana, cruce de 100,5 (señal al cierre), entrada en la apertura siguiente
# a 101 + 0,10 de spread y caída que salta el stop de 0,5 (pérdida), y otra plana.
CICLO = [
    (100.0, 100.2, 99.8, 100.0),
    (100.0, 101.0, 99.9, 101.0),
    (101.0, 101.1, 99.0, 99.5),
    (99.5, 100.2, 99.4, 100.0),
]


def pausa_perdidas(perdidas: int, barras: int) -> dict[str, Any]:
    return {
        "id": "guardian",
        "tipo": "guardian.pausa_perdidas",
        "entradas": {"orden": "entrada"},
        "params": {"perdidas": {"valor": perdidas}, "barras": {"valor": barras}},
    }


def pausa_dd(diario: float, total: float, barras: int = 24) -> dict[str, Any]:
    return {
        "id": "guardian",
        "tipo": "guardian.pausa_drawdown",
        "entradas": {"orden": "entrada"},
        "params": {
            "dd_diario_pct": {"valor": diario},
            "dd_total_pct": {"valor": total},
            "barras": {"valor": barras},
        },
    }


def lotes(n: float) -> dict[str, Any]:
    return {
        "id": "riesgo",
        "tipo": "riesgo.lote_fijo",
        "entradas": {"orden": "entrada"},
        "params": {"lotes": {"valor": n}},
    }


def pausas(r: Any) -> list[int]:
    """La barra (desde 0) de cada entrada que el Guardian no deja hacer."""
    return [
        int((datetime.fromisoformat(e["ts"]).timestamp() * 10**9 - T0) // M15)
        for e in r.eventos.to_pylist()
        if e["evento"] == "pausa_del_guardian"
    ]


def test_sin_guardian_pierde_en_cada_ciclo() -> None:
    r = correr(CICLO * 12, grafo([stop(0.5)]))
    ops = r.operaciones.to_pylist()
    assert len(ops) == 12 and all(o["neto"] < 0 for o in ops)
    assert pausas(r) == []


def test_pausa_tras_tres_perdidas_seguidas() -> None:
    """Las pérdidas 3 y 6 cierran en las barras 10 y 30: sin entradas en las 8 barras siguientes
    (las señales de las barras 13 y 17, y las de 33 y 37). Quedan 3 + 3 + 2 operaciones."""
    r = correr(CICLO * 12, grafo([stop(0.5), pausa_perdidas(3, 8)]))
    ops = r.operaciones.to_pylist()
    assert len(ops) == 8
    # El evento va en la barra base en que se habría entrado: la siguiente a la señal.
    assert pausas(r) == [14, 18, 34, 38]


def test_pausa_por_drawdown_diario() -> None:
    """400 lotes pierden 200 por ciclo (de 101,1 al ask a 100,6 al bid: el 2 % de 10.000): tras
    la tercera, el balance ha caído un 6 % en el día, más del 5 %, y ese día ya no abre nada. Las
    8 barras de los ciclos caen en el mismo día del bróker."""
    r = correr(CICLO * 8, grafo([stop(0.5), pausa_dd(5.0, 0.0)], riesgo=lotes(400.0)))
    assert len(r.operaciones.to_pylist()) == 3
    assert pausas(r) == [14, 18, 22, 26, 30]


def test_pausa_por_drawdown_total_dura_sus_barras() -> None:
    """Un 4 % desde el máximo y 6 barras de pausa. La segunda pérdida (4 %) cierra en la barra 6:
    la señal de la 9 no entra; la de la 13 sí (ya pasaron las 6), pierde y vuelve a pausar."""
    r = correr(CICLO * 6, grafo([stop(0.5), pausa_dd(0.0, 4.0, 6)], riesgo=lotes(400.0)))
    assert pausas(r) == [10, 18]
    assert len(r.operaciones.to_pylist()) == 4


def test_una_ganancia_corta_la_racha() -> None:
    gana = [
        (100.0, 100.2, 99.8, 100.0),
        (100.0, 101.0, 99.9, 101.0),
        (101.0, 103.0, 100.9, 102.5),
        (102.5, 102.6, 99.4, 100.0),
    ]
    g = grafo(
        [stop(0.5), pausa_perdidas(3, 8), {
            "id": "objetivo", "tipo": "salida.objetivo_fijo", "entradas": {"orden": "entrada"},
            "params": {"distancia": {"valor": 1.0}, "unidad": {"valor": "precio"}}}],
    )  # fmt: skip
    r = correr(CICLO * 2 + gana + CICLO * 2, g)
    assert pausas(r) == []  # 2 pérdidas, 1 ganancia, 2 pérdidas: nunca 3 seguidas
    assert len(r.operaciones.to_pylist()) == 5
