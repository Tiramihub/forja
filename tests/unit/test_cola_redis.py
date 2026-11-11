"""La cola con Redis (plan de la fase 7, §6): la misma interfaz que la local, con un Redis falso
en memoria. Los remotos van a Redis y los toma un worker; los de MT5 se quedan en el PC."""

import time
from pathlib import Path
from typing import Any

import fakeredis
import pytest

from core.progreso import Avance
from workers.cola import Cola, ErrorPeticion, Tarea
from workers.cola_redis import ColaRedis, desde_entorno, ejecutar_uno, trabajar

TAREAS = {
    "optimizar": Tarea("tests.unit.test_cola_redis:_suma", pesada=True),
    "validar": Tarea("tests.unit.test_cola_redis:_falla", pesada=True),
    "estres": Tarea("tests.unit.test_cola_redis:_larga", pesada=True),
    "backtest": Tarea("tests.unit.test_cola_redis:_suma", pesada=False),
}


def _suma(opciones: dict[str, Any], progreso: Any) -> dict[str, Any]:
    progreso(Avance("sumando", 1, 2))
    return {"suma": opciones["a"] + opciones["b"]}


def _falla(opciones: dict[str, Any], progreso: Any) -> dict[str, Any]:
    raise ValueError("mal")


def _larga(opciones: dict[str, Any], progreso: Any) -> dict[str, Any]:
    for k in range(100):
        progreso(Avance("paso", k + 1, 100))
    return {}


@pytest.fixture
def cola() -> ColaRedis:
    return ColaRedis(fakeredis.FakeRedis(), TAREAS, remotas={"optimizar", "validar", "estres"})


def test_el_worker_corre_lo_remoto(cola: ColaRedis) -> None:
    a = cola.enviar("optimizar", {"a": 2, "b": 3})
    b = cola.enviar("validar", {})
    t = cola.trabajo(a)
    assert t is not None and t["estado"] == "en_cola" and t["opciones"] == {"a": 2, "b": 3}
    tomados: list[str] = []
    assert trabajar(cola, ["optimizar", "validar"], espera_s=1, vueltas=3,
                    al_tomar=lambda i, tipo: tomados.append(tipo)) == 2  # fmt: skip
    assert tomados == ["optimizar", "validar"]
    hecho = cola.trabajo(a)
    assert hecho is not None and hecho["estado"] == "hecho" and hecho["resultado"] == {"suma": 5}
    assert hecho["avance"]["etapa"] == "sumando" and hecho["empezado"] and hecho["terminado"]
    fallido = cola.trabajo(b)
    assert fallido is not None and fallido["estado"] == "fallido" and "mal" in fallido["error"]
    assert [x["id"] for x in cola.trabajos()] == [b, a]


def test_cancelar_en_cola_y_corriendo(cola: ColaRedis) -> None:
    a = cola.enviar("optimizar", {"a": 1, "b": 1})
    assert cola.cancelar(a)
    assert cola.trabajo(a)["estado"] == "cancelado"  # type: ignore[index]
    assert trabajar(cola, ["optimizar"], espera_s=1, vueltas=1) == 0  # ya no está en la lista
    assert not cola.cancelar(a)
    # Corriendo: se para en su siguiente aviso de avance.
    b = cola.enviar("estres", {})
    cola.r.hset(cola._clave(b), "estado", "en_cola")
    cola.r.lpop(cola._lista("estres"))
    original = cola.r.hget

    def hget(clave: str, campo: str) -> Any:  # al primer aviso, alguien lo cancela
        if campo == "estado":
            cola.r.hset(clave, "estado", "cancelando")
        return original(clave, campo)

    cola.r.hget = hget  # type: ignore[method-assign]
    assert ejecutar_uno(cola, b) == "cancelado"


def test_lo_de_mt5_se_queda_en_la_cola_local(cola: ColaRedis, tmp_path: Path) -> None:
    local = Cola(tmp_path / "trabajos.sqlite", TAREAS, ligeros=1)
    c = ColaRedis(cola.r, TAREAS, local=local, remotas={"optimizar"})
    try:
        r = c.enviar("optimizar", {"a": 1, "b": 2})
        loc = c.enviar("backtest", {"a": 3, "b": 4})
        assert c.r.llen(c._lista("optimizar")) == 1 and c.r.llen(c._lista("backtest")) == 0
        for _ in range(100):
            t = c.trabajo(loc)
            if t is not None and t["estado"] == "hecho":
                break
            time.sleep(0.1)
        assert c.trabajo(loc)["resultado"] == {"suma": 7}  # type: ignore[index]
        assert {x["id"] for x in c.trabajos()} == {r, loc}
        c.entorno = {"FORJA_DATA_STORE": "x"}
        assert local.entorno == {"FORJA_DATA_STORE": "x"}
    finally:
        c.parar()


def test_tipos_y_configuracion(cola: ColaRedis, monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ErrorPeticion):
        cola.enviar("nada", {})
    assert cola.trabajo("no-existe") is None and not cola.cancelar("no-existe")
    monkeypatch.delenv("FORJA_REDIS_URL", raising=False)
    assert desde_entorno(TAREAS, Path(".")) is None
    monkeypatch.setenv("FORJA_REDIS_URL", "redis://localhost:6399/0")
    assert isinstance(desde_entorno(TAREAS, Path(".")), ColaRedis)  # no conecta hasta usarse


def test_sin_latido_el_trabajo_se_cierra(cola: ColaRedis) -> None:
    """Revisión del cierre de la 7b: si el worker muere, su trabajo no queda corriendo."""
    a = cola.enviar("optimizar", {"a": 1, "b": 1})
    cola.r.hset(cola._clave(a), mapping={"estado": "corriendo", "empezado": "x"})
    cola.r.set(cola._latido(a), "1", ex=90)
    assert cola.trabajo(a)["estado"] == "corriendo"  # type: ignore[index]
    cola.r.delete(cola._latido(a))  # caducó: el worker dejó de latir
    t = cola.trabajo(a)
    assert t is not None and t["estado"] == "fallido" and "latido" in t["error"]
    assert cola.trabajo(a)["estado"] == "fallido"  # type: ignore[index]


def test_las_rutas_del_almacen_viajan_relativas(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = tmp_path / "pc" / "data_store"
    worker = tmp_path / "servidor" / "datos"
    eco = Tarea("tests.unit.test_cola_redis:_eco", pesada=True)
    c = ColaRedis(fakeredis.FakeRedis(), TAREAS | {"optimizar": eco}, remotas={"optimizar"},
                  raiz=api)  # fmt: skip
    fuera = str(tmp_path / "otra" / "x.json")
    a = c.enviar("optimizar", {"estrategia": str(api / "estrategias" / "e1" / "v2.json"),
                               "otra": fuera, "n": 3})  # fmt: skip
    assert c.trabajo(a)["opciones"]["estrategia"] == "@almacen/estrategias/e1/v2.json"  # type: ignore[index]
    monkeypatch.setenv("FORJA_DATA_STORE", str(worker))
    assert ejecutar_uno(c, a) == "hecho"
    r = c.trabajo(a)["resultado"]  # type: ignore[index]
    assert Path(r["estrategia"]) == worker / "estrategias" / "e1" / "v2.json"
    assert r["otra"] == fuera and r["n"] == 3
    assert not c.r.exists(c._latido(a))


def _eco(opciones: dict[str, Any], progreso: Any) -> dict[str, Any]:
    return opciones
