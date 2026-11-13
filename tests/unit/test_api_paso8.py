"""API del paso 8 de la Fase 4: biblioteca, asistente, Blueprint y huella."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from api.app import crear_app
from core.blueprint.plantillas import REFERENCIA
from core.regime.clasificador import ESTADOS
from core.trials.registro import Registro
from tests.unit.test_backtest_cli import entorno  # noqa: F401  (fixture)


def test_biblioteca_y_usar_una_plantilla(tmp_path: Path) -> None:
    with TestClient(crear_app(tmp_path / "almacen")) as c:
        lista = c.get("/api/biblioteca").json()
        from core.blueprint.plantillas import FONDEO

        fondeo = [f for f in FONDEO.glob("*.json") if f.stem != "resultados"]
        assert len(lista) == 5 + len(list(REFERENCIA.glob("*.json"))) + len(fondeo)
        base = {x["id"]: x for x in lista if x["origen"] == "base"}
        assert set(base) == {"base-cruce_medias", "base-ruptura_donchian",
                             "base-reversion_rsi_bollinger", "base-supertrend",
                             "base-ruptura_sesion"}  # fmt: skip
        assert base["base-supertrend"]["perfil"] == "tendencia"
        # Sin datos del símbolo no hay Hurst, pero la lista sale.
        sin = c.get("/api/biblioteca", params={"simbolo": "XAUUSD"}).json()
        assert all(x["hurst"] is None and x["compatibilidad"] == "sin_lectura" for x in sin)
        d = c.get("/api/biblioteca/base-supertrend").json()
        assert d["blueprint"]["entrada"]["familia"] == "supertrend"
        assert "no es un backtest" in d["huella"]["aviso"]
        assert c.get("/api/biblioteca/nada").status_code == 404

        p = c.post("/api/proyectos", json={"nombre": "Oro"}).json()
        r = c.post("/api/biblioteca/base-cruce_medias/usar", json={"proyecto": p["id"]})
        assert r.status_code == 201
        e = r.json()["estrategia"]
        assert e["nombre"] == "Cruce de medias"
        [v] = c.get(f"/api/estrategias/{e['id']}/versiones").json()
        assert v["comentario"].startswith("Desde la plantilla")
        otra = c.post("/api/biblioteca/base-cruce_medias/usar", json={"proyecto": p["id"]})
        assert otra.status_code == 409  # mismo nombre en el proyecto
    # Usar una plantilla no suma nada al registro.
    with Registro(tmp_path / "almacen" / "forja.sqlite") as reg:
        assert reg._con.execute("SELECT count(*) FROM prueba").fetchone()[0] == 0


def test_blueprint(tmp_path: Path) -> None:
    with TestClient(crear_app(tmp_path / "almacen")) as c:
        bp = {"nombre": "Mi ruptura", "entrada": {"familia": "ruptura_donchian", "barras": 55}}
        r = c.post("/api/blueprint/grafo", json=bp).json()
        assert r["grafo"]["nombre"] == "Mi ruptura"
        assert len(r["pasos"]["guiado"]) == 6 and len(r["pasos"]["avanzado"]) == 9
        assert [x["estado"] for x in r["lista_de_control"]][-5:] == ["pendiente"] * 5
        malo = c.post("/api/blueprint/grafo", json={"nombre": "x", "riesgo_valor": 50})
        assert malo.status_code == 422 and "10 %" in malo.text
        p = c.post("/api/proyectos", json={"nombre": "Oro"}).json()
        g = c.post("/api/blueprint/guardar", json={"proyecto": p["id"], "blueprint": bp})
        assert g.status_code == 201 and g.json()["version"]["numero"] == 1


def test_asistente_y_huella_con_datos(entorno: Path) -> None:  # noqa: F811
    raiz = entorno / "almacen"
    grafo = json.loads((entorno / "cruce.json").read_text(encoding="utf-8"))
    with TestClient(crear_app(raiz)) as c:
        a = c.post("/api/asistente", json={"estilo": "intradia", "simbolo": "xauusd",
                                           "riesgo": "medio"}).json()  # fmt: skip
        assert a["hurst"] is not None and a["blueprint"]["timeframe"] == "H1"
        assert a["blueprint"]["riesgo_valor"] == 1.0 and a["plantilla"].startswith("base-")
        sin = c.post("/api/asistente", json={"estilo": "swing", "simbolo": "NADA",
                                             "riesgo": "bajo"}).json()  # fmt: skip
        assert sin["hurst"] is None and "sin datos" in sin["motivo"]
        assert c.post("/api/asistente", json={"estilo": "x", "simbolo": "A",
                                              "riesgo": "bajo"}).status_code == 422  # fmt: skip
        h = c.post("/api/lienzo/huella", json={"grafo": grafo, "simbolo": "XAUUSD"}).json()
        assert h["perfil"] == "tendencia" and h["hurst"] is not None
        assert h["compatibilidad"] in ("a_favor", "en_contra", "neutra")
        corte = c.get("/api/datos/catalogo").json()[0]["corte"]
        assert corte is not None  # el Hurst se calcula solo antes del corte
    with Registro(raiz / "forja.sqlite") as reg:
        assert reg._con.execute("SELECT count(*) FROM prueba").fetchone()[0] == 0


def test_regimen_del_activo_sin_el_holdout(entorno: Path) -> None:  # noqa: F811
    """El régimen de la barra superior, el analizador y la biblioteca: con las barras anteriores
    al corte (ADR-0037), y sin sumar a la N."""
    raiz = entorno / "almacen"
    grafo = json.loads((entorno / "cruce.json").read_text(encoding="utf-8"))
    with TestClient(crear_app(raiz)) as c:
        s = c.post("/api/lienzo/salud", json={"grafo": grafo, "simbolo": "XAUUSD"}).json()
        assert s["regimen"] in ESTADOS and "corte del holdout" in s["regimen_aviso"]
        a = c.get("/api/datos/simbolos/xauusd/regimen", params={"tf": "H1"}).json()
        assert a["estado_al_corte"] == s["regimen"] and a["tf"] == "H1"
        assert len(a["transicion"]) == 7 and "corte del holdout" in a["aviso"]
        corte = c.get("/api/datos/catalogo").json()[0]["corte"]
        assert corte is not None
        assert c.get("/api/datos/simbolos/NADA/regimen").status_code == 404
        lista = c.get("/api/biblioteca", params={"simbolo": "XAUUSD"}).json()
        base = next(x for x in lista if x["id"] == "base-cruce_medias")
        assert base["regimen"] in ESTADOS
        assert base["compat_regimen"] in ("a_favor", "en_contra", "neutra")
    with Registro(raiz / "forja.sqlite") as reg:
        assert reg._con.execute("SELECT count(*) FROM prueba").fetchone()[0] == 0
