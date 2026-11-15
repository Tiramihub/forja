"""El estudio de prop firm de punta a punta: el tramo de prueba antes del holdout, el ajuste del
riesgo confirmado con el motor y el registro de pruebas."""

from pathlib import Path

import pytest

from core.data.almacen import Almacen
from core.flujos.backtest import a_ns
from core.flujos.propfirm import OPERABLE_MAX, escalar_riesgo, estudio_prop
from core.graph.migrar import cargar
from core.propfirm import Fase, PerfilProp
from core.trials.registro import Registro
from core.validate.sinteticas import Ventaja, serie_sintetica
from tests.calibration import estrategias as e

PERFIL = PerfilProp(nombre="dos fases", capital=10_000.0,
                    fases=[Fase(objetivo_pct=8.0, dias_min=4), Fase(objetivo_pct=5.0)],
                    perdida_diaria_pct=5.0, perdida_total_pct=10.0, tarifa=100.0)  # fmt: skip


@pytest.fixture
def almacen(tmp_path: Path) -> Path:
    t = serie_sintetica(dias=500, semilla=3, ventaja=Ventaja(hora=10, barras=4, delta=0.004))
    Almacen(tmp_path).escribir({("XAUUSD", "H1"): t}, fuente="dukascopy")
    return tmp_path


def test_estudio_en_el_tramo_de_prueba_y_registrado(almacen: Path) -> None:
    grafo = e.ventaja()
    with Registro(almacen / "forja.sqlite") as reg:
        r = estudio_prop(grafo, "XAUUSD", PERFIL, almacen=Almacen(almacen), registro=reg,
                         factores=[0.5, 1.0, 2.0], simulaciones=500)  # fmt: skip
        d = r.datos
        assert a_ns(d["desde"]) < a_ns(d["corte"]) and a_ns(d["hasta"]) < a_ns(d["corte"])
        assert [s["factor_riesgo"] for s in d["ajuste"]] == [0.5, 1.0, 2.0]
        mejor_p = max(s["p_pasar"] for s in d["ajuste"])
        assert d["confirmado"]["factor_riesgo"] in (0.5, 1.0, 2.0)
        elegido = d["confirmado"]["factor_riesgo"]
        assert any(s["p_pasar"] == mejor_p and s["factor_riesgo"] == elegido for s in d["ajuste"])
        assert len(r.prueba_ids) == 4  # 3 factores y la confirmación
        assert d["nota"] == "Resultados sobre datos pasados."
        oper = d["operabilidad"]
        assert oper["operable"] is True
        assert {"entradas", "episodios_lote", "episodios_margen", "fraccion_perdida", "maximo",
                "ficha"} <= set(oper)  # fmt: skip
        assert oper["entradas"] > 0 and oper["maximo"] == OPERABLE_MAX
        assert oper["fraccion_perdida"] <= OPERABLE_MAX
    assert (r.carpeta / "propfirm.json").exists()


def test_escalar_riesgo() -> None:
    g = e.ventaja()
    doble = escalar_riesgo(g, 2.0)
    for a, b in zip(g.nodos, doble.nodos, strict=True):
        if a.tipo == "riesgo.lote_fijo":
            assert float(b.params["lotes"].valor) == 2 * float(a.params["lotes"].valor)  # type: ignore[union-attr]
        else:
            assert a == b


def test_no_operable_si_se_pierde_mas_del_10_por_ciento_por_lote_minimo(almacen: Path) -> None:
    """Los cortos piden 0,002 lotes, por debajo del mínimo de la ficha (0,01): con lotes reales
    se pierden, y son la mitad de las entradas. Los largos (1 lote) sí abren."""
    datos = e.ventaja().model_dump(mode="json", exclude_none=True)
    cortos = next(n for n in datos["nodos"] if n["id"] == "riesgo_corto")
    cortos["params"]["lotes"] = {"valor": 0.002}
    grafo = cargar(datos)
    with Registro(almacen / "forja.sqlite") as reg:
        r = estudio_prop(grafo, "XAUUSD", PERFIL, almacen=Almacen(almacen), registro=reg,
                         factores=[1.0], simulaciones=200)  # fmt: skip
    oper = r.datos["operabilidad"]
    assert oper["episodios_lote"] > 0
    assert oper["fraccion_perdida"] > OPERABLE_MAX
    assert oper["operable"] is False
    assert any("no operable" in a for a in r.datos["avisos"])
