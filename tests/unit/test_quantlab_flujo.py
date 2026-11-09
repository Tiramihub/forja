"""Flujos del Quant Lab de punta a punta: el CLI, el registro, el corte del holdout y la API."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cli.main import main
from core.data.almacen import Almacen
from core.trials.registro import Registro
from core.validate.sinteticas import Ventaja, serie_sintetica
from tests.calibration import estrategias as e


@pytest.fixture
def almacen(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    t = serie_sintetica(dias=500, semilla=3, ventaja=Ventaja(hora=10, barras=4, delta=0.004))
    Almacen(tmp_path).escribir({("XAUUSD", "H1"): t}, fuente="dukascopy")
    monkeypatch.setenv("FORJA_DATA_STORE", str(tmp_path))
    (tmp_path / "e.json").write_text(e.ventaja().model_dump_json(), encoding="utf-8")
    return tmp_path


def _estudio(raiz: Path) -> dict:  # type: ignore[type-arg]
    carpeta = next((raiz / "resultados").glob("quantlab-*"))
    datos: dict = json.loads((carpeta / "estudio.json").read_text("utf-8"))  # type: ignore[type-arg]
    return datos


def test_el_estudio_ve_la_ventaja_plantada_y_cuenta_en_el_registro(almacen: Path) -> None:
    ruta = str(almacen / "e.json")
    codigo = main(["quantlab", ruta, "--puerto", "senal_largo", "--data", "XAUUSD",
                   "--permutaciones", "300"])  # fmt: skip
    assert codigo == 0
    d = _estudio(almacen)
    est = d["estudio"]
    assert d["puertos"] == ["senal_largo.senal"]
    assert est["p_corregido"] < 0.05
    assert est["veredicto"] != "sin_ventaja"
    assert d["corte"] and est["contexto"]["hasta"] < _ns(d["corte"])  # nada del holdout
    with Registro(almacen / "forja.sqlite") as reg:
        assert reg.contar(d["familia"]) == 1
    # Otra variante (otra dirección) es otra prueba de la familia del indicador.
    assert main(["quantlab", ruta, "--puerto", "senal_largo", "--data", "XAUUSD",
                 "--direccion", "corto", "--permutaciones", "100"]) == 0  # fmt: skip
    with Registro(almacen / "forja.sqlite") as reg:
        assert reg.contar(d["familia"]) == 2


def test_fusionar_dos_puertos_da_su_diversidad(almacen: Path) -> None:
    ruta = str(almacen / "e.json")
    assert main(["quantlab", ruta, "--puerto", "sube", "--puerto", "en_hora", "--data", "XAUUSD",
                 "--permutaciones", "100"]) == 0  # fmt: skip
    d = _estudio(almacen)
    assert d["modo"] == "todas" and d["diversidad"]["n_senales"] == 2
    assert 1.0 <= d["diversidad"]["n_efectivo"] <= 2.0


def test_la_inversa_anota_cada_combinacion(almacen: Path) -> None:
    """El grafo de la ventaja solo optimiza las salidas por tiempo de sus dos órdenes (2 a 6
    barras cada una): la señal no cambia, todas las combinaciones la reproducen, y las 25 cuentan
    en el registro."""
    from core.data.ficha import fichas_ejemplo
    from core.data.formato import ts_a_iso
    from core.engine.mercado import construir
    from core.flujos.backtest import elegir_dataset
    from core.quantlab.herramientas import senal_de

    a = Almacen(almacen)
    ds = elegir_dataset(a, "XAUUSD", None)
    m = construir(a.leer(ds.dataset_id, "XAUUSD", "H1"), "H1", "H1", fichas_ejemplo()["XAUUSD"])
    s = senal_de(e.ventaja(), "senal_largo", m)
    marcas = [ts_a_iso(int(t)) for t in m.barra.ts[s][:15]]
    args = ["inversa", str(almacen / "e.json"), "--puerto", "senal_largo", "--data", "XAUUSD"]
    for x in marcas:
        args += ["--marca", x]
    assert main(args) == 0
    carpeta = next((almacen / "resultados").glob("inversa-*"))
    d = json.loads((carpeta / "inversa.json").read_text("utf-8"))
    assert d["probadas"] == 25 and d["pruebas_en_familia"] == 25
    # Las 15 marcas son las primeras señales: todas tienen una señal cerca, pero la señal sigue
    # disparando después, así que la precisión es baja.
    assert d["mejores"][0]["exhaustividad"] == pytest.approx(1.0)
    assert d["mejores"][0]["precision"] < 0.5


def _ns(iso: str) -> int:
    from core.flujos.backtest import a_ns

    return a_ns(iso)


def test_api_recrear_como_ea(almacen: Path) -> None:
    from api.app import crear_app

    cliente = TestClient(crear_app(almacen))
    g = json.loads((almacen / "e.json").read_text("utf-8"))
    r = cliente.post("/api/quantlab/puertos", json={"grafo": g})
    assert r.status_code == 200 and "senal_largo.senal" in r.json()["puertos"]
    r = cliente.post("/api/quantlab/recrear", json={
        "grafo": g, "puerto": "senal_largo", "direccion": "largo",
        "salidas": {"mae_ganadoras_p75": 1.0, "mfe_ganadoras_p50": 2.0,
                    "mae_perdedoras_p50": 1.5, "stop_atr": 1.2, "objetivo_atr": 2.4},
    })  # fmt: skip
    assert r.status_code == 200, r.text
    nodos = r.json()["grafo"]["nodos"]
    stop = next(n for n in nodos if n["tipo"] == "salida.stop_atr")
    assert stop["params"]["multiplo"]["valor"] == 1.2
    assert sum(n["tipo"] == "orden.mercado" for n in nodos) == 1


def test_el_analisis_de_mercado_cuenta_cada_patron(almacen: Path) -> None:
    assert main(["mercado", "--data", "XAUUSD", "--tf", "H1"]) == 0
    carpeta = next((almacen / "resultados").glob("mercado-*"))
    d = json.loads((carpeta / "mercado.json").read_text("utf-8"))
    assert len(d["secciones"]) >= 14
    assert d["pruebas_en_familia"] == d["patrones_mirados"] > 40
    # La ventaja plantada (a las 10 del bróker, en la dirección de la barra anterior) no es de
    # una sola dirección: el análisis de hora sola no tiene por qué verla, pero nada del holdout.
    assert d["hasta"] < d["corte"]


def test_el_escaner_corre_las_8_familias_y_las_anota(almacen: Path) -> None:
    assert main(["escaner", "--data", "XAUUSD", "--tf", "H1", "--barras", "1500"]) == 0
    carpeta = next((almacen / "resultados").glob("escaner-*"))
    d = json.loads((carpeta / "escaner.json").read_text("utf-8"))
    assert [f["familia"] for f in d["familias"]][0] == "tendencia" and len(d["familias"]) == 8
    assert all(len(f["metricas"]) == 14 for f in d["familias"])
    assert sum(f["marca"] == "best" for f in d["familias"]) <= 1
    assert d["hasta"] < d["corte"]
