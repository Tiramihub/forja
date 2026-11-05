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
    assert r["regimen"] is None and "fase 5" in r["regimen_aviso"]
    grafo["nodos"] = [n for n in grafo["nodos"] if not n["tipo"].startswith("salida.")]
    r = cliente.post("/api/lienzo/salud", json={"grafo": grafo}).json()
    assert r["salud"]["pct"] < 100.0 and "G09" in {f["codigo"] for f in r["salud"]["fallos"]}
