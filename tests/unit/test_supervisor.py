"""Supervisor de cartera y kill switch de la cartera (plan de la fase 6, §3; ADR-0048)."""

import json
from pathlib import Path

import numpy as np
import pytest

from core.graph.migrar import cargar
from core.portfolio import supervisor as sup
from core.regime.clasificador import ESTADOS
from tests.calibration import estrategias as e


def test_reparto_por_estilo() -> None:
    w = sup.reparto(["tendencia", "tendencia", "reversion", "hibrido"])
    np.testing.assert_allclose(w, [0.2, 0.2, 0.4, 0.2])
    # Sin híbridos, su 20 % se reparte entre los demás: 50 y 50.
    np.testing.assert_allclose(sup.reparto(["tendencia", "reversion"]), [0.5, 0.5])


def test_supervisar_anade_la_pausa_por_regimen_y_valida() -> None:
    g = sup.supervisar(e.ventaja(), "tendencia")
    pausas = [n for n in g.nodos if n.tipo == "guardian.pausa_regimen"]
    assert len(pausas) == len([n for n in g.nodos if n.tipo.startswith("orden.")])
    for p in pausas:
        operan = {k for k, v in p.params.items() if v.valor == "operar"}
        assert operan == {"tendencia_alcista", "tendencia_bajista"}
    cargar(json.loads(g.model_dump_json()))  # pasa el validador (G13 incluido)


def test_supervisar_suma_las_exclusiones_de_una_pausa_existente() -> None:
    datos = json.loads(e.ventaja().model_dump_json())
    orden = next(n["id"] for n in datos["nodos"] if n["tipo"].startswith("orden."))
    parametros = {
        s: {"valor": "excluir" if s == "tendencia_alcista" else "operar"} for s in ESTADOS
    }
    datos["nodos"].append(
        {
            "id": "mia",
            "tipo": "guardian.pausa_regimen",
            "entradas": {"orden": orden},
            "params": parametros,
        }
    )
    g = sup.supervisar(cargar(datos), "tendencia")
    mia = next(n for n in g.nodos if n.id == "mia")
    assert {k for k, v in mia.params.items() if v.valor == "operar"} == {"tendencia_bajista"}
    assert sum(1 for n in g.nodos if n.tipo == "guardian.pausa_regimen") == len(
        [n for n in g.nodos if n.tipo.startswith("orden.")]
    )


def test_kill_switch_diario() -> None:
    """Pierde un 1 % al día: con el 3 % el riesgo baja a la mitad y con el 5 % se para."""
    rp = np.full(20, -0.01)
    out, dias = sup.kill_switch_diario(rp, [(3.0, "riesgo_mitad"), (5.0, "sin_nuevas")])
    # Compuesto: tras tres días va un 2,97 % abajo; tras cuatro, un 3,94 %.
    assert out[:4].tolist() == [-0.01] * 4 and out[4] == pytest.approx(-0.005)
    assert dias["parada"] > 0 and float(-out.sum()) < 0.06


def test_estudio_con_supervisor(tmp_path: Path) -> None:
    from core.data.almacen import Almacen
    from core.flujos.portafolio import Miembro, estudio_portafolio
    from core.trials.registro import Registro
    from core.validate.sinteticas import serie_sintetica

    a = Almacen(tmp_path)
    a.escribir({("XAUUSD", "H1"): serie_sintetica(dias=500, semilla=3)}, fuente="dukascopy")
    a.escribir({("EURUSD", "H1"): serie_sintetica(dias=500, semilla=7)}, fuente="dukascopy")
    miembros = [
        Miembro("a", e.ventaja(), "XAUUSD", "H1"),
        Miembro("b", e.solo_compras_cruce_ema(), "EURUSD", "H1"),
    ]
    with Registro(tmp_path / "forja.sqlite") as reg:
        r = estudio_portafolio(miembros, almacen=a, registro=reg, metodo="iguales", supervisor=True,
                               kill_switch=[(5.0, "riesgo_mitad"), (10.0, "sin_nuevas")],
                               simulaciones=200)  # fmt: skip
    d = r.datos
    assert set(d["supervisor"]) >= {"estilos", "pesos", "supervisada", "sin_supervisar"}
    assert "kill_switch" in d and set(d["kill_switch"]["dias"]) == {"mitad", "parada", "detenida"}
    assert len(list((r.carpeta / "para_cuenta").glob("*.json"))) == 2
