"""`forja fondeo` (plan de la fase 12, §2 y §4): el criterio caso a caso; de punta a punta, una
estrategia con ventaja sale apta con el riesgo del ajuste y la misma con el riesgo disparado rompe
la regla diaria; sin ventaja no se simula; un EA de Forja entra por `importar-ea`; nunca abre el
holdout."""

from pathlib import Path
from typing import Any

import pytest

from cli.main import main
from core.data.almacen import Almacen
from core.flujos.fondeo import EANoImportable, criterio, fondeo, grafo_de
from core.flujos.propfirm import escalar_riesgo
from core.mql.generador import generar
from core.propfirm import Fase, PerfilProp
from core.trials.registro import Registro
from core.validate.config import ConfigValidacion
from core.validate.sinteticas import Ventaja, serie_sintetica
from tests.calibration import estrategias as e

PERFIL = PerfilProp(nombre="genérico", capital=10_000.0,
                    fases=[Fase(objetivo_pct=8.0, dias_min=4), Fase(objetivo_pct=5.0, dias_min=4)],
                    perdida_diaria_pct=5.0, perdida_total_pct=10.0, tarifa=100.0)  # fmt: skip
CFG = ConfigValidacion.rapida().model_copy(update={"reducida": False})


def _sim(p: float, diaria: float = 0.0, total: float = 0.0, pago: float = 500.0,
         coste: float | None = 100.0) -> dict[str, Any]:  # fmt: skip
    return {"p_pasar": p, "p_violar": {"diaria": diaria, "total": total, "tiempo": 0.0},
            "pago_medio": pago, "coste_por_pase": coste}  # fmt: skip


def test_criterio_caso_a_caso() -> None:
    assert criterio("robusto", False, _sim(0.6), 0, None, PERFIL)["apta"]
    assert criterio("moderado", False, _sim(0.4, 0.1, 0.05), 0, None, PERFIL)["apta"]
    casos = {
        "validacion": criterio("rechazado", False, None, 0, None, PERFIL),
        "reducida": criterio("robusto", True, _sim(0.6), 0, None, PERFIL),
        "pasar": criterio("robusto", False, _sim(0.39), 0, None, PERFIL),
        "romper": criterio("robusto", False, _sim(0.6, 0.1, 0.06), 0, None, PERFIL),
        "coste": criterio("robusto", False, _sim(0.6, pago=90.0), 0, None, PERFIL),
    }
    for motivo, c in casos.items():
        assert not c["apta"] and c["motivos"] == [motivo], motivo
    assert not criterio("robusto", False, _sim(0.6, pago=0.0, coste=0.0), 0, None, PERFIL)["apta"]
    finde = PERFIL.model_copy(update={"fin_de_semana": True, "noticias": True})
    c = criterio("robusto", False, _sim(0.6), 3, [{"x": 1}], finde)
    assert c["motivos"] == ["fin_de_semana", "noticias"]
    assert criterio("robusto", False, _sim(0.6), 3, [{"x": 1}], PERFIL)["apta"]  # sin esas reglas


@pytest.fixture
def almacen(tmp_path: Path) -> Almacen:
    t = serie_sintetica(dias=10 * 260, semilla=8, vol_diaria=0.005,
                        ventaja=Ventaja(hora=10, barras=4, delta=0.0008))  # fmt: skip
    a = Almacen(tmp_path / "almacen")
    a.escribir({("XAUUSD", "H1"): t}, fuente="dukascopy")
    return a


def test_con_ventaja_apta_y_sin_holdout(almacen: Almacen, tmp_path: Path) -> None:
    ruta = tmp_path / "ventaja.json"
    ruta.write_text(e.ventaja().model_dump_json(exclude_none=True), encoding="utf-8")
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        r = fondeo(ruta, "XAUUSD", PERFIL, almacen=almacen, registro=reg, config=CFG,
                   simulaciones=600)  # fmt: skip
        assert reg.aperturas("XAUUSD") == 0  # nunca abre el holdout
    d = r.datos
    assert d["validacion"]["veredicto"] in ("robusto", "moderado"), d["avisos"]
    c = d["prop"]["confirmado"]
    assert d["criterio"]["apta"], (d["criterio"], c)
    assert c["p_pasar"] >= 0.4 and c["factor_riesgo"] > 0
    assert (r.carpeta / "fondeo.json").exists()
    from fastapi.testclient import TestClient

    from api.app import crear_app
    from workers.tareas import TAREAS

    with TestClient(crear_app(almacen.raiz, TAREAS)) as cli:
        [fila] = cli.get("/api/fondeo").json()
    assert fila["modo"] == "fondeo" and fila["apta"] is True and fila["perfil"] == "genérico"


def test_el_riesgo_disparado_rompe_la_diaria(almacen: Almacen, tmp_path: Path) -> None:
    """La misma estrategia con 40 veces el lote y sin ajuste posible por debajo: rompe la regla."""
    from core.flujos.propfirm import estudio_prop

    g = escalar_riesgo(e.ventaja(), 40.0)
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        p = estudio_prop(g, "XAUUSD", PERFIL, almacen=almacen, registro=reg, factores=[1.0],
                         simulaciones=400)  # fmt: skip
    c = p.datos["confirmado"]
    crit = criterio("robusto", False, c, 0, None, PERFIL)
    assert "romper" in crit["motivos"] and not crit["apta"]


def test_sin_ventaja_no_se_simula(tmp_path: Path) -> None:
    t = serie_sintetica(dias=4 * 260, semilla=21, vol_diaria=0.005)
    a = Almacen(tmp_path / "almacen")
    a.escribir({("XAUUSD", "H1"): t}, fuente="dukascopy")
    ruta = tmp_path / "azar.json"
    ruta.write_text(e.ventaja().model_dump_json(exclude_none=True), encoding="utf-8")
    with Registro(a.raiz / "forja.sqlite") as reg:
        r = fondeo(ruta, "XAUUSD", PERFIL, almacen=a, registro=reg, config=CFG, simulaciones=300)
    assert r.datos["validacion"]["veredicto"] == "rechazado"
    assert r.datos["prop"] is None and r.datos["criterio"]["motivos"][0] == "validacion"
    assert not r.datos["criterio"]["apta"]


def test_un_ea_de_forja_entra_por_importar(tmp_path: Path) -> None:
    ea = tmp_path / "MiEA.mq5"
    ea.write_text(generar(e.ventaja()), encoding="utf-8")
    ruta = grafo_de(ea, tmp_path / "importados")
    assert ruta.suffix == ".json" and ruta.exists()
    malo = tmp_path / "Raro.mq5"
    malo.write_text("void OnTick() { }\n", encoding="utf-8")
    with pytest.raises(EANoImportable):
        grafo_de(malo, tmp_path / "importados")
    js = tmp_path / "g.json"
    assert grafo_de(js, tmp_path) == js


def test_la_cli(almacen: Almacen, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                capsys: Any) -> None:  # fmt: skip
    monkeypatch.setenv("FORJA_DATA_STORE", str(almacen.raiz))
    ruta = tmp_path / "ventaja.json"
    ruta.write_text(e.ventaja().model_dump_json(exclude_none=True), encoding="utf-8")
    perfil = tmp_path / "perfil.json"
    perfil.write_text(PERFIL.model_dump_json(), encoding="utf-8")
    assert main(["fondeo", str(ruta), "--data", "XAUUSD", "--perfil", str(perfil), "--rapida",
                 "--simulaciones", "300"]) == 0  # fmt: skip
    salida = capsys.readouterr().out
    assert "no apta" in salida and "reducida" in salida and "datos pasados" in salida
