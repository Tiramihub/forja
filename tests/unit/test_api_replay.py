"""Las rutas del replay (plan de la fase 7, §4)."""

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.app import crear_app
from core.data.almacen import Almacen
from core.data.formato import ts_a_iso
from core.flujos.backtest import a_ns
from core.validate.sinteticas import serie_sintetica

REF = Path(__file__).resolve().parents[1] / "paridad" / "estrategias"


@pytest.fixture
def cliente(tmp_path: Path) -> Iterator[TestClient]:
    Almacen(tmp_path).escribir({("XAUUSD", "H1"): serie_sintetica(dias=200, semilla=4)},
                               fuente="dukascopy")  # fmt: skip
    with TestClient(crear_app(tmp_path, tareas={}, ligeros=1, web=None)) as c:
        yield c


def test_velas_sesion_y_guardado(cliente: TestClient) -> None:
    grafo = json.loads((REF / "01_cruce_ema.json").read_text(encoding="utf-8"))
    r = cliente.post("/api/replay/velas", json={"simbolo": "xauusd", "tf": "H1",
                                                "desde": "2015-01-01", "barras": 300,
                                                "grafo": grafo})  # fmt: skip
    assert r.status_code == 200, r.text
    v = r.json()
    assert len(v["t"]) == 300 and len(v["lineas"]) == 2
    corte = a_ns(v["corte_holdout"])
    assert max(v["t"]) * 10**9 < corte
    ts = [x * 10**9 for x in v["t"]]
    pet = {"simbolo": "XAUUSD", "tf": "H1", "desde": ts_a_iso(ts[0]), "hasta": ts_a_iso(ts[120]),
           "ordenes": [{"ts": ts_a_iso(ts[100]), "accion": "compra", "stop": 2.0},
                       {"ts": ts_a_iso(ts[110]), "accion": "cerrar"}]}  # fmt: skip
    s = cliente.post("/api/replay/sesion", json=pet)
    assert s.status_code == 200, s.text
    d = s.json()
    assert len(d["operaciones"]) == 1 and d["aviso"] == "Resultados sobre datos pasados."
    assert d["operaciones"][0]["motivo"] in ("senal_contraria", "stop")
    assert d["operaciones"][0]["entrada_t"] == v["t"][101] and len(d["equity_t"]) == 121
    assert d["metricas"]["n"] == 1

    g = cliente.post("/api/replay/sesiones", json=pet | {"nombre": "oro", "posicion": pet["hasta"]})
    sid = g.json()["id"]
    assert cliente.get(f"/api/replay/sesiones/{sid}").json()["nombre"] == "oro"
    r = cliente.put(f"/api/replay/sesiones/{sid}", json=pet | {"nombre": "oro b"})
    assert r.status_code == 200
    assert [x["nombre"] for x in cliente.get("/api/replay/sesiones").json()] == ["oro b"]
    assert cliente.get("/api/replay/sesiones/" + "0" * 32).status_code == 404


def test_el_holdout_no_se_pide(cliente: TestClient) -> None:
    v = cliente.post(
        "/api/replay/velas",
        json={"simbolo": "XAUUSD", "tf": "H1", "desde": "2015-01-01", "barras": 1},
    ).json()
    corte = v["corte_holdout"]
    r = cliente.post("/api/replay/velas", json={"simbolo": "XAUUSD", "tf": "H1", "desde": corte})
    assert r.status_code == 422 and "holdout" in r.json()["detail"]
    r = cliente.post("/api/replay/sesion", json={"simbolo": "XAUUSD", "tf": "H1", "desde": corte,
                                                 "hasta": corte})  # fmt: skip
    assert r.status_code == 422
    # Pedir más allá del corte se queda en el corte.
    s = cliente.post(
        "/api/replay/sesion",
        json={"simbolo": "XAUUSD", "tf": "H1", "desde": "2015-01-01", "hasta": "2100-01-01"},
    )
    assert s.status_code == 200 and a_ns(s.json()["hasta"]) < a_ns(corte)
