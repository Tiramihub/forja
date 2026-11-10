"""El estudio de portafolio de punta a punta: estrategias en activos distintos, el periodo común
antes de los cortes, sus medidas y el registro."""

from pathlib import Path

import pytest

from core.data.almacen import Almacen
from core.flujos.backtest import a_ns
from core.flujos.portafolio import Miembro, estudio_portafolio
from core.trials.registro import Registro
from core.validate.sinteticas import Ventaja, serie_sintetica
from tests.calibration import estrategias as e


@pytest.fixture
def almacen(tmp_path: Path) -> Path:
    a = Almacen(tmp_path)
    a.escribir({("XAUUSD", "H1"): serie_sintetica(dias=500, semilla=3,
                ventaja=Ventaja(hora=10, barras=4, delta=0.004))}, fuente="dukascopy")  # fmt: skip
    a.escribir({("EURUSD", "H1"): serie_sintetica(dias=500, semilla=7)}, fuente="dukascopy")
    return tmp_path


def test_estudio_de_dos_estrategias(almacen: Path) -> None:
    miembros = [
        Miembro("ventaja · XAUUSD", e.ventaja(), "XAUUSD", "H1", "robusto"),
        Miembro("azar · EURUSD", e.azar(5, "largo", 0.05), "EURUSD", "H1"),
        Miembro("ventaja · EURUSD", e.ventaja(), "EURUSD", "H1", "fragil"),
    ]
    with Registro(almacen / "forja.sqlite") as reg:
        r = estudio_portafolio(
            miembros,
            almacen=Almacen(almacen),
            registro=reg,
            metodo="minima_varianza",
            riesgo_total_pct=3.0,
            simulaciones=300,
        )
        assert r.prueba_id > 0
    d = r.datos
    assert abs(sum(d["pesos"].values()) - 1.0) < 1e-9
    assert all(a_ns(d["hasta"]) < a_ns(m["corte"]) for m in d["miembros"])  # nada del holdout
    assert len(d["correlacion"]["pearson"]) == 3 and d["walk_forward"] is not None
    assert sum(d["riesgo_repartido"].values()) == pytest.approx(3.0)
    assert any("sin veredicto" in a for a in r.avisos) and any("fragil" in a for a in r.avisos)
    assert d["nota"] == "Resultados sobre datos pasados."
    assert (r.carpeta / "portafolio.json").exists()


def test_un_solo_miembro_no_es_portafolio(almacen: Path) -> None:
    with (
        Registro(almacen / "forja.sqlite") as reg,
        pytest.raises(ValueError, match="dos estrategias"),
    ):
        estudio_portafolio(
            [Miembro("a", e.ventaja(), "XAUUSD", "H1")], almacen=Almacen(almacen), registro=reg
        )
