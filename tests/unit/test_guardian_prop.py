"""guardian.prop_firm en el motor (plan de la fase 6, §1): con la equity al abrir cada barra de la
estrategia, la pérdida total o la del día en su límite, o el objetivo cumplido, cierran todo y no
dejan abrir más. Ciclos de test_guardian: cada uno pierde 0,5 por lote."""

from typing import Any

from tests.unit.test_guardian import CICLO, lotes
from tests.unit.test_motor import correr, grafo, objetivo, plano, stop
from tests.unit.test_sanador import GANA, eventos


def prop(**params: Any) -> dict[str, Any]:
    base = {"capital": 10_000.0, "perdida_diaria_pct": 0.0, "diaria_sobre": "inicial",
            "perdida_total_pct": 0.0, "total_tipo": "fija", "objetivo_pct": 0.0}  # fmt: skip
    base.update(params)
    return {"id": "prop", "tipo": "guardian.prop_firm", "entradas": {"orden": "entrada"},
            "params": {k: {"valor": v} for k, v in base.items()}}  # fmt: skip


def test_perdida_total_fija() -> None:
    """400 lotes: cada ciclo pierde 200 (2 %). Tras tres (−6 %) la equity está bajo el suelo del
    5 % y no se abre nada más."""
    r = correr(CICLO * 8, grafo([stop(0.5), prop(perdida_total_pct=5.0)], riesgo=lotes(400)))
    assert len(r.operaciones) == 3
    assert eventos(r, "pausa_del_guardian") == 5


def test_perdida_del_dia() -> None:
    """Un 3 % al día sobre el capital: dos pérdidas (−4 %) bloquean el resto del día. Los ciclos
    de M15 caben a 24 por día: el día siguiente vuelve a operar."""
    filas = CICLO * 30
    r = correr(filas, grafo([stop(0.5), prop(perdida_diaria_pct=3.0)], riesgo=lotes(400)))
    # El día del bróker empieza a las 22:00 UTC: las 30 horas son dos días, con dos cada uno.
    horas = [(o["entrada_ts"] // 10**9 // 3600 + 2) // 24 for o in r.operaciones.to_pylist()]
    assert [horas.count(d) for d in sorted(set(horas))] == [2, 2]


def test_objetivo_cumplido() -> None:
    """Cada ciclo gana 100 (1 %): con el objetivo del 3 % deja de operar tras tres."""
    g = grafo([stop(0.5), objetivo(1.0), prop(perdida_total_pct=10.0, objetivo_pct=3.0)],
              riesgo=lotes(100))  # fmt: skip
    r = correr(GANA * 6, g)
    assert len(r.operaciones) == 3


def test_cierra_la_posicion_abierta() -> None:
    """Una posición con el stop lejos que pierde 400 por barra: al abrir la barra en que la
    equity cruza el suelo del 5 %, se cierra con motivo prop_firm."""
    filas = [*plano(5), (100.0, 101.0, 99.9, 101.0)] + [
        (101.0 - i, 101.0 - i, 100.0 - i, 100.0 - i) for i in range(6)
    ]
    r = correr(filas, grafo([stop(20.0), prop(perdida_total_pct=5.0)], riesgo=lotes(400)))
    ops = r.operaciones.to_pylist()
    assert len(ops) == 1 and ops[0]["motivo"] == "prop_firm"
    assert ops[0]["neto"] < -500


def test_sin_limites_no_cambia_nada() -> None:
    con = correr(CICLO * 8, grafo([stop(0.5), prop(perdida_total_pct=90.0)], riesgo=lotes(400)))
    sin = correr(CICLO * 8, grafo([stop(0.5)], riesgo=lotes(400)))
    assert con.operaciones.to_pylist() == sin.operaciones.to_pylist()


def test_un_solo_nodo_de_prop_firm_por_grafo() -> None:
    import pytest

    from core.graph.migrar import GrafoInvalido

    otro = {**prop(perdida_total_pct=5.0), "id": "prop2"}
    with pytest.raises(GrafoInvalido) as e:
        grafo([stop(0.5), prop(perdida_total_pct=5.0), otro], riesgo=lotes(400))
    assert any(x.codigo == "G13" for x in e.value.errores)


def test_el_objetivo_espera_los_dias_minimos() -> None:
    """Con dos días operados como mínimo, el +3 % del primer día no basta: sigue operando y se
    detiene en cuanto entra el segundo día (revisión del cierre de la fase 6a)."""
    guardia = prop(perdida_total_pct=10.0, objetivo_pct=3.0, dias_min=2)
    g = grafo([stop(0.5), objetivo(1.0), guardia], riesgo=lotes(100))
    ops = correr(GANA * 30, g).operaciones.to_pylist()
    dias = [(o["entrada_ts"] // 10**9 // 3600 + 2) // 24 for o in ops]
    assert len(ops) > 3
    assert dias.count(max(dias)) == 1 and len(set(dias)) == 2
