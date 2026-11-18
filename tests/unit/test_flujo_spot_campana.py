"""El flujo de la campaña spot de la fase 17 (`core/flujos/spot_campana.py` y `forja spot-campana`)
de punta a punta con un almacén sintético: dos activos de tres años de H1, la mitad de las entradas
del plan, parámetros pequeños. Ninguna serie real y ningún holdout. Comprueba lo que importa del
paso 8 del plan: la matriz fijada, tiempos, calibración sin mirar la confirmación, descubrimiento
reanudable, elección commiteada antes de confirmar, una sola confirmación (y el segundo uso
marcado), una prueba de cartera con sus miembros enlazados, las puertas y el informe."""

import json
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from cli.main import main
from core.banco import campana_spot as cb
from core.data.almacen import Almacen
from core.flujos import spot_campana as fs
from core.trials.registro import Registro
from core.validate.sinteticas import serie_sintetica

ACTIVOS = ["EURUSD", "GBPUSD"]
ENTRADAS = ["canal N20", "cruce_ema 10-50"]  # la segunda es «ya mirada» en EURUSD
INICIO = "2015-01-05"
CONFIRMACION = "2016-07-01"
PARAMETROS: dict[str, Any] = {
    "sorteos": 5,
    "remuestreos": 99,
    "remuestreos_cartera": 199,
    "cuenta": {"simulaciones": 200},
    "escalera": {"caminos": 20},
    "tiempos": {"n": 3},
    "calibracion": {
        "corte": "2015-10-01", "semillas": 3, "n_combos": 4, "n_plantadas": 2, "efectos": [1.0],
        "remuestreos": 99, "sorteos": 5, "remuestreos_combo": 49,
    },
}  # fmt: skip
ELEGIDAS = [
    "EURUSD|canal N20|largo|stop_objetivo",
    "EURUSD|cruce_ema 10-50|largo|tiempo",  # «ya mirada»
    "GBPUSD|canal N20|corto|stop_objetivo",
]


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _descubrir(c: dict[str, Any]) -> dict[str, Any]:
    return fs.descubrir(
        almacen=c["almacen"], matriz_ruta=c["mz_ruta"], salida=c["docs"] / "descubrimiento.json",
        salida_md=c["docs"] / "descubrimiento.md",
    )  # fmt: skip


def filas(a: Almacen, sql: str) -> list[Any]:
    with Registro(a.raiz / "forja.sqlite") as r:
        return list(r._con.execute(sql).fetchall())


@pytest.fixture(scope="module")
def campana(tmp_path_factory: pytest.TempPathFactory) -> Iterator[dict[str, Any]]:
    raiz = tmp_path_factory.mktemp("spot")
    a = Almacen(raiz / "almacen")
    for s, semilla, precio in (("EURUSD", 21, 1.1), ("GBPUSD", 22, 1.3)):
        t = serie_sintetica(dias=780, semilla=semilla, vol_diaria=0.006, precio0=precio,
                            spread=0.0001)  # fmt: skip
        a.escribir({(s, "H1"): t}, fuente="dukascopy")
    docs = raiz / "repo" / "docs" / "spot"
    docs.mkdir(parents=True)
    with Registro(a.raiz / "forja.sqlite") as reg:
        mz = fs.matriz(
            almacen=a, registro=reg, salida=docs / "matriz.json", entradas=ENTRADAS,
            activos=ACTIVOS, inicios={"EURUSD": INICIO, "GBPUSD": INICIO}, parametros=PARAMETROS,
            confirmacion_desde=CONFIRMACION,
        )  # fmt: skip
    yield {"raiz": raiz, "almacen": a, "docs": docs, "matriz": mz, "mz_ruta": docs / "matriz.json",
           "repo": raiz / "repo"}  # fmt: skip


# --- La matriz ----------------------------------------------------------------------------------


def test_la_matriz_fijada_lleva_los_tramos_y_no_se_cambia(campana: dict[str, Any]) -> None:
    mz = campana["matriz"]
    assert mz["totales"] == {
        "combinaciones": 16, "ya_miradas": 4, "por_activo": {"EURUSD": 8, "GBPUSD": 8},
    }  # fmt: skip
    t = mz["tramos"]["EURUSD"]
    assert t["descubrimiento"] == {"desde": INICIO, "hasta": CONFIRMACION}
    assert t["confirmacion"]["desde"] == CONFIRMACION
    corte = filas(campana["almacen"], "SELECT corte FROM corte_holdout WHERE simbolo='EURUSD'")[0][
        0
    ]
    assert t["confirmacion"]["hasta"] == corte  # el corte del holdout, de `asegurar_corte`
    leida = fs.leer_matriz(campana["mz_ruta"])
    assert leida["hash"] == mz["hash"]
    # otra matriz en el mismo sitio: se niega (la matriz se fija una vez)
    with Registro(campana["almacen"].raiz / "forja.sqlite") as reg:
        with pytest.raises(cb.ErrorSpot, match="ya hay otra matriz"):
            fs.matriz(
                almacen=campana["almacen"], registro=reg, salida=campana["mz_ruta"],
                entradas=ENTRADAS[:1], activos=ACTIVOS,
                inicios={"EURUSD": INICIO, "GBPUSD": INICIO},
                parametros=PARAMETROS, confirmacion_desde=CONFIRMACION,
            )  # fmt: skip
        # la misma, otra vez: no pasa nada
        again = fs.matriz(
            almacen=campana["almacen"], registro=reg, salida=campana["mz_ruta"],
            entradas=ENTRADAS, activos=ACTIVOS, inicios={"EURUSD": INICIO, "GBPUSD": INICIO},
            parametros=PARAMETROS, confirmacion_desde=CONFIRMACION,
        )  # fmt: skip
    assert again["hash"] == mz["hash"]


def test_sin_matriz_nada_se_mide(campana: dict[str, Any], tmp_path: Path) -> None:
    for paso in (
        lambda: fs.tiempos(almacen=campana["almacen"], matriz_ruta=tmp_path / "no.json",
                           salida=tmp_path / "t.json"),
        lambda: fs.descubrir(almacen=campana["almacen"], matriz_ruta=tmp_path / "no.json"),
    ):  # fmt: skip
        with pytest.raises(cb.ErrorSpot, match="no existe la matriz"):
            paso()
    malo = json.loads(campana["mz_ruta"].read_text(encoding="utf-8"))
    malo["parametros"]["vol_objetivo"] = 0.5  # a mano: el sello no cuadra
    (tmp_path / "m.json").write_text(json.dumps(malo), encoding="utf-8")
    with pytest.raises(cb.ErrorSpot, match="sello"):
        fs.descubrir(almacen=campana["almacen"], matriz_ruta=tmp_path / "m.json")


# --- Tiempos ------------------------------------------------------------------------------------


def test_tiempos_mide_la_muestra_como_no_seleccion(campana: dict[str, Any]) -> None:
    a = campana["almacen"]
    t = fs.tiempos(
        almacen=a, matriz_ruta=campana["mz_ruta"], salida=campana["docs"] / "tiempos.json"
    )
    assert t["huella_matriz"] == campana["matriz"]["hash"]
    assert t["combinaciones_medidas"] == 3 == len(t["muestra"])
    assert set(t["muestra"]) <= {c["id"] for c in campana["matriz"]["combinaciones"]}
    s = t["segundos_por_combinacion"]
    assert 0 < s["minima"] <= s["media"] <= s["maxima"]
    e = t["descubrimiento_estimado_s"]
    assert e["secuencial"] > e["8_trabajadores"] > 0
    assert t["calibracion_estimada_s"] == pytest.approx(3 * 4 * s["media"])
    # la muestra es la misma con la misma semilla
    t2 = fs.tiempos(almacen=a, matriz_ruta=campana["mz_ruta"], salida=campana["docs"] / "t2.json")
    assert t2["muestra"] == t["muestra"]
    assert filas(a, "SELECT count(*) FROM prueba WHERE cuenta_seleccion = 1")[0][0] == 0
    assert filas(a, "SELECT count(*) FROM prueba WHERE tramo = 'is'")[0][0] > 0


def test_con_trabajadores_en_paralelo_da_lo_mismo(campana: dict[str, Any]) -> None:
    """Un proceso por activo (como la fase 15): la misma muestra y las mismas medidas."""
    a, docs = campana["almacen"], campana["docs"]
    t1 = json.loads((docs / "tiempos.json").read_text(encoding="utf-8"))
    t2 = fs.tiempos(almacen=a, matriz_ruta=campana["mz_ruta"], salida=docs / "t3.json", workers=2)
    assert t2["muestra"] == t1["muestra"] and t2["combinaciones_medidas"] == 3
    assert filas(a, "SELECT count(*) FROM prueba WHERE tramo = 'is'")[0][0] > 0


# --- Calibración -------------------------------------------------------------------------------


def test_la_calibracion_solo_ve_el_descubrimiento_y_no_cuenta_como_seleccion(
    campana: dict[str, Any],
) -> None:
    a, docs = campana["almacen"], campana["docs"]
    c = fs.calibrar(almacen=a, matriz_ruta=campana["mz_ruta"], salida=docs / "calibracion.json")
    it = c["intentos"][0]
    assert (
        it["semillas"] == 3 and len(it["sin_ventaja"]["p"]) + it["sin_ventaja"]["sin_cartera"] == 3
    )
    assert 0 <= it["sin_ventaja"]["ks_p"] <= 1 and c["estado"] in (
        "pasa", "falla_se_repite_una_vez",
    )  # fmt: skip
    f = it["con_ventaja"][0]
    assert f["efecto"] == 1.0 and f["elegidas_medias"] >= 0 and 0 <= f["detecta"] <= 1
    assert len(c["muestra"]) == 4 and c["que_valida"]
    # Todo como no selección, en el tramo simulado, y nada pasa de la fecha de la confirmación real
    simuladas = filas(a, "SELECT cuenta_seleccion, desde, hasta, params_json FROM prueba "
                         "WHERE tramo = 'simulado'")  # fmt: skip
    assert len(simuladas) > 20
    assert all(r["cuenta_seleccion"] == 0 for r in simuladas)
    assert all(r["hasta"][:10] <= CONFIRMACION for r in simuladas)
    assert all("calibracion.barajada" in json.loads(r["params_json"]) for r in simuladas)
    # una vez hecha, no se rehace; la repetición solo vale tras un fallo
    with pytest.raises(cb.ErrorSpot, match="ya está hecha"):
        fs.calibrar(almacen=a, matriz_ruta=campana["mz_ruta"], salida=docs / "calibracion.json")
    if c["estado"] == "pasa":
        with pytest.raises(cb.ErrorSpot, match="solo vale una vez"):
            fs.calibrar(almacen=a, matriz_ruta=campana["mz_ruta"],
                        salida=docs / "calibracion.json", repeticion=True)  # fmt: skip
    # determinista: otra carpeta de resultados, mismo resultado
    otra = fs.calibrar(almacen=a, matriz_ruta=campana["mz_ruta"], salida=docs / "c2.json")
    assert otra["intentos"][0]["sin_ventaja"]["p"] == it["sin_ventaja"]["p"]


# --- Descubrimiento ------------------------------------------------------------------------------


def test_descubrir_mide_las_combinaciones_y_es_reanudable(
    campana: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    a, docs = campana["almacen"], campana["docs"]
    d = _descubrir(campana)
    cb.comprobar_sello(d, "d")
    assert len(d["filas"]) == 16 and d["huella_matriz"] == campana["matriz"]["hash"]
    carpeta = fs.carpeta_de(a, campana["matriz"])
    ficheros = sorted((carpeta / "descubrimiento").rglob("*.npz"))
    assert len(ficheros) == 16
    # solo el tramo de descubrimiento: ninguna serie llega a la fecha de la confirmación
    lig = cb.leer_ligera(ficheros[0])
    assert lig.tramo == "is"
    assert (
        filas(a, "SELECT count(*) FROM prueba WHERE tramo='is' AND cuenta_seleccion=1")[0][0] == 16
    )
    assert filas(a, "SELECT count(*) FROM prueba WHERE tramo = 'oos'")[0][0] == 0
    md = (docs / "descubrimiento.md").read_text(encoding="utf-8")
    assert all(c["id"] in md for c in campana["matriz"]["combinaciones"])

    # reanudable: con todo hecho no se mide nada
    def prohibido(_: Any) -> Any:
        raise AssertionError("no tiene que medir nada")

    monkeypatch.setattr(fs, "trabajar", prohibido)
    d2 = _descubrir(campana)
    assert d2["hash"] == d["hash"]
    # y si falta una, mide solo esa
    quitado = ficheros[3]
    quitado.unlink()
    medidos: list[str] = []
    monkeypatch.undo()
    real = fs.trabajar

    def espia(t: fs.Tarea) -> Any:
        medidos.extend(it["id"] for it in t.items if not Path(it["salida"]).exists())
        return real(t)

    monkeypatch.setattr(fs, "trabajar", espia)
    d3 = _descubrir(campana)
    assert len(medidos) == 1 and quitado.exists() and d3["hash"] == d["hash"]
    campana["descubrimiento"] = d


# --- Elección ------------------------------------------------------------------------------------


def test_elegir_valida_y_escribe_el_fichero_sellado(campana: dict[str, Any]) -> None:
    a = campana["almacen"]
    ruta = campana["repo"] / "docs" / "spot" / "eleccion.json"
    el = fs.elegir(
        almacen=a, matriz_ruta=campana["mz_ruta"], componentes=ELEGIDAS,
        descubrimiento_ruta=campana["docs"] / "descubrimiento.json", salida=ruta,
        confirmacion_ruta=campana["docs"] / "confirmacion.json",
    )  # fmt: skip
    cb.comprobar_sello(el, "e")
    assert [c["id"] for c in el["componentes"]] == ELEGIDAS
    assert [c["ya_mirada"] for c in el["componentes"]] == [False, True, False]
    assert any(x["codigo"] == "ya_mirada" for x in el["avisos"])
    assert el["origen"] == "manual" and all(c["factor_riesgo"] > 0 for c in el["componentes"])
    with pytest.raises(cb.ErrorSpot, match="no es una combinación"):
        fs.elegir(almacen=a, matriz_ruta=campana["mz_ruta"],
                  componentes=["XX|inventada|largo|tiempo"],
                  descubrimiento_ruta=campana["docs"] / "descubrimiento.json",
                  salida=campana["docs"] / "x.json")  # fmt: skip
    d = campana["descubrimiento"]
    if d["propuesta"]["ids"]:
        p = fs.elegir(almacen=a, matriz_ruta=campana["mz_ruta"], componentes=["propuesta"],
                      descubrimiento_ruta=campana["docs"] / "descubrimiento.json",
                      salida=campana["docs"] / "p.json")  # fmt: skip
        assert [c["id"] for c in p["componentes"]] == d["propuesta"]["ids"]
        assert p["origen"] == "propuesta"
    else:
        with pytest.raises(cb.ErrorSpot, match="vacía"):
            fs.elegir(almacen=a, matriz_ruta=campana["mz_ruta"], componentes=["propuesta"],
                      descubrimiento_ruta=campana["docs"] / "descubrimiento.json",
                      salida=campana["docs"] / "p.json")  # fmt: skip


# --- Confirmación ------------------------------------------------------------------------------


def _confirmar(c: dict[str, Any], **kw: Any) -> dict[str, Any]:
    with Registro(c["almacen"].raiz / "forja.sqlite") as reg:
        return fs.confirmar(
            almacen=c["almacen"], registro=reg, matriz_ruta=c["mz_ruta"],
            descubrimiento_ruta=c["docs"] / "descubrimiento.json",
            eleccion_ruta=c["repo"] / "docs" / "spot" / "eleccion.json",
            salida=c["docs"] / "confirmacion.json", repo=c["repo"], **kw,
        )  # fmt: skip


def test_confirmar_se_niega_si_la_eleccion_no_esta_en_un_commit(campana: dict[str, Any]) -> None:
    repo, a = campana["repo"], campana["almacen"]
    git(repo, "init", "-q")
    git(repo, "config", "user.email", "t@example.com")
    git(repo, "config", "user.name", "t")
    git(repo, "config", "commit.gpgsign", "false")
    with pytest.raises(cb.ErrorSpot, match="no está en git"):  # sin añadir
        _confirmar(campana)
    git(repo, "add", "docs/spot/eleccion.json")
    with pytest.raises(cb.ErrorSpot):  # añadida, sin commit
        _confirmar(campana)
    # nada se midió ni se anotó, y no queda ninguna marca de confirmación
    assert filas(a, "SELECT count(*) FROM prueba WHERE tramo = 'oos'")[0][0] == 0
    assert filas(a, "SELECT count(*) FROM prueba WHERE tipo = 'portafolio'")[0][0] == 0
    carpeta = fs.carpeta_de(a, campana["matriz"])
    assert not (carpeta / "confirmacion-1").exists()
    assert not (campana["docs"] / "confirmacion.json").exists()
    git(repo, "commit", "-q", "-m", "La elección de la fase 17")
    # y una elección retocada a mano después del commit tampoco vale
    ruta = repo / "docs" / "spot" / "eleccion.json"
    original = ruta.read_text(encoding="utf-8")
    ruta.write_text(original.replace('"origen": "manual"', '"origen": "otra"'), encoding="utf-8")
    with pytest.raises(cb.ErrorSpot, match="sello"):  # el contenido ya no es el sellado
        _confirmar(campana)
    ruta.write_text(original + " ", encoding="utf-8")  # el mismo contenido, sin commitear
    with pytest.raises(cb.ErrorSpot, match="sin commitear"):
        _confirmar(campana)
    ruta.write_text(original, encoding="utf-8")
    campana["commit"] = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()


def test_la_confirmacion_mide_la_cartera_como_una_prueba_con_sus_miembros(
    campana: dict[str, Any],
) -> None:
    a = campana["almacen"]
    c = _confirmar(campana)
    campana["confirmacion"] = c
    cb.comprobar_sello(c, "c")
    assert c["uso"] == 1 and not c["segundo_uso"] and c["eleccion"]["commit"] == campana["commit"]
    assert [m["id"] for m in c["miembros"]] == ELEGIDAS
    assert [m["ya_mirada"] for m in c["miembros"]] == [False, True, False]
    # el contraste por bloques contra las dos referencias de ADR-0005, con y sin las «ya mirada»
    assert set(c["contrastes"]) == {"azar", "diaria"}
    for x in c["contrastes"].values():
        assert 0 < x["p"] <= 1 and 0 < x["p_sin_ya_miradas"] <= 1
        assert x["p_p1a"] == x["p_sin_ya_miradas"]  # con «ya mirada», la puerta usa la limpia
        assert x["ya_miradas"] == [ELEGIDAS[1]]
    assert c["p_contraste_p1a"] == max(x["p_p1a"] for x in c["contrastes"].values())
    # `forja fondeo` con el perfil de P0b (FXIFY Two Phase Classic de 5.000)
    cu = c["cuenta"]
    assert (
        cu["completa"]["perfil"].startswith("FXIFY Two Phase Classic")
        and cu["completa"]["capital"] == 5000
    )
    assert cu["sin_ya_miradas"] is not None and cu["sin_ya_miradas"]["aceptadas"] > 0
    assert set(cu["completa"]["criterio"]["minimos"]) == {"p_pasar", "p_romper"}
    assert cu["completa"]["aceptadas"] >= cu["sin_ya_miradas"]["aceptadas"] > 0
    # las puertas: se juzgan con la versión sin las «ya mirada»
    pu = c["puertas"]
    assert pu["p1a"] == (pu["contraste_ok"] and pu["apta"] and not pu["auditoria_pendiente"])
    assert pu["apta"] == cu["sin_ya_miradas"]["criterio"]["apta"]
    assert c["escalera"] is not None and 0 <= c["escalera"]["mantiene"] <= 1
    assert c["escalera"]["sharpe"] == c["sharpe_confirmacion_puerta"]
    assert pu["p1b"] == (pu["p1a"] and c["escalera"]["mantiene"] >= 0.20)
    # UNA prueba de cartera con sus miembros enlazados (ADR-0063)
    carteras = filas(a, "SELECT id, tramo, cuenta_seleccion, simbolo, hasta FROM prueba "
                        "WHERE tipo = 'portafolio'")  # fmt: skip
    assert len(carteras) == 1 and carteras[0]["id"] == c["prueba_id"]
    assert (carteras[0]["tramo"], carteras[0]["cuenta_seleccion"]) == ("oos", 1)
    madres = filas(a, "SELECT madre FROM familia_madre")
    assert len(madres) == 3
    # los miembros, como no selección y solo en el tramo de confirmación
    miembros = filas(a, "SELECT cuenta_seleccion, desde, hasta, simbolo FROM prueba "
                        "WHERE tramo = 'oos' AND tipo = 'backtest'")  # fmt: skip
    assert miembros and all(r["cuenta_seleccion"] == 0 for r in miembros)
    assert all(r["desde"][:10] == CONFIRMACION for r in miembros)
    # el holdout no se abre: ninguna apertura, ninguna prueba holdout, nada pasa del corte
    assert filas(a, "SELECT count(*) FROM apertura_holdout")[0][0] == 0
    assert filas(a, "SELECT count(*) FROM prueba WHERE tramo = 'holdout'")[0][0] == 0
    cortes = {
        r["simbolo"]: r["corte"] for r in filas(a, "SELECT simbolo, corte FROM corte_holdout")
    }
    for r in filas(a, "SELECT simbolo, hasta FROM prueba WHERE simbolo != 'CARTERA'"):
        assert r["hasta"] <= cortes[r["simbolo"]], r["simbolo"]
    assert (campana["docs"] / "confirmacion.json").exists()


def test_la_confirmacion_se_abre_una_sola_vez(campana: dict[str, Any]) -> None:
    a = campana["almacen"]
    antes = (campana["docs"] / "confirmacion.json").read_text(encoding="utf-8")
    n = filas(a, "SELECT count(*) FROM prueba")[0][0]
    with pytest.raises(cb.ErrorSpot, match="una sola vez"):
        _confirmar(campana)
    assert (campana["docs"] / "confirmacion.json").read_text(encoding="utf-8") == antes
    assert filas(a, "SELECT count(*) FROM prueba")[0][0] == n
    # un `elegir` después de confirmar tampoco: la cartera nueva sería descriptiva
    with pytest.raises(cb.ErrorSpot, match="descriptiva"):
        fs.elegir(almacen=a, matriz_ruta=campana["mz_ruta"], componentes=ELEGIDAS,
                  descubrimiento_ruta=campana["docs"] / "descubrimiento.json",
                  salida=campana["repo"] / "docs" / "spot" / "eleccion.json",
                  confirmacion_ruta=campana["docs"] / "confirmacion.json")  # fmt: skip


def test_el_segundo_uso_se_marca_y_se_publican_las_dos(campana: dict[str, Any]) -> None:
    a = campana["almacen"]
    primera = campana["confirmacion"]
    c2 = _confirmar(campana, segundo_uso=True)
    assert c2["uso"] == 2 and c2["segundo_uso"] is True
    assert (campana["docs"] / "confirmacion-2.json").exists()
    leida = json.loads((campana["docs"] / "confirmacion.json").read_text(encoding="utf-8"))
    assert leida["hash"] == primera["hash"]  # la primera, intacta
    # mismos datos y misma semilla: el mismo contraste
    assert c2["p_contraste_p1a"] == primera["p_contraste_p1a"]
    assert filas(a, "SELECT count(*) FROM prueba WHERE tipo = 'portafolio'")[0][0] == 2
    with pytest.raises(
        cb.ErrorSpot, match="una sola vez"
    ):  # el tercero necesita la bandera otra vez
        _confirmar(campana)


# --- El informe y el CLI -----------------------------------------------------------------------


def test_el_informe_junta_todo_con_una_sola_nota(campana: dict[str, Any]) -> None:
    docs = campana["docs"]
    ruta = fs.escribir_informe(
        matriz_ruta=campana["mz_ruta"], salida=docs / "campana-spot.md",
        tiempos_ruta=docs / "tiempos.json", calibracion_ruta=docs / "calibracion.json",
        descubrimiento_ruta=docs / "descubrimiento.json",
        eleccion_ruta=campana["repo"] / "docs" / "spot" / "eleccion.json",
        confirmacion_ruta=docs / "confirmacion.json",
    )  # fmt: skip
    md = ruta.read_text(encoding="utf-8")
    assert md.count("Resultados sobre datos pasados.") == 1
    titulos = ["Parámetros del registro previo", "Tiempos", "Calibración", "Descubrimiento"]
    titulos += ["Elección de Adrián", "Confirmación", "Uso 1", "Uso 2", "segundo uso", "P1-a"]
    for titulo in titulos:
        assert titulo in md, titulo
    # sin nada más que la matriz, todo lo demás queda pendiente
    vacio = fs.escribir_informe(
        matriz_ruta=campana["mz_ruta"], salida=docs / "vacio.md", tiempos_ruta=docs / "no1",
        calibracion_ruta=docs / "no2", descubrimiento_ruta=docs / "no3", eleccion_ruta=docs / "no4",
        confirmacion_ruta=docs / "no5",
    )  # fmt: skip
    t = vacio.read_text(encoding="utf-8")
    assert t.count("Pendiente") >= 5 and t.count("Resultados sobre datos pasados.") == 1


def test_el_comando_informe_y_los_errores_del_cli(
    campana: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    monkeypatch.setenv("FORJA_DATA_STORE", str(campana["almacen"].raiz))
    salida = tmp_path / "i.md"
    assert main(["spot-campana", "informe", "--matriz", str(campana["mz_ruta"]),
                 "--salida", str(salida)]) == 0  # fmt: skip
    assert salida.exists()
    # sin matriz: error con código 1
    assert main(["spot-campana", "tiempos", "--matriz", str(tmp_path / "no.json")]) == 1
    assert "no existe la matriz" in capsys.readouterr().err
    # confirmar con una elección que no vale: error con código 1 y nada de resultados
    nueva = tmp_path / "otra" / "eleccion.json"
    nueva.parent.mkdir()
    nueva.write_text("{}", encoding="utf-8")
    assert main(["spot-campana", "confirmar", "--matriz", str(campana["mz_ruta"]),
                 "--descubrimiento", str(campana["docs"] / "descubrimiento.json"),
                 "--eleccion", str(nueva), "--repo", str(tmp_path / "otra"),
                 "--salida", str(tmp_path / "c.json")]) == 1  # fmt: skip
    assert not (tmp_path / "c.json").exists()
