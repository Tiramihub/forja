"""Proyectos, estrategias y versiones (§13; plan de la Fase 4, §4)."""

import json
import sqlite3
from pathlib import Path

import pytest

from core.graph.esquema import Grafo
from core.graph.hash import hash_completo
from core.graph.migrar import cargar, cargar_fichero
from core.proyectos import Diferencia, ErrorProyectos, Proyectos, copia_de_seguridad, diferencia

ESTRATEGIAS = Path("tests/paridad/estrategias")


def grafo(nombre: str = "01_cruce_ema") -> object:
    return cargar_fichero(ESTRATEGIAS / f"{nombre}.json")


def con_param(g: object, nodo: str, param: str, valor: float) -> object:
    d = g.model_dump(mode="json")  # type: ignore[attr-defined]
    for n in d["nodos"]:
        if n["id"] == nodo:
            n["params"][param]["valor"] = valor
    return cargar(d)


@pytest.fixture
def pr(tmp_path: Path) -> Proyectos:
    with Proyectos(tmp_path / "proyectos.sqlite") as p:
        yield p


def test_jerarquia_proyecto_estrategia_version(pr: Proyectos) -> None:
    p = pr.crear_proyecto("Oro")
    e = pr.crear_estrategia(p.id, "Cruce EMA")
    assert [x.nombre for x in pr.proyectos()] == ["Oro"]
    assert [x.nombre for x in pr.estrategias(p.id)] == ["Cruce EMA"]
    assert pr.estrategia(e.id) == e and pr.estrategia(e.id + 1) is None
    v = pr.guardar(e.id, grafo(), "primera")
    assert (v.numero, v.comentario, v.hash) == (1, "primera", hash_completo(grafo()))
    assert hash_completo(pr.grafo(e.id, 1)) == hash_completo(grafo())


def test_nombres_unicos(pr: Proyectos) -> None:
    p = pr.crear_proyecto("Oro")
    with pytest.raises(ErrorProyectos, match="ya existe"):
        pr.crear_proyecto("Oro")
    pr.crear_estrategia(p.id, "A")
    with pytest.raises(ErrorProyectos, match="ya existe"):
        pr.crear_estrategia(p.id, "A")
    otro = pr.crear_proyecto("Índices")
    pr.crear_estrategia(otro.id, "A")  # el mismo nombre en otro proyecto, sí


def test_guardar_lo_mismo_no_crea_otra_version(pr: Proyectos) -> None:
    e = pr.crear_estrategia(pr.crear_proyecto("Oro").id, "A")
    v1 = pr.guardar(e.id, grafo(), "uno")
    assert pr.guardar(e.id, grafo(), "otra vez") == v1
    g2 = con_param(grafo(), "rapida", "periodo", 30)
    v2 = pr.guardar(e.id, g2, "dos")
    assert v2.numero == 2
    # Volver a la primera es un cambio más en el historial: versión 3, con el hash de la 1.
    v3 = pr.guardar(e.id, grafo(), "vuelta")
    assert (v3.numero, v3.hash) == (3, v1.hash)
    assert [v.numero for v in pr.versiones(e.id)] == [1, 2, 3]


def test_las_versiones_son_inmutables(pr: Proyectos, tmp_path: Path) -> None:
    e = pr.crear_estrategia(pr.crear_proyecto("Oro").id, "A")
    pr.guardar(e.id, grafo(), "uno")
    con = sqlite3.connect(tmp_path / "proyectos.sqlite")
    with pytest.raises(sqlite3.IntegrityError, match="inmutable"):
        con.execute("UPDATE version SET grafo = '{}'")
    with pytest.raises(sqlite3.IntegrityError, match="inmutable"):
        con.execute("DELETE FROM version")
    con.close()


def test_un_grafo_guardado_que_no_cuadra_con_su_hash_se_rechaza(
    pr: Proyectos, tmp_path: Path
) -> None:
    e = pr.crear_estrategia(pr.crear_proyecto("Oro").id, "A")
    pr.guardar(e.id, grafo(), "uno")
    con = sqlite3.connect(tmp_path / "proyectos.sqlite")
    con.execute("DROP TRIGGER version_inmutable_update")
    otro = json.loads(con.execute("SELECT grafo FROM version").fetchone()[0])
    otro["nombre"] = "tocado"
    con.execute("UPDATE version SET grafo = ?", (json.dumps(otro),))
    con.commit()
    con.close()
    with pytest.raises(ErrorProyectos, match="hash"):
        pr.grafo(e.id, 1)


def test_un_grafo_invalido_no_se_guarda(pr: Proyectos) -> None:
    e = pr.crear_estrategia(pr.crear_proyecto("Oro").id, "A")
    d = grafo().model_dump(mode="json")  # type: ignore[attr-defined]
    d["nodos"] = [n for n in d["nodos"] if not n["tipo"].startswith("salida.")]
    with pytest.raises(ErrorProyectos, match="G09"):
        pr.guardar(e.id, Grafo.model_validate(d), "sin stop")
    assert pr.versiones(e.id) == []


def test_diferencia_entre_versiones() -> None:
    a = grafo()
    b = con_param(a, "rapida", "periodo", 30)
    d = b.model_dump(mode="json")  # type: ignore[attr-defined]
    d["nodos"] = [n for n in d["nodos"] if n["id"] != "stop_venta"]
    d["nodos"].append(
        {"id": "nueva", "tipo": "matematica.constante", "params": {"valor": {"valor": 1}}}
    )
    for n in d["nodos"]:
        if n["id"] == "sube":
            n["entradas"]["a"] = "lenta"
    b = Grafo.model_validate(d)
    dif = diferencia(a, b)
    assert isinstance(dif, Diferencia)
    assert dif.anadidos == ["nueva"]
    assert dif.quitados == ["stop_venta"]
    campos = {(c.nodo, c.campo) for c in dif.cambiados}
    assert ("rapida", "params.periodo.valor") in campos
    assert ("sube", "entradas.a") in campos
    assert dif.iguales is False
    assert diferencia(a, a).iguales


def test_diferencia_ignora_solo_la_posicion_si_se_pide() -> None:
    a = grafo()
    d = a.model_dump(mode="json")  # type: ignore[attr-defined]
    d["nodos"][0]["posicion"] = [10.0, 20.0]
    b = cargar(d)
    assert not diferencia(a, b).iguales
    assert diferencia(a, b, con_posiciones=False).iguales


def test_copia_de_seguridad_guarda_las_ultimas(tmp_path: Path) -> None:
    base = tmp_path / "proyectos.sqlite"
    with Proyectos(base) as p:
        p.crear_proyecto("Oro")
    destino = tmp_path / "copias"
    for _ in range(12):
        copia_de_seguridad(base, destino, guardar=10)
    copias = sorted(destino.glob("proyectos-*.sqlite"))
    assert len(copias) == 10
    with Proyectos(copias[-1]) as p:
        assert [x.nombre for x in p.proyectos()] == ["Oro"]
