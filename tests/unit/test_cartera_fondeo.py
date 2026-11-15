"""La cartera para el challenge (plan de la fase 12, §3): juntar días es prudente (suma lo peor de
cada día); dos estrategias sin correlación dan menos drawdown juntas que solas; solo entran las de
correlación baja y validadas; cada cartera evaluada suma a la N."""

import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from core.data.almacen import Almacen
from core.flujos.cartera_fondeo import cartera_fondeo, correlacion, miembro
from core.flujos.validar import validar_en_almacen
from core.propfirm import Dias, Fase, PerfilProp, ids_de_dias, juntar_dias
from core.trials.registro import Registro
from core.validate.config import ConfigValidacion
from core.validate.sinteticas import Ventaja, serie_sintetica
from tests.calibration import estrategias as e

PERFIL = PerfilProp(nombre="genérico", capital=10_000.0,
                    fases=[Fase(objetivo_pct=8.0, dias_min=4), Fase(objetivo_pct=5.0, dias_min=4)],
                    perdida_diaria_pct=5.0, perdida_total_pct=10.0, tarifa=100.0)  # fmt: skip
CFG = ConfigValidacion.rapida().model_copy(update={"reducida": False})


def test_juntar_dias_es_prudente() -> None:
    a = Dias(np.array([0.01, -0.02, 0.0]), np.array([-0.01, -0.03, 0.0]),
             np.array([0.02, 0.0, 0.01]), np.array([True, True, False]), 1000.0)  # fmt: skip
    b = Dias(np.array([0.005, 0.01]), np.array([-0.002, 0.0]), np.array([0.01, 0.02]),
             np.array([False, True]), 1000.0)  # fmt: skip
    ids, d = juntar_dias([(np.array([10, 11, 12]), a), (np.array([11, 12]), b)])
    assert ids.tolist() == [11, 12]  # solo los días que tienen las dos
    assert d.cierre.tolist() == pytest.approx([-0.015, 0.01])
    assert d.minimo.tolist() == pytest.approx([-0.032, 0.0])  # lo peor de cada una, sumado
    assert d.operado.tolist() == [True, True]
    with pytest.raises(ValueError):
        juntar_dias([(np.array([1]), a), (np.array([5]), b)])
    assert ids_de_dias(np.array([3, 3, 4, 4, 4, 7])).tolist() == [3, 4, 7]


@pytest.fixture(scope="module")
def validaciones(tmp_path_factory: pytest.TempPathFactory) -> tuple[Almacen, list[Path]]:
    """La misma estrategia de ventaja, validada en dos activos con series independientes."""
    raiz = tmp_path_factory.mktemp("cartera")
    a = Almacen(raiz / "almacen")
    for s, semilla in (("XAUUSD", 8), ("ES", 9)):
        t = serie_sintetica(dias=10 * 260, semilla=semilla, vol_diaria=0.005,
                            ventaja=Ventaja(hora=10, barras=4, delta=0.0008))  # fmt: skip
        a.escribir({(s, "H1"): t}, fuente="dukascopy")
    carpetas = []
    with Registro(a.raiz / "forja.sqlite") as reg:
        for s in ("XAUUSD", "ES"):
            v = validar_en_almacen(e.ventaja(), s, "H1", almacen=a, registro=reg, config=CFG)
            carpetas.append(v.carpeta)
    return a, carpetas


def test_dos_sin_correlacion_juntas_suavizan(validaciones: tuple[Almacen, list[Path]]) -> None:
    a, carpetas = validaciones
    with Registro(a.raiz / "forja.sqlite") as reg:
        x, y = (miembro(c, PERFIL, almacen=a, registro=reg) for c in carpetas)
    assert x.veredicto in ("robusto", "moderado") and y.veredicto in ("robusto", "moderado")
    c = correlacion(x, y)
    assert abs(c) < 0.3, c
    _, d = juntar_dias([(x.ids, x.dias), (y.ids, y.dias)])

    def ratio(d: Dias) -> float:
        return float(d.cierre.mean() / d.cierre.std())

    assert ratio(d) > max(ratio(x.dias), ratio(y.dias))  # más rendimiento por unidad de vaivén


def test_la_cartera_se_simula_y_cuenta(validaciones: tuple[Almacen, list[Path]]) -> None:
    a, carpetas = validaciones
    with Registro(a.raiz / "forja.sqlite") as reg:
        antes = int(reg._con.execute("SELECT COUNT(*) FROM prueba").fetchone()[0])
        r = cartera_fondeo(carpetas, PERFIL, almacen=a, registro=reg, simulaciones=400,
                           factores=[0.5, 1.0, 2.0])  # fmt: skip
        despues = int(reg._con.execute("SELECT COUNT(*) FROM prueba").fetchone()[0])
        assert reg.aperturas("XAUUSD") == 0 and reg.aperturas("ES") == 0
    d = r.datos
    assert len(d["carteras"]) == 1 and despues == antes + 1  # una pareja, una prueba
    cart = d["carteras"][0]
    assert sorted(cart["activos"]) == ["ES H1", "XAUUSD H1"]
    assert cart["confirmado"]["factor_riesgo"] in (0.5, 1.0, 2.0)
    assert (r.carpeta / "cartera.json").exists()


def test_una_correlacion_alta_no_entra(validaciones: tuple[Almacen, list[Path]]) -> None:
    """La misma validación dos veces: correlación 1, ninguna cartera."""
    a, carpetas = validaciones
    with Registro(a.raiz / "forja.sqlite") as reg:
        r = cartera_fondeo([carpetas[0], carpetas[0]], PERFIL, almacen=a, registro=reg,
                           simulaciones=200, factores=[1.0])  # fmt: skip
    assert r.datos["carteras"] == []


def test_la_cli(
    validaciones: tuple[Almacen, list[Path]],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from cli.main import main

    a, carpetas = validaciones
    monkeypatch.setenv("FORJA_DATA_STORE", str(a.raiz))
    perfil = tmp_path / "perfil.json"
    perfil.write_text(PERFIL.model_dump_json(), encoding="utf-8")
    assert main(["cartera-fondeo", *map(str, carpetas), "--perfil", str(perfil),
                 "--simulaciones", "200"]) == 0  # fmt: skip
    salida = capsys.readouterr().out
    assert "2 estrategias, 1 carteras" in salida and "datos pasados" in salida


def test_un_miembro_no_operable_con_el_capital_del_perfil_hunde_la_cartera(
    validaciones: tuple[Almacen, list[Path]],
) -> None:
    """Se copia la validación de XAUUSD y sus cortos piden 0,002 lotes (mínimo de la ficha: 0,01):
    con lotes reales pierde la mitad de sus entradas. La cartera la avisa y no sale apta."""
    a, carpetas = validaciones
    copia = carpetas[0].parent / "validacion-no-operable"
    if copia.exists():
        shutil.rmtree(copia)
    shutil.copytree(carpetas[0], copia)
    g = json.loads((copia / "estrategia.json").read_text(encoding="utf-8"))
    cortos = next(n for n in g["nodos"] if n["id"] == "riesgo_corto")
    cortos["params"]["lotes"] = {"valor": 0.002}
    (copia / "estrategia.json").write_text(json.dumps(g), encoding="utf-8")
    with Registro(a.raiz / "forja.sqlite") as reg:
        r = cartera_fondeo([copia, carpetas[1]], PERFIL, almacen=a, registro=reg,
                           simulaciones=200, factores=[1.0])  # fmt: skip
    miembros = {m["carpeta"]: m["operabilidad"] for m in r.datos["miembros"]}
    assert miembros[f"resultados/{copia.name}"]["operable"] is False
    assert miembros[f"resultados/{carpetas[1].name}"]["operable"] is True
    assert any("no es operable" in x for x in r.avisos)
    assert len(r.datos["carteras"]) == 1
    crit = r.datos["carteras"][0]["criterio"]
    assert not crit["apta"] and "operabilidad" in crit["motivos"] and crit["operable"] is False
