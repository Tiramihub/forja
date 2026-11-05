"""Aviso de progreso de los flujos largos (plan de la Fase 4, §1). Sin él, todo funciona igual."""

from pathlib import Path

import pytest

from core.data.almacen import Almacen
from core.flujos.backtest import backtest
from core.progreso import Avance, avisar
from core.trials.registro import Registro
from core.validate.suite import ConfigValidacion, validar
from tests.calibration import estrategias as e
from tests.conftest import FIXTURES
from tests.unit.test_backtest_cli import entorno  # noqa: F401  (fixture)
from tests.unit.test_robustez import tabla_ventaja


def test_avance_y_fraccion() -> None:
    a = Avance("motor", 2, 4)
    assert a.fraccion == 0.5
    vistos: list[Avance] = []
    avisar(vistos.append, "x", 1, 2, "detalle")
    avisar(None, "x", 2, 2)  # sin aviso no pasa nada
    assert vistos == [Avance("x", 1, 2, "detalle")]
    with pytest.raises(ValueError):
        Avance("x", 3, 2)


def _secuencia_correcta(vistos: list[Avance]) -> None:
    assert vistos, "no avisó de nada"
    pasos = [a.paso for a in vistos]
    assert pasos == sorted(pasos)
    assert len({a.pasos for a in vistos}) == 1
    assert vistos[-1].fraccion == 1.0


def test_backtest_avisa_y_da_lo_mismo(entorno: Path) -> None:  # noqa: F811
    almacen = Almacen(entorno / "almacen")
    estrategia = FIXTURES / "grafos" / "valido_cruce_ema.json"
    vistos: list[Avance] = []
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        a = backtest(
            estrategia, "XAUUSD", "H1", almacen=almacen, registro=reg, progreso=vistos.append
        )
        b = backtest(estrategia, "XAUUSD", "H1", almacen=almacen, registro=reg)
    _secuencia_correcta(vistos)
    assert [x.etapa for x in vistos] == ["datos", "motor", "metricas", "reporte"]
    assert (a.prueba_id, a.metricas) == (b.prueba_id, b.metricas)


def test_la_suite_avisa_capa_a_capa(tmp_path: Path) -> None:
    vistos: list[Avance] = []
    with Registro(tmp_path / "forja.sqlite") as reg:
        inf = validar(
            e.ventaja(), tabla_ventaja(), simbolo="SINT", ficha=e.ficha_sintetica(), tf_base="H1",
            tf="H1", registro=reg, config=ConfigValidacion.rapida(), progreso=vistos.append,
        )  # fmt: skip
    _secuencia_correcta(vistos)
    etapas = [x.etapa for x in vistos]
    assert etapas[0] == "seleccion" and etapas[-1] == "veredicto"
    # Si cae antes, los pasos que no se evalúan se saltan, y el último sigue siendo el 100 %.
    assert inf.veredicto in ("rechazado", "fragil", "moderado", "robusto")
