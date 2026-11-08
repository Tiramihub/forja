"""API de la Fase 4 (plan, §2 y §7): lecturas, proyectos y trabajos con progreso.

La prueba central es la de igualdad: un backtest lanzado por la API deja la misma prueba y el
mismo manifiesto que el mismo comando del CLI. Es lo que asegura que la API no repite lógica.
"""

import json
import sqlite3
import time
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from api.app import crear_app
from cli.main import main
from core.data.almacen import Almacen
from core.progreso import Progreso, avisar
from core.trials.manifiesto import Manifiesto
from core.trials.registro import Registro
from tests.unit.test_backtest_cli import entorno  # noqa: F401  (fixture)
from workers.cola import Tarea
from workers.tareas import TAREAS

GRAFO = Path("tests/paridad/estrategias/01_cruce_ema.json")


def _lenta(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    """Un trabajo de prueba que avisa muchas veces: para cancelarlo a medias."""
    n = int(opciones.get("pasos", 400))
    for i in range(1, n + 1):
        avisar(progreso, "espera", i, n)
        time.sleep(0.02)
    return {"pasos": n}


PRUEBA = TAREAS | {"lenta": Tarea("tests.unit.test_api:_lenta", pesada=True)}


@pytest.fixture
def cliente(tmp_path: Path) -> Iterator[TestClient]:
    with TestClient(crear_app(tmp_path / "almacen", PRUEBA)) as c:
        yield c


def esperar(c: TestClient, id_: str, estados: tuple[str, ...], tope: float = 240) -> dict[str, Any]:
    limite = time.monotonic() + tope
    while time.monotonic() < limite:
        t: dict[str, Any] = c.get(f"/api/trabajos/{id_}").json()
        if t["estado"] in estados:
            return t
        time.sleep(0.1)
    raise AssertionError(f"el trabajo no llegó a {estados}: {t}")


def test_estado_catalogo_y_validacion(cliente: TestClient) -> None:
    e = cliente.get("/api/estado").json()
    assert "no promete rentabilidad" in e["aviso"]
    tipos = {n["tipo"] for n in cliente.get("/api/catalogo").json()}
    assert {"indicador.ema", "orden.mercado", "salida.stop_fijo"} <= tipos
    grafo = json.loads(GRAFO.read_text(encoding="utf-8"))
    assert cliente.post("/api/grafos/validar", json=grafo).json() == {"valido": True, "errores": []}
    grafo["nodos"] = [n for n in grafo["nodos"] if not n["tipo"].startswith("salida.")]
    r = cliente.post("/api/grafos/validar", json=grafo).json()
    assert not r["valido"] and {x["codigo"] for x in r["errores"]} == {"G09"}
    r = cliente.post("/api/grafos/validar", json={"nodos": []}).json()
    assert r["errores"][0]["codigo"] == "G00"


def test_proyectos_versiones_y_diferencia(cliente: TestClient) -> None:
    p = cliente.post("/api/proyectos", json={"nombre": "Oro"}).json()
    assert cliente.post("/api/proyectos", json={"nombre": "Oro"}).status_code == 409
    e = cliente.post(f"/api/proyectos/{p['id']}/estrategias", json={"nombre": "Cruce"}).json()
    grafo = json.loads(GRAFO.read_text(encoding="utf-8"))
    url = f"/api/estrategias/{e['id']}/versiones"
    v1 = cliente.post(url, json={"grafo": grafo, "comentario": "uno"}).json()
    grafo["nodos"][0]["params"]["periodo"]["valor"] = 30
    v2 = cliente.post(url, json={"grafo": grafo, "comentario": "dos"}).json()
    assert (v1["numero"], v2["numero"]) == (1, 2)
    assert [v["numero"] for v in cliente.get(url).json()] == [1, 2]
    assert cliente.get(f"{url}/1").json()["id"] == grafo["id"]
    d = cliente.get(f"/api/estrategias/{e['id']}/diferencia", params={"a": 1, "b": 2}).json()
    assert [(c["nodo"], c["campo"]) for c in d["cambiados"]] == [("rapida", "params.periodo.valor")]
    sin_stop = {**grafo, "nodos": [n for n in grafo["nodos"] if "stop" not in n["id"]]}
    r = cliente.post(url, json={"grafo": sin_stop, "comentario": "mal"})
    assert r.status_code == 422 and "G09" in json.dumps(r.json())


def test_lo_que_necesita_el_lienzo(cliente: TestClient) -> None:
    """Compatibilidad de puertos sacada del núcleo, abrir migrando y leer una estrategia."""
    from core.graph.tipos import TipoPuerto, compatible

    t = cliente.get("/api/puertos").json()
    assert t["tipos"] == [x.value for x in TipoPuerto]
    for s in TipoPuerto:
        for e in TipoPuerto:
            assert (e.value in t["compatibles"][s.value]) == compatible(salida=s, entrada=e)
    viejo = json.loads(Path("tests/fixtures/grafos/valido_cruce_ema.json").read_text("utf-8"))
    assert viejo["schema_version"] == "1.0"
    r = cliente.post("/api/grafos/abrir", json=viejo).json()
    assert r["grafo"]["schema_version"] == "1.1" and r["errores"] == []
    r = cliente.post("/api/grafos/abrir", json={"schema_version": "0.1"}).json()
    assert r["grafo"] is None and r["errores"][0]["codigo"] == "G00"
    sin_stop = {**viejo, "nodos": [n for n in viejo["nodos"] if n["id"] != "stop"]}
    r = cliente.post("/api/grafos/abrir", json=sin_stop).json()
    assert r["grafo"]["schema_version"] == "1.1" and r["errores"][0]["codigo"] == "G09"
    p = cliente.post("/api/proyectos", json={"nombre": "Oro"}).json()
    e = cliente.post(f"/api/proyectos/{p['id']}/estrategias", json={"nombre": "Cruce"}).json()
    assert cliente.get(f"/api/estrategias/{e['id']}").json() == e
    assert cliente.get("/api/estrategias/999").status_code == 404


def test_la_copia_del_catalogo_de_la_web_esta_al_dia(cliente: TestClient) -> None:
    from scripts.catalogo_para_web import DESTINO, datos, texto

    assert (DESTINO / "catalogo.json").read_text(encoding="utf-8") == texto(datos(cliente)), (
        "regenera la copia: uv run python scripts/catalogo_para_web.py"
    )


def test_sirve_la_interfaz_compilada_sin_tapar_la_api(tmp_path: Path) -> None:
    web = tmp_path / "dist"
    (web / "assets").mkdir(parents=True)
    (web / "index.html").write_text("<p>forja</p>", encoding="utf-8")
    (web / "assets" / "a.js").write_text("1", encoding="utf-8")
    (tmp_path / "secreto.txt").write_text("no", encoding="utf-8")
    with TestClient(crear_app(tmp_path / "almacen", PRUEBA, web=web)) as c:
        assert c.get("/").text == "<p>forja</p>"
        assert c.get("/lienzo/3").text == "<p>forja</p>"  # ruta de React Router
        assert c.get("/assets/a.js").text == "1"
        assert c.get("/%2E%2E/secreto.txt").text == "<p>forja</p>"
        assert c.get("/api/no-existe").status_code == 404
        assert c.get("/api/estado").json()["forja"]


def test_opciones_que_no_valen_no_llegan_a_la_cola(cliente: TestClient) -> None:
    r = cliente.post("/api/trabajos", json={"tipo": "backtest", "opciones": {"estrategia": "a"}})
    assert r.status_code == 422 and "--data" in r.json()["detail"]
    r = cliente.post("/api/trabajos", json={"tipo": "minar", "opciones": {}})
    assert r.status_code == 422
    assert cliente.get("/api/trabajos").json() == []


def test_un_backtest_por_la_api_es_el_mismo_que_por_el_cli(
    entorno: Path,  # noqa: F811
    capsys: pytest.CaptureFixture[str],
) -> None:
    raiz = entorno / "almacen"
    assert main(["backtest", "cruce.json", "--data", "XAUUSD", "--tf", "H1"]) == 0
    assert "prueba 1:" in capsys.readouterr().out
    with Registro(raiz / "forja.sqlite") as reg:
        cli = reg.obtener(1)
    manifiesto_cli = Manifiesto.leer(raiz / cli.manifiesto_ruta)

    with TestClient(crear_app(raiz)) as c:
        opciones = {"estrategia": "cruce.json", "data": "XAUUSD", "tf": "H1"}
        t = c.post("/api/trabajos", json={"tipo": "backtest", "opciones": opciones}).json()
        assert t["estado"] == "en_cola"
        t = esperar(c, t["id"], ("hecho", "fallido"))
        assert t["estado"] == "hecho", t["error"]
        # La misma prueba: repetirla no suma a la N.
        assert t["resultado"]["prueba_id"] == 1
        assert t["avance"]["fraccion"] == 1.0
        eventos = [
            json.loads(x[6:]) for x in c.get(f"/api/trabajos/{t['id']}/eventos").text.split("\n\n")
            if x.startswith("data: ")
        ]  # fmt: skip
        assert eventos[-1]["estado"] == "hecho"
    with Registro(raiz / "forja.sqlite") as reg:
        assert reg.contar(cli.hash_familia, cuenta_seleccion=None) == 1
    manifiesto_api = Manifiesto.leer(raiz / t["resultado"]["carpeta"] / "manifest.json")
    assert manifiesto_api.argumentos() == manifiesto_cli.argumentos()
    assert manifiesto_api.costes == manifiesto_cli.costes
    assert manifiesto_api.verificar(almacen=Almacen(raiz), base=entorno, registro=None) == []


def test_trabajo_sobre_una_version_resultados_y_repetir(
    entorno: Path,  # noqa: F811
) -> None:
    """Un backtest de una versión guardada: su manifiesto lleva el hash de esa versión, sus
    ficheros se leen por la API y repetirlo da la misma prueba sin sumar a la N."""
    raiz = entorno / "almacen"
    grafo = json.loads((entorno / "cruce.json").read_text(encoding="utf-8"))
    with TestClient(crear_app(raiz)) as c:
        p = c.post("/api/proyectos", json={"nombre": "Oro"}).json()
        e = c.post(f"/api/proyectos/{p['id']}/estrategias", json={"nombre": "Cruce"}).json()
        v = c.post(f"/api/estrategias/{e['id']}/versiones", json={"grafo": grafo}).json()
        pedido = {
            "tipo": "backtest",
            "opciones": {"data": "XAUUSD", "tf": "H1"},
            "version": {"estrategia": e["id"], "numero": v["numero"]},
        }
        t = esperar(c, c.post("/api/trabajos", json=pedido).json()["id"], ("hecho", "fallido"))
        assert t["estado"] == "hecho", t["error"]
        carpeta = t["resultado"]["carpeta"]
        m = Manifiesto.leer(raiz / carpeta / "manifest.json")
        assert m.estrategia.hash_completo == v["hash"]
        assert [x["id"] for x in c.get("/api/trabajos", params={"estrategia": e["id"]}).json()] == [
            t["id"]
        ]
        assert c.get("/api/trabajos", params={"estrategia": e["id"] + 1}).json() == []
        info = c.get("/api/resultados/carpeta", params={"ruta": carpeta}).json()
        nombres = {f["nombre"] for f in info["ficheros"]}
        assert {"manifest.json", "metricas.json", "operaciones.parquet"} <= nombres
        assert info["manifiesto"]["argumentos"][:2] == ["forja", "backtest"]
        assert info["pruebas_familia"] == 1
        # El lienzo enseña la misma N para ese grafo.
        assert c.post("/api/lienzo/salud", json={"grafo": grafo}).json()["pruebas"] == 1
        metricas = c.get("/api/resultados/fichero", params={"ruta": f"{carpeta}/metricas.json"})
        assert "operaciones" in metricas.json()
        ops = c.get("/api/resultados/fichero", params={"ruta": f"{carpeta}/operaciones.parquet"})
        assert ops.json()["total"] == len(ops.json()["filas"]) > 0
        assert c.get("/api/resultados/fichero", params={"ruta": "forja.sqlite"}).status_code == 404
        fuera = {"ruta": "resultados/../forja.sqlite"}
        assert c.get("/api/resultados/fichero", params=fuera).status_code == 404
        velas = c.get("/api/resultados/velas", params={"ruta": carpeta}).json()
        corte_ns = int(datetime.fromisoformat(velas["corte_holdout"]).timestamp() * 1e9)
        assert velas["tf"] == "H1" and 0 < len(velas["ts"]) <= 5000
        assert max(velas["ts"]) < corte_ns  # nunca el holdout
        t0 = velas["ts"][10]
        ventana = c.get("/api/resultados/velas", params={"ruta": carpeta, "desde": t0, "maximo": 5})
        assert ventana.json()["ts"] == velas["ts"][10:15] and ventana.json()["recortado"]
        r = c.post("/api/resultados/repetir", json={"carpeta": carpeta}).json()
        r = esperar(c, r["id"], ("hecho", "fallido"))
        assert r["estado"] == "hecho", r["error"]
        assert r["resultado"]["prueba_id"] == t["resultado"]["prueba_id"]
    with Registro(raiz / "forja.sqlite") as reg:
        assert reg._con.execute("SELECT count(*) FROM prueba").fetchone()[0] == 1


def test_optimizar_y_exportar_por_la_api_son_los_del_cli(
    entorno: Path,  # noqa: F811
    capsys: pytest.CaptureFixture[str],
) -> None:
    raiz = entorno / "almacen"
    base = ["cruce.json", "--data", "XAUUSD", "--tf", "H1"]
    opt = ["--metodo", "sobol", "--presupuesto", "24", "--procesos", "1", "--min-operaciones", "1"]
    assert main(["optimizar", *base, *opt]) == 0
    salida_cli = capsys.readouterr().out
    with TestClient(crear_app(raiz)) as c:
        opciones = {
            "estrategia": "cruce.json", "data": "XAUUSD", "tf": "H1", "metodo": "sobol",
            "presupuesto": 24, "procesos": 1, "min_operaciones": 1,
        }  # fmt: skip
        t = c.post("/api/trabajos", json={"tipo": "optimizar", "opciones": opciones}).json()
        t = esperar(c, t["id"], ("hecho", "fallido"))
        assert t["estado"] == "hecho", t["error"]
        assert t["avance"]["etapa"].startswith("optimizacion")
        x = c.post(
            "/api/trabajos", json={"tipo": "exportar", "opciones": {"estrategia": "cruce.json"}}
        )
        x = esperar(c, x.json()["id"], ("hecho", "fallido"))
        assert x["estado"] == "hecho", x["error"]
    top = t["resultado"]["top"]
    primero = ", ".join(f"{k}={v}" for k, v in top[0]["valores"].items())
    assert primero in salida_cli  # el mismo Top que el comando
    assert (raiz / x["resultado"]["fichero"]).read_text("ascii").startswith("//")


def test_cancelar_un_trabajo_que_corre(cliente: TestClient) -> None:
    t = cliente.post("/api/trabajos", json={"tipo": "lenta", "opciones": {"pasos": 2000}}).json()
    esperar(cliente, t["id"], ("corriendo",), tope=60)
    limite = time.monotonic() + 60
    while not (cliente.get(f"/api/trabajos/{t['id']}").json()["avance"] or {}).get("paso"):
        assert time.monotonic() < limite
        time.sleep(0.05)
    assert cliente.post(f"/api/trabajos/{t['id']}/cancelar").json() == {"cancelado": True}
    fin = esperar(cliente, t["id"], ("cancelado", "hecho", "fallido"), tope=60)
    assert fin["estado"] == "cancelado"
    assert fin["avance"]["paso"] < 2000
    assert cliente.post(f"/api/trabajos/{t['id']}/cancelar").json() == {"cancelado": False}


def test_al_reiniciar_lo_que_quedo_a_medias_queda_interrumpido(tmp_path: Path) -> None:
    raiz = tmp_path / "almacen"
    with TestClient(crear_app(raiz, PRUEBA)) as c:
        id_ = c.post("/api/trabajos", json={"tipo": "lenta", "opciones": {"pasos": 1}}).json()["id"]
        esperar(c, id_, ("hecho",), tope=60)
    con = sqlite3.connect(raiz / "trabajos.sqlite")
    with con:
        con.execute("UPDATE trabajo SET estado = 'corriendo'")
    con.close()
    with TestClient(crear_app(raiz, PRUEBA)) as c:
        assert c.get(f"/api/trabajos/{id_}").json()["estado"] == "interrumpido"


def test_copias_de_seguridad_al_arrancar(tmp_path: Path) -> None:
    raiz = tmp_path / "almacen"
    with TestClient(crear_app(raiz, PRUEBA)) as c:
        c.post("/api/proyectos", json={"nombre": "Oro"})
    with TestClient(crear_app(raiz, PRUEBA)):
        pass
    assert list((raiz / "copias").glob("proyectos-*.sqlite"))


# --- lienzo (ADR-0036 y ADR-0037) ---------------------------------------------------


def test_vista_previa_y_flujo_terminan_en_el_corte_y_no_registran(
    entorno: Path,  # noqa: F811
) -> None:
    raiz = entorno / "almacen"
    grafo = json.loads((entorno / "cruce.json").read_text(encoding="utf-8"))
    pet = {"grafo": grafo, "simbolo": "XAUUSD", "tf": "H1", "ventana": 100}
    with TestClient(crear_app(raiz)) as c:
        assert c.get("/api/datos/simbolos").json() == [{"simbolo": "XAUUSD", "ficha": True}]
        v = c.post("/api/lienzo/vista-previa", json=pet).json()
        f = c.post("/api/lienzo/flujo", json=pet).json()
        mal = c.post("/api/lienzo/vista-previa", json=pet | {"simbolo": "NOEXISTE"})
    with Registro(raiz / "forja.sqlite") as reg:
        corte = reg.corte("XAUUSD")
        assert reg._con.execute("SELECT count(*) FROM prueba").fetchone()[0] == 0
    assert corte is not None and v["corte_holdout"].startswith(corte[:10])
    assert len(v["ts"]) == 100
    corte_ns = int(datetime.fromisoformat(v["corte_holdout"]).timestamp() * 1e9)
    assert max(v["ts"]) < corte_ns
    assert set(v) >= {"senales", "entradas"} and not set(v) & {"operaciones", "neto", "metricas"}
    assert f["ordenes"] and all(0 <= x["pct"] <= 100 for x in f["cables"])
    assert mal.status_code == 422


def test_salud_riesgo_estilo_y_el_hueco_del_regimen(cliente: TestClient) -> None:
    grafo = json.loads(GRAFO.read_text(encoding="utf-8"))
    r = cliente.post("/api/lienzo/salud", json={"grafo": grafo}).json()
    assert r["salud"]["pct"] == 100.0 and r["estilo"] == "intradia"
    assert r["regimen"] is None and "Sin datos" in r["regimen_aviso"]  # sin símbolo
    assert r["pruebas"] == 0  # la N de su familia en este almacén (principio 9)
    grafo["nodos"] = [n for n in grafo["nodos"] if not n["tipo"].startswith("salida.")]
    r = cliente.post("/api/lienzo/salud", json={"grafo": grafo}).json()
    assert r["salud"]["pct"] < 100.0 and "G09" in {f["codigo"] for f in r["salud"]["fallos"]}


def test_estado_del_examen_cuenta_las_aperturas_del_activo(tmp_path: Path) -> None:
    """Antes de abrir el holdout la web enseña cuántas veces se ha abierto ya el del activo."""
    almacen = tmp_path / "almacen"
    carpeta = almacen / "resultados" / "validacion-abc"
    carpeta.mkdir(parents=True)
    (carpeta / "informe.json").write_text(json.dumps({"simbolo": "XAUUSD"}), encoding="utf-8")
    (almacen / "resultados" / "otra").mkdir()
    with TestClient(crear_app(almacen, PRUEBA)) as c:
        r = c.get("/api/resultados/examen", params={"ruta": "resultados/validacion-abc"}).json()
        assert r["simbolo"] == "XAUUSD" and r["aperturas"] == 0 and r["lista"] == []
        assert r["gastado"] is False and r["examinado"] is False
        (carpeta / "examen.json").write_text("{}", encoding="utf-8")
        r = c.get("/api/resultados/examen", params={"ruta": "resultados/validacion-abc"}).json()
        assert r["examinado"] is True
        sin_informe = c.get("/api/resultados/examen", params={"ruta": "resultados/otra"})
        assert sin_informe.status_code == 422
        fuera = c.get("/api/resultados/examen", params={"ruta": "resultados/../forja.sqlite"})
        assert fuera.status_code == 404
