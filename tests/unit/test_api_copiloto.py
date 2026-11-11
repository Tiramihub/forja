"""Las rutas del Copilot (fase 6b), con un proveedor falso: proponer, registrar y aceptar."""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from api.app import crear_app
from copiloto.proveedores import NoDisponible, Respuesta
from tests.unit.test_copiloto import CAMBIO, SIN_STOP, Guion, grafo


@pytest.fixture
def guion() -> Guion:
    return Guion()


@pytest.fixture
def cliente(tmp_path: Path, guion: Guion) -> Iterator[TestClient]:
    app = crear_app(tmp_path, tareas={}, ligeros=1, web=None, copiloto=lambda: guion)
    with TestClient(app) as c:
        yield c


def test_proponer_registra_la_conversacion(
    cliente: TestClient, guion: Guion, tmp_path: Path
) -> None:
    guion.respuestas += [{"explicacion": "Quito el stop.", "operaciones": [SIN_STOP]},
                         {"explicacion": "Más rápida.", "operaciones": [CAMBIO]}]  # fmt: skip
    r = cliente.post("/api/copiloto/proponer", json={"grafo": grafo(), "mensaje": "más rápida"})
    assert r.status_code == 200
    d = r.json()
    assert d["intentos"] == 2 and len(d["operaciones"]) == 1 and not d["errores"]
    assert d["grafo"]["nodos"][0]["params"]["periodo"]["valor"] == 10 and d["local"] is False
    [ruta] = list((tmp_path / "copiloto" / "conversaciones").glob("*/*.json"))
    guardada = json.loads(ruta.read_text(encoding="utf-8"))
    assert guardada["id"] == d["conversacion"] and len(guardada["intentos"]) == 2
    assert guardada["aceptadas"] is None and guardada["hash_propuesto"]
    assert len(list((tmp_path / "copiloto" / "sistemas").glob("*.txt"))) == 1

    a = cliente.post(f"/api/copiloto/conversaciones/{d['conversacion']}/aceptadas",
                     json={"indices": [0], "grafo": d["grafo"]})  # fmt: skip
    assert a.status_code == 200 and a.json()["aceptadas"]["indices"] == [0]
    assert cliente.post(f"/api/copiloto/conversaciones/{d['conversacion']}/aceptadas",
                        json={"indices": [5]}).status_code == 422  # fmt: skip
    assert cliente.post("/api/copiloto/conversaciones/no-existe/aceptadas",
                        json={"indices": []}).status_code == 404  # fmt: skip


def test_sin_ningun_motor_responde_503(tmp_path: Path) -> None:
    class Caido:
        nombre = "claude_code"

        def pedir(self, *a: Any, **k: Any) -> Respuesta:
            raise NoDisponible("sin Claude Code ni Ollama")

    app = crear_app(tmp_path, tareas={}, ligeros=1, web=None, copiloto=Caido)
    with TestClient(app) as c:
        r = c.post("/api/copiloto/proponer", json={"grafo": grafo(), "mensaje": "hola"})
    assert r.status_code == 503 and "no está disponible" in r.json()["detail"]


def test_estado_del_copiloto(cliente: TestClient) -> None:
    d = cliente.get("/api/copiloto/estado").json()
    assert d["claude_code"]["modelo"] == "claude-opus-5-5"
    assert d["ollama"]["modelo"] == "gemma4:12b-it-qat"


def test_aplicar_una_parte(cliente: TestClient) -> None:
    r = cliente.post("/api/copiloto/aplicar", json={"grafo": grafo(), "operaciones": [CAMBIO]})
    assert (
        r.json()["errores"] == []
        and r.json()["grafo"]["nodos"][0]["params"]["periodo"]["valor"] == 10
    )
    r = cliente.post("/api/copiloto/aplicar", json={"grafo": grafo(), "operaciones": [SIN_STOP]})
    assert any(e["codigo"] == "G09" for e in r.json()["errores"])
    malo = CAMBIO | {"nodo": "nadie"}
    r = cliente.post("/api/copiloto/aplicar", json={"grafo": grafo(), "operaciones": [malo]})
    assert r.json()["grafo"] is None and "nadie" in r.json()["errores"][0]["mensaje"]


def test_auditar_devuelve_reglas_y_opinion(cliente: TestClient, guion: Guion) -> None:
    guion.respuestas.append({"explicacion": "Le falta un objetivo.", "operaciones": []})
    d = grafo()
    d["excepcion_sin_stop"] = "prueba"
    r = cliente.post("/api/copiloto/proponer", json={"grafo": d, "funcion": "auditar",
                                                     "simbolo": "XAUUSD"})  # fmt: skip
    assert r.status_code == 200
    assert "sin_stop" in {x["codigo"] for x in r.json()["reglas"]}
    assert r.json()["explicacion"] == "Le falta un objetivo." and "sin_stop" in guion.mensajes[0]
    assert cliente.post("/api/copiloto/proponer", json={"grafo": d}).status_code == 422


def test_importar_un_ea(cliente: TestClient, guion: Guion) -> None:
    from tests.unit.test_importar_ea import CRUCE_MQL5

    r = cliente.post("/api/importar-ea", json={"codigo": CRUCE_MQL5, "nombre": "cruce.mq5"})
    assert r.status_code == 200 and r.json()["origen"] == "patrones" and r.json()["grafo"]
    # Lo que no entiende va al Copilot, con el código y las líneas dudosas.
    from tests.unit.test_legendario import OPS

    guion.respuestas.append({"explicacion": "Hecho.", "operaciones": OPS})
    r = cliente.post(
        "/api/copiloto/importar-ea", json={"codigo": "void OnTick(){}", "nombre": "a.mq5"}
    )
    assert r.status_code == 200 and "void OnTick" in guion.mensajes[-1]
    assert any("MT5" in a for a in r.json()["avisos"])
