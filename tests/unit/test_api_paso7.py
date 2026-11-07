"""API del paso 7 de la Fase 4: datos, proyectos (resumen y ZIP) y ajustes."""

import io
import json
import time
import zipfile
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from api.app import crear_app
from core.trials.registro import Registro
from tests.unit.test_backtest_cli import entorno  # noqa: F401  (fixture)


def esperar(c: TestClient, id_: str, tope: float = 240) -> dict[str, Any]:
    limite = time.monotonic() + tope
    while time.monotonic() < limite:
        t: dict[str, Any] = c.get(f"/api/trabajos/{id_}").json()
        if t["estado"] in ("hecho", "fallido", "cancelado", "interrumpido"):
            return t
        time.sleep(0.1)
    raise AssertionError(f"el trabajo no terminó: {t}")


def backtest_de_version(c: TestClient, grafo: dict[str, Any]) -> tuple[dict[str, Any], str]:
    p = c.post("/api/proyectos", json={"nombre": "Oro"}).json()
    e = c.post(f"/api/proyectos/{p['id']}/estrategias", json={"nombre": "Cruce"}).json()
    v = c.post(f"/api/estrategias/{e['id']}/versiones", json={"grafo": grafo}).json()
    pedido = {
        "tipo": "backtest",
        "opciones": {"data": "XAUUSD", "tf": "H1"},
        "version": {"estrategia": e["id"], "numero": v["numero"]},
    }
    t = esperar(c, c.post("/api/trabajos", json=pedido).json()["id"])
    assert t["estado"] == "hecho", t["error"]
    return {"proyecto": p, "estrategia": e, "version": v}, t["resultado"]["carpeta"]


def test_proyectos_resumen_enlace_y_zip(entorno: Path) -> None:  # noqa: F811
    raiz = entorno / "almacen"
    grafo = json.loads((entorno / "cruce.json").read_text(encoding="utf-8"))
    with TestClient(crear_app(raiz)) as c:
        ids, carpeta = backtest_de_version(c, grafo)
        e = ids["estrategia"]
        info = c.get("/api/resultados/carpeta", params={"ruta": carpeta}).json()
        assert info["versiones"] == [
            {"estrategia": e["id"], "numero": 1, "nombre": "Cruce",
             "proyecto_id": ids["proyecto"]["id"]}
        ]  # fmt: skip
        [p] = c.get("/api/proyectos/resumen").json()
        [s] = p["estrategias"]
        assert (s["nombre"], s["versiones"], s["resultados"], s["pruebas"]) == ("Cruce", 1, 1, 1)
        assert s["ultimo_resultado"]["tipo"] == "backtest" and s["validacion"] is None

        r = c.get(f"/api/proyectos/{p['id']}/zip")
        assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
        assert 'filename="forja-Oro.zip"' in r.headers["content-disposition"]
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            nombres = z.namelist()
        assert f"manifiestos/{carpeta.split('/')[-1]}.json" in nombres
        assert not any(n.startswith("resultados/") for n in nombres)
        con = c.get(f"/api/proyectos/{p['id']}/zip", params={"resultados": True}).content
        assert c.get("/api/proyectos/999/zip").status_code == 404

    # A otro almacén: el proyecto llega con sus versiones; la N no viaja.
    with TestClient(crear_app(entorno / "otro")) as c2:
        assert c2.post("/api/proyectos/importar", content=b"").status_code == 422
        assert c2.post("/api/proyectos/importar", content=b"no").status_code == 422
        zip_ = {"content-type": "application/zip"}
        r = c2.post("/api/proyectos/importar", content=con, headers=zip_)
        assert r.status_code == 201, r.text
        imp = r.json()
        assert (imp["estrategias"], imp["versiones"]) == (1, 1)
        assert imp["pruebas_en_origen"] == {"Cruce": 1}
        assert len(imp["resultados_copiados"]) == 1 and "no viajan" in imp["aviso"]
        assert c2.post("/api/proyectos/importar", content=con).status_code == 409
        [p2] = c2.get("/api/proyectos/resumen").json()
        [s2] = p2["estrategias"]
        assert s2["resultados"] == 1 and s2["pruebas"] == 0  # el registro de aquí está vacío


def test_repetir_no_corre_otra_estrategia_con_el_mismo_fichero(entorno: Path) -> None:  # noqa: F811
    raiz = entorno / "almacen"
    grafo = json.loads((entorno / "cruce.json").read_text(encoding="utf-8"))
    with TestClient(crear_app(raiz)) as c:
        ids, carpeta = backtest_de_version(c, grafo)
        fichero = raiz / "estrategias" / f"e{ids['estrategia']['id']}" / "v1.json"
        otro = json.loads(fichero.read_text(encoding="utf-8"))
        [n] = [n for n in otro["nodos"] if n["id"] == "ema_rapida"]
        n["params"]["periodo"]["valor"] = 33
        fichero.write_text(json.dumps(otro), encoding="utf-8")
        r = c.post("/api/resultados/repetir", json={"carpeta": carpeta})
        assert r.status_code == 422 and "ya no es la estrategia" in r.text
        # Si falta, sale de la versión guardada con esa lógica.
        fichero.unlink()
        t = esperar(c, c.post("/api/resultados/repetir", json={"carpeta": carpeta}).json()["id"])
        assert t["estado"] == "hecho", t["error"]
        assert fichero.is_file()
    with Registro(raiz / "forja.sqlite") as reg:
        assert reg._con.execute("SELECT count(*) FROM prueba").fetchone()[0] == 1


def test_los_reportes_html_se_sirven_aislados(entorno: Path) -> None:  # noqa: F811
    raiz = entorno / "almacen"
    d = raiz / "resultados" / "x"
    d.mkdir(parents=True)
    (d / "reporte.html").write_text("<script>fetch('/api/trabajos')</script>", encoding="utf-8")
    with TestClient(crear_app(raiz)) as c:
        r = c.get("/api/resultados/fichero", params={"ruta": "resultados/x/reporte.html"})
    assert r.status_code == 200
    assert r.headers["content-security-policy"].startswith("sandbox")
    assert "allow-same-origin" not in r.headers["content-security-policy"]


def test_datos(entorno: Path) -> None:  # noqa: F811
    raiz = entorno / "almacen"
    with TestClient(crear_app(raiz)) as c:
        [s] = c.get("/api/datos/catalogo").json()
        assert s["simbolo"] == "XAUUSD" and s["ficha"] and s["corte"] is None
        # El lienzo fija el corte al mirar las velas; desde ahí, se cuenta el holdout.
        c.get("/api/resultados/carpeta", params={"ruta": "resultados"})  # no fija nada
        assert c.post(
            "/api/lienzo/vista-previa",
            json={"grafo": json.loads((entorno / "cruce.json").read_text()), "simbolo": "XAUUSD",
                  "tf": "H1"},
        ).status_code == 200  # fmt: skip
        d = c.get("/api/datos/simbolos/xauusd").json()
        [p] = d["particiones"]
        assert d["corte"] and p["barras_holdout"] > 0
        assert p["barras_antes_del_corte"] + p["barras_holdout"] == 96 * 120
        assert d["ficha"]["simbolo"] == "XAUUSD"
        assert c.get("/api/datos/simbolos/NADA").status_code == 404
        ms = {m["simbolo"]: m for m in c.get("/api/datos/mercados").json()}
        assert ms["XAUUSD"]["descargado"] is False and ms["XAUUSD"]["fuente"] == "dukascopy"
        assert c.get("/api/datos/descargas").json() == []


def test_ajustes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FORJA_MT5", raising=False)
    raiz = tmp_path / "almacen"
    with TestClient(crear_app(raiz)) as c:
        a = c.get("/api/ajustes").json()
        assert a["ajustes"]["slippage"] == "spread" and a["error"] is None
        assert a["mt5"]["origen"] == "por_defecto"
        assert a["slippage_por_defecto"]["spread"] == 0.25
        assert a["costes_por_clase"]["estado"] in ("propuesta", "aprobada")
        mt5 = tmp_path / "MT5"
        mt5.mkdir()
        (mt5 / "terminal64.exe").write_bytes(b"")
        nuevo = {"ruta_mt5": str(mt5), "slippage": "fijo", "slippage_valor": 2, "capital": 5000}
        r = c.put("/api/ajustes", json=nuevo).json()
        assert r["mt5"] == {"ruta": str(mt5), "origen": "ajustes", "terminal": True,
                            "metaeditor": False}  # fmt: skip
        assert r["ajustes"]["capital"] == 5000
        assert c.app.state.cola.entorno["FORJA_MT5"] == str(mt5)  # type: ignore[attr-defined]
        assert c.put("/api/ajustes", json={"sin_costes": True}).status_code == 422
        assert c.put("/api/ajustes", json={"capital": -1}).status_code == 422
    (raiz / "ajustes.json").write_text("{", encoding="utf-8")
    with TestClient(crear_app(raiz)) as c:
        a = c.get("/api/ajustes").json()
        assert a["error"] and a["mt5"]["origen"] == "por_defecto"


def test_la_variable_de_entorno_manda_sobre_los_ajustes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FORJA_MT5", str(tmp_path / "del-entorno"))
    with TestClient(crear_app(tmp_path / "almacen")) as c:
        r = c.put("/api/ajustes", json={"ruta_mt5": str(tmp_path / "otra")}).json()
        assert r["mt5"]["origen"] == "entorno"
        assert c.app.state.cola.entorno["FORJA_MT5"] == str(tmp_path / "del-entorno")  # type: ignore[attr-defined]


def test_descargar_por_la_api_llega_a_la_cola(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with TestClient(crear_app(tmp_path / "almacen")) as c:
        r = c.post("/api/trabajos", json={"tipo": "descargar", "opciones": {"simbolo": "EURUSD"}})
        assert r.status_code == 422  # sin --fuente no sabe de dónde
        malo = {"tipo": "descargar", "opciones": {"fuente": "otra", "simbolo": "EURUSD"}}
        assert c.post("/api/trabajos", json=malo).status_code == 422
        fuera = {"tipo": "descargar", "opciones": {"fuente": "binance", "simbolo": "NOEXISTE"}}
        r = c.post("/api/trabajos", json=fuera)
        assert r.status_code == 422 and "catálogo" in r.text
        todos = {"tipo": "descargar", "opciones": {"todos": True}}
        assert c.post("/api/trabajos", json=todos).status_code == 422
        assert c.get("/api/trabajos").json() == []  # nada llegó a la cola


def test_la_paridad_desde_la_interfaz_no_entra_en_el_holdout(entorno: Path) -> None:  # noqa: F811
    """Su pantalla enseña beneficio: desde la interfaz termina antes del corte (ADR-0037)."""
    raiz = entorno / "almacen"
    grafo = json.loads((entorno / "cruce.json").read_text(encoding="utf-8"))
    with TestClient(crear_app(raiz)) as c:
        ids, _ = backtest_de_version(c, grafo)  # fija el corte del activo
        corte = c.get("/api/datos/catalogo").json()[0]["corte"]
        version = {"estrategia": ids["estrategia"]["id"], "numero": 1}
        dentro = {"tipo": "paridad", "version": version,
                  "opciones": {"data": "XAUUSD", "desde": corte[:10], "hasta": "2099-01-31"}}  # fmt: skip
        r = c.post("/api/trabajos", json=dentro)
        assert r.status_code == 422 and "holdout" in r.text
        assert all(t["tipo"] != "paridad" for t in c.get("/api/trabajos").json())


def test_resultado_importado_se_marca_y_no_toma_la_n_de_otro(entorno: Path) -> None:  # noqa: F811
    raiz = entorno / "almacen"
    grafo = json.loads((entorno / "cruce.json").read_text(encoding="utf-8"))
    with TestClient(crear_app(raiz)) as c:
        _, carpeta = backtest_de_version(c, grafo)
        info = c.get("/api/resultados/carpeta", params={"ruta": carpeta}).json()
        assert info["importado"] is False and info["pruebas_familia"] == 1
        # Un manifiesto cuyo prueba_id apunta a una prueba de otra estrategia: sin N.
        m = raiz / carpeta / "manifest.json"
        d = json.loads(m.read_text(encoding="utf-8"))
        d["estrategia"]["hash_logica"] = "0" * 64
        m.write_text(json.dumps(d), encoding="utf-8")
        (raiz / carpeta / "importado.json").write_text("{}", encoding="utf-8")
        info = c.get("/api/resultados/carpeta", params={"ruta": carpeta}).json()
        assert info["importado"] is True and info["pruebas_familia"] is None
