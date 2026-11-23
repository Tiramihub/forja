"""La versión del método de medida en la matriz de la campaña spot (fase 17, cambio del 2026-11-23):
la referencia que paga los costes de su regla cambia la huella de la matriz, `matriz --rehacer` la
rehace guardando la anterior (y solo por eso), y la calibración que había fallado con el método
anterior cuenta como la primera vuelta: lo que sigue es la repetición con las semillas nuevas.
Almacén sintético, nada de datos reales."""

import json
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from cli.main import main
from core.banco import campana_spot as cb
from core.banco.medida_spot import VERSION_MEDIDA
from core.data.almacen import Almacen
from core.flujos import spot_campana as fs
from core.trials.registro import Registro
from core.validate.sinteticas import serie_sintetica

ACTIVOS = ["EURUSD"]
ENTRADAS = ["canal N20"]
INICIO = "2015-01-05"
CONFIRMACION = "2016-07-01"
PARAMETROS: dict[str, Any] = {
    "sorteos": 5,
    "remuestreos": 99,
    "remuestreos_cartera": 199,
    "cuenta": {"simulaciones": 200},
    "escalera": {"caminos": 20},
    "tiempos": {"n": 2},
    "calibracion": {
        "corte": "2015-10-01", "semillas": 3, "n_combos": 3, "n_plantadas": 2, "efectos": [1.0],
        "remuestreos": 99, "sorteos": 5, "remuestreos_combo": 49,
    },
}  # fmt: skip
VIEJA = PARAMETROS | {"medida": {"version": 1, "referencia_con_costes": False}}


@pytest.fixture(scope="module")
def almacen(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Almacen]:
    a = Almacen(tmp_path_factory.mktemp("spot_v") / "almacen")
    t = serie_sintetica(dias=780, semilla=21, vol_diaria=0.006, precio0=1.1, spread=0.0001)
    a.escribir({("EURUSD", "H1"): t}, fuente="dukascopy")
    yield a


def fijar(
    a: Almacen, docs: Path, parametros: dict[str, Any], *, rehacer: bool = False,
    avisos: list[str] | None = None, entradas: list[str] | None = None,
) -> dict[str, Any]:  # fmt: skip
    with Registro(a.raiz / "forja.sqlite") as reg:
        return fs.matriz(
            almacen=a, registro=reg, salida=docs / "matriz.json", entradas=entradas or ENTRADAS,
            activos=ACTIVOS, inicios={"EURUSD": INICIO}, parametros=parametros,
            confirmacion_desde=CONFIRMACION, rehacer=rehacer, avisos=avisos,
        )  # fmt: skip


@pytest.fixture
def docs(tmp_path: Path) -> Path:
    d = tmp_path / "docs" / "spot"
    d.mkdir(parents=True)
    return d


def falsa_calibracion(
    huella: str, *, pasa: bool = False, repeticion: bool = False
) -> dict[str, Any]:
    return {
        "huella_matriz": huella,
        "intentos": [
            {"repeticion": repeticion, "semilla_base": 1000, "semillas": 3,
             "sin_ventaja": {"pasa": pasa, "ks_p": 5e-21, "sin_cartera": 0, "p": [0.9, 0.95]},
             "con_ventaja": []}
        ],
        "estado": "falla_se_repite_una_vez",
    }  # fmt: skip


# --- La huella cambia con la versión ------------------------------------------------------------


def test_la_matriz_de_hoy_es_de_la_version_2_y_su_huella_difiere_de_la_de_antes(
    almacen: Almacen, docs: Path, tmp_path: Path
) -> None:
    nueva = fijar(almacen, docs, PARAMETROS)
    assert nueva["parametros"]["medida"] == {
        "version": VERSION_MEDIDA,
        "referencia_con_costes": True,
    }
    assert VERSION_MEDIDA == 2 and fs.version_medida(nueva) == 2 and fs.referencia_con_costes(nueva)
    otra = tmp_path / "otra" / "spot"
    otra.mkdir(parents=True)
    vieja = fijar(almacen, otra, VIEJA)
    assert fs.version_medida(vieja) == 1 and not fs.referencia_con_costes(vieja)
    assert vieja["hash"] != nueva["hash"]
    # una matriz sin la clave (la de antes del cambio) es de la versión 1
    sin = {k: v for k, v in vieja["parametros"].items() if k != "medida"}
    assert fs.version_medida({"parametros": sin}) == 1
    assert not fs.referencia_con_costes({"parametros": sin})


# --- Rehacer: solo por la versión, guardando la anterior ------------------------------------------


def test_otra_matriz_se_niega_salvo_que_solo_cambie_la_version_y_se_pida(
    almacen: Almacen, docs: Path
) -> None:
    vieja = fijar(almacen, docs, VIEJA)
    # sin pedirlo: se niega, y el aviso dice cómo
    with pytest.raises(cb.ErrorSpot, match="--rehacer"):
        fijar(almacen, docs, PARAMETROS)
    assert json.loads((docs / "matriz.json").read_text("utf-8"))["hash"] == vieja["hash"]
    # pidiéndolo pero cambiando también otra cosa: se niega igual
    with pytest.raises(cb.ErrorSpot, match="ya hay otra matriz"):
        fijar(almacen, docs, PARAMETROS | {"sorteos": 7}, rehacer=True)
    with pytest.raises(cb.ErrorSpot, match="ya hay otra matriz"):
        fijar(almacen, docs, PARAMETROS, rehacer=True, entradas=["canal N20", "cruce_ema 10-50"])
    assert json.loads((docs / "matriz.json").read_text("utf-8"))["hash"] == vieja["hash"]
    # rehacerla con la misma versión (o con una menor) tampoco vale: no hay nada que rehacer
    nueva = fijar(almacen, docs, PARAMETROS, rehacer=True)
    with pytest.raises(cb.ErrorSpot, match="ya hay otra matriz"):
        fijar(almacen, docs, VIEJA, rehacer=True)
    assert json.loads((docs / "matriz.json").read_text("utf-8"))["hash"] == nueva["hash"]


def test_rehacer_guarda_la_anterior_y_lo_que_dejo_y_avisa(almacen: Almacen, docs: Path) -> None:
    vieja = fijar(almacen, docs, VIEJA)
    h = vieja["hash"][:16]
    (docs / "calibracion.json").write_text(json.dumps(falsa_calibracion(vieja["hash"])), "utf-8")
    (docs / "tiempos.json").write_text(json.dumps({"huella_matriz": vieja["hash"]}), "utf-8")
    (docs / "otro.json").write_text("{}", "utf-8")  # lo que no es de esa matriz, no se toca
    avisos: list[str] = []
    nueva = fijar(almacen, docs, PARAMETROS, rehacer=True, avisos=avisos)
    assert (
        nueva["hash"] != vieja["hash"]
        and nueva["hash"] == fs.leer_matriz(docs / "matriz.json")["hash"]
    )
    ant = docs / "anteriores"
    assert json.loads((ant / f"matriz-v1-{h}.json").read_text("utf-8"))["hash"] == vieja["hash"]
    assert (ant / f"calibracion-v1-{h}.json").exists() and (ant / f"tiempos-v1-{h}.json").exists()
    assert not (docs / "calibracion.json").exists() and not (docs / "tiempos.json").exists()
    assert (docs / "otro.json").exists()
    assert len(avisos) == 1 and "versión 1 -> 2" in avisos[0] and h in avisos[0]
    assert "--repeticion" in avisos[0]
    # y otra vez la misma, ya rehecha: nada que avisar ni guardar
    otra: list[str] = []
    assert fijar(almacen, docs, PARAMETROS, rehacer=True, avisos=otra)["hash"] == nueva["hash"]
    assert otra == []


@pytest.mark.parametrize("nombre", ["descubrimiento", "eleccion", "confirmacion"])
def test_no_se_rehace_si_ya_se_midio_con_el_metodo_anterior(
    almacen: Almacen, docs: Path, nombre: str
) -> None:
    vieja = fijar(almacen, docs, VIEJA)
    (docs / f"{nombre}.json").write_text(json.dumps({"huella_matriz": vieja["hash"]}), "utf-8")
    with pytest.raises(cb.ErrorSpot, match=nombre):
        fijar(almacen, docs, PARAMETROS, rehacer=True)
    assert fs.leer_matriz(docs / "matriz.json")["hash"] == vieja["hash"]


def test_el_cli_rehace_con_el_flag_y_avisa(
    almacen: Almacen,
    docs: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    vieja = fijar(almacen, docs, VIEJA)
    monkeypatch.setenv("FORJA_DATA_STORE", str(almacen.raiz))
    params = docs / "params.json"
    params.write_text(json.dumps(PARAMETROS), "utf-8")
    base = ["spot-campana", "matriz", "--salida", str(docs / "matriz.json"), "--activos", "EURUSD",
            "--inicio", f"EURUSD={INICIO}", "--confirmacion-desde", CONFIRMACION,
            "--parametros", str(params), "--entradas", "canal N20"]  # fmt: skip
    assert main(base) == 1
    assert "--rehacer" in capsys.readouterr().err
    assert main([*base, "--rehacer"]) == 0
    assert "AVISO" in capsys.readouterr().out
    assert fs.leer_matriz(docs / "matriz.json")["hash"] != vieja["hash"]


# --- La calibración heredada ----------------------------------------------------------------------


def test_la_calibracion_fallida_del_metodo_anterior_es_la_primera_vuelta(
    almacen: Almacen, docs: Path
) -> None:
    vieja = fijar(almacen, docs, VIEJA)
    (docs / "calibracion.json").write_text(json.dumps(falsa_calibracion(vieja["hash"])), "utf-8")
    nueva = fijar(almacen, docs, PARAMETROS, rehacer=True)
    mz = docs / "matriz.json"
    sal = docs / "calibracion.json"
    # la primera vuelta ya se hizo (y falló, con el método de antes): no se repite sin más
    with pytest.raises(cb.ErrorSpot, match="método anterior"):
        fs.calibrar(almacen=almacen, matriz_ruta=mz, salida=sal)
    assert not sal.exists()
    r = fs.calibrar(almacen=almacen, matriz_ruta=mz, salida=sal, repeticion=True)
    assert r["huella_matriz"] == nueva["hash"] and len(r["intentos"]) == 2
    primero, segundo = r["intentos"]
    assert primero["heredado"]["huella_matriz"] == vieja["hash"]
    assert primero["heredado"]["version_medida"] == 1 and primero["sin_ventaja"]["pasa"] is False
    assert (
        segundo["repeticion"]
        and segundo["semilla_base"] == nueva["parametros"]["calibracion"]["semilla_base_repeticion"]
    )
    assert segundo["metodo"] == {"version": 2, "referencia_con_costes": True}
    assert r["estado"] in ("pasa", "falla_dos_veces_se_para")
    # y la repetición vale una sola vez
    with pytest.raises(cb.ErrorSpot, match="repetición"):
        fs.calibrar(almacen=almacen, matriz_ruta=mz, salida=sal, repeticion=True)
    # las pruebas de las referencias llevan la versión de la medida
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        refs = [f[0] for f in reg._con.execute("SELECT params_json FROM prueba WHERE tipo='azar'")]
    assert refs and any("referencia.con_costes" in p for p in refs)


def test_una_calibracion_anterior_que_paso_o_ya_era_repeticion_no_se_hereda(
    almacen: Almacen, docs: Path
) -> None:
    for i, (pasa, repeticion) in enumerate([(True, False), (False, True)]):
        d = docs.parent / f"caso{i}"
        d.mkdir()
        vieja = fijar(almacen, d, VIEJA)
        (d / "calibracion.json").write_text(
            json.dumps(falsa_calibracion(vieja["hash"], pasa=pasa, repeticion=repeticion)), "utf-8"
        )
        fijar(almacen, d, PARAMETROS, rehacer=True)
        # sin primera vuelta heredada, la repetición no vale y la primera es la de siempre
        with pytest.raises(cb.ErrorSpot, match="repetición solo vale una vez"):
            fs.calibrar(
                almacen=almacen,
                matriz_ruta=d / "matriz.json",
                salida=d / "calibracion.json",
                repeticion=True,
            )
        shutil.rmtree(d)
