"""El flujo de la segunda campaña spot en D1 (`core/flujos/spot_d1.py`, `forja spot-campana --fase
18`) de punta a punta con un almacén sintético: dos pares de divisas de tres años de H1 y un índice
con pocos datos (sin descubrimiento), H3 y H6, parámetros pequeños y un `numeros.json` de pruebas.
Ninguna serie real y ningún holdout. Comprueba lo que importa del paso 3: la matriz sale de lo que
lee (D1, bloque, umbral de coste, tramos de los índices, «ya mirada»), el descubrimiento por cartera
es reanudable, se elige una sola hipótesis o ninguna, la confirmación mide la cartera con y sin swap
(una prueba que cuenta y una variante), P1-a pide pasar con las dos, y la fase 17 sigue igual."""

import json
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from cli.main import main
from core.banco import campana_d1 as cd
from core.banco import campana_spot as cb
from core.data.almacen import Almacen
from core.flujos import spot_campana as fs
from core.flujos import spot_d1
from core.trials.registro import Registro
from core.validate.sinteticas import serie_sintetica

CONFIRMACION = "2016-07-01"
PARAMETROS: dict[str, Any] = {
    "sorteos": 5,
    "remuestreos": 99,
    "remuestreos_cartera": 199,
    "cuenta": {"simulaciones": 200},
    "escalera": {"caminos": 20},
    "tiempos": {"n": 3},
    "calibracion": {
        "corte": "2016-01-01", "semillas": 3, "efectos": [0.5, 1.2], "remuestreos": 49,
        "sorteos": 5, "remuestreos_combo": 49,
    },
}  # fmt: skip


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def filas(a: Almacen, sql: str) -> list[Any]:
    with Registro(a.raiz / "forja.sqlite") as r:
        return list(r._con.execute(sql).fetchall())


def numeros_de_prueba(ruta: Path, primeros: dict[str, str]) -> None:
    ruta.write_text(
        json.dumps(
            {
                "coste_inicio": {
                    a: {
                        "datos": {"primera_fecha_completa": f},
                        "dataset": {"desde": f"{f}T00:00:00Z"},
                    }
                    for a, f in primeros.items()
                },
                "parejas": [
                    {
                        "activo": "EURUSD",
                        "familia": "cruce_ema",
                        "ya_mirada": True,
                        "hipotesis_en_universo": ["H3"],
                    },
                    {
                        "activo": "GBPUSD",
                        "familia": "cruce_ema",
                        "ya_mirada": False,
                        "hipotesis_en_universo": ["H3"],
                    },
                ],
            }
        ),
        encoding="utf-8",
    )


@pytest.fixture(scope="module")
def campana(tmp_path_factory: pytest.TempPathFactory) -> Iterator[dict[str, Any]]:
    raiz = tmp_path_factory.mktemp("spot18")
    a = Almacen(raiz / "almacen")
    for s, semilla, precio, spread in (
        ("EURUSD", 21, 1.1, 0.0001), ("GBPUSD", 22, 1.3, 0.0001), ("ES", 23, 4000.0, 0.5)
    ):  # fmt: skip
        t = serie_sintetica(dias=780, semilla=semilla, vol_diaria=0.006, precio0=precio,
                            spread=spread)  # fmt: skip
        if s == "ES":  # el índice solo tiene los últimos 15 meses: no hay descubrimiento
            t = t.slice(t.num_rows - 15 * 21 * 24, 15 * 21 * 24)
        a.escribir({(s, "H1"): t}, fuente="dukascopy")
    docs = raiz / "repo" / "docs" / "spot18"
    docs.mkdir(parents=True)
    numeros_de_prueba(docs / "numeros.json", {"EURUSD": "2015-01-05", "GBPUSD": "2015-01-05",
                                              "ES": "2016-09-01"})  # fmt: skip
    avisos: list[str] = []
    with Registro(a.raiz / "forja.sqlite") as reg:
        mz = spot_d1.matriz_d1(
            almacen=a, registro=reg, salida=docs / "matriz.json",
            activos=["EURUSD", "GBPUSD", "ES"],
            parametros=PARAMETROS, hipotesis=["H3", "H6"], confirmacion_desde=CONFIRMACION,
            numeros_ruta=docs / "numeros.json", avisos=avisos,
        )  # fmt: skip
    yield {"raiz": raiz, "almacen": a, "docs": docs, "matriz": mz, "mz_ruta": docs / "matriz.json",
           "repo": raiz / "repo", "avisos": avisos}  # fmt: skip


# --- La matriz ----------------------------------------------------------------------------------


def test_la_matriz_sale_de_lo_que_lee_y_lleva_la_fase_la_temporalidad_y_los_tramos(
    campana: dict[str, Any],
) -> None:
    mz = campana["matriz"]
    assert mz["fase"] == 18 and cd.temporalidad(mz) == "D1"
    assert mz["parametros"]["bloque"] == 20 and mz["parametros"]["coste_max"] == 0.15
    assert mz["totales"]["pruebas"] == 2 and mz["totales"]["combinaciones"] == 3
    assert mz["totales"]["ya_miradas"] == 1 and mz["totales"]["sin_descubrimiento"] == 1
    assert mz["tramos"]["EURUSD"]["descubrimiento"] == {
        "desde": "2015-01-05",
        "hasta": CONFIRMACION,
    }
    es = mz["tramos"]["ES"]
    assert es["sin_descubrimiento"] and es["descubrimiento"] is None
    # su confirmación empieza en su inicio fiable (2016-09-01), más tarde que la de la matriz
    assert es["confirmacion"]["desde"] == "2016-09-01"
    assert any("ES: sin descubrimiento" in x for x in campana["avisos"])
    corte = filas(campana["almacen"], "SELECT corte FROM corte_holdout WHERE simbolo='ES'")[0][0]
    assert es["confirmacion"]["hasta"] == corte  # el corte del holdout, de `asegurar_corte`
    assert fs.leer_matriz(campana["mz_ruta"])["hash"] == mz["hash"]
    # otra matriz en el mismo sitio: se niega
    registro = Registro(campana["almacen"].raiz / "forja.sqlite")
    with registro as reg, pytest.raises(cb.ErrorSpot, match="ya hay otra matriz"):
        spot_d1.matriz_d1(
            almacen=campana["almacen"], registro=reg, salida=campana["mz_ruta"],
            activos=["EURUSD", "GBPUSD", "ES"], parametros=PARAMETROS, hipotesis=["H3"],
            confirmacion_desde=CONFIRMACION, numeros_ruta=campana["docs"] / "numeros.json",
        )  # fmt: skip


def test_sin_numeros_la_matriz_lo_dice_y_no_marca_nada(
    campana: dict[str, Any], tmp_path: Path
) -> None:
    avisos: list[str] = []
    with Registro(campana["almacen"].raiz / "forja.sqlite") as reg:
        mz = spot_d1.matriz_d1(
            almacen=campana["almacen"], registro=reg, salida=tmp_path / "m.json",
            activos=["EURUSD"], parametros=PARAMETROS, hipotesis=["H3"],
            confirmacion_desde=CONFIRMACION, numeros_ruta=tmp_path / "no.json", avisos=avisos,
        )  # fmt: skip
        assert mz["numeros"]["estado"] == "pendiente" and mz["totales"]["ya_miradas"] == 0
        assert any("no está" in x for x in avisos)
        with pytest.raises(cb.ErrorSpot, match="no está"):
            spot_d1.matriz_d1(
                almacen=campana["almacen"], registro=reg, salida=tmp_path / "m2.json",
                activos=["EURUSD"], parametros=PARAMETROS, hipotesis=["H3"],
                confirmacion_desde=CONFIRMACION, numeros_ruta=tmp_path / "no.json",
                exigir_numeros=True,
            )  # fmt: skip


# --- Tiempos y calibración (genéricos: salen de la matriz) ------------------------------------


def test_tiempos_y_calibracion_miden_solo_lo_que_tiene_descubrimiento(
    campana: dict[str, Any],
) -> None:
    a = campana["almacen"]
    t = fs.tiempos(almacen=a, matriz_ruta=campana["mz_ruta"], salida=campana["docs"] / "t.json")
    assert t["combinaciones_medidas"] == 2  # EURUSD y GBPUSD de H3; ES no tiene descubrimiento
    assert all("ES|" not in m for m in t["muestra"])
    r = spot_d1.calibrar_d1(
        almacen=a, mz=campana["matriz"], salida=campana["docs"] / "calibracion.json"
    )
    assert r["fase"] == 18 and r["estado"] in ("pasa", "falla_se_repite_una_vez")
    it = r["intentos"][0]
    assert list(it["hipotesis"]) == ["H3"]  # H6 solo tiene el índice sin descubrimiento
    h3 = it["hipotesis"]["H3"]
    assert h3["referencias"] == ["signo"] and h3["semillas_con_cartera"] == 3
    assert [f["efecto"] for f in h3["con_ventaja"]] == [0.5, 1.2]
    # nada de la calibración cuenta como selección
    assert (
        filas(a, "SELECT count(*) FROM prueba WHERE tramo = 'simulado' AND cuenta_seleccion=1")[0][
            0
        ]
        == 0
    )
    with pytest.raises(cb.ErrorSpot, match="ya está hecha"):
        spot_d1.calibrar_d1(
            almacen=a, mz=campana["matriz"], salida=campana["docs"] / "calibracion.json"
        )


# --- Descubrimiento y elección --------------------------------------------------------------------


def _descubrir(c: dict[str, Any]) -> dict[str, Any]:
    return fs.descubrir(
        almacen=c["almacen"], matriz_ruta=c["mz_ruta"], salida=c["docs"] / "descubrimiento.json",
        salida_md=c["docs"] / "descubrimiento.md",
    )  # fmt: skip


def test_descubrir_contrasta_cada_cartera_y_es_reanudable(campana: dict[str, Any]) -> None:
    a = campana["almacen"]
    d = _descubrir(campana)
    campana["descubrimiento"] = d
    assert [f["hipotesis"] for f in d["filas"]] == ["H3", "H6"] and d["embudo"]["carteras"] == 2
    h3, h6 = d["filas"]
    assert len(h3["miembros"]) == 2 and h3["ya_miradas"] == [
        "EURUSD|cruce_ema H3 50-200|ambos|regla"
    ]
    assert h6["motivos"] == ["sin_descubrimiento"] and h6["miembros"] == []
    assert set(h3["p_por_referencia"]) == {"signo"} and 0 < h3["q_bh"] <= 1
    assert h3["comprar_y_mantener"] is not None
    ligeras = list((fs.carpeta_de(a, campana["matriz"]) / "descubrimiento").rglob("*.npz"))
    assert len(ligeras) == 2  # ES no se midió
    # las medidas del descubrimiento cuentan como selección y no pasan del corte de confirmación
    assert (
        filas(a, "SELECT count(*) FROM prueba WHERE tramo='is' AND cuenta_seleccion=1")[0][0] == 2
    )
    assert filas(a, "SELECT count(*) FROM prueba WHERE tramo = 'oos'")[0][0] == 0
    texto = (campana["docs"] / "descubrimiento.md").read_text(encoding="utf-8")
    assert "Resultados sobre datos pasados" in texto and "H3" in texto
    mtime = ligeras[0].stat().st_mtime_ns
    assert _descubrir(campana)["hash"] == d["hash"] and ligeras[0].stat().st_mtime_ns == mtime


def test_elegir_admite_una_hipotesis_o_ninguna_y_no_mas(campana: dict[str, Any]) -> None:
    a = campana["almacen"]
    kw = {"almacen": a, "matriz_ruta": campana["mz_ruta"],
          "descubrimiento_ruta": campana["docs"] / "descubrimiento.json",
          "confirmacion_ruta": campana["docs"] / "confirmacion.json"}  # fmt: skip
    with pytest.raises(cb.ErrorSpot, match="una sola hipótesis"):
        fs.elegir(componentes=["H3", "H6"], salida=campana["docs"] / "x.json", **kw)
    with pytest.raises(cb.ErrorSpot, match="no es una cartera"):
        fs.elegir(componentes=["H1"], salida=campana["docs"] / "x.json", **kw)
    with pytest.raises(cb.ErrorSpot, match="ningún miembro tiene descubrimiento"):
        fs.elegir(componentes=["H6"], salida=campana["docs"] / "x.json", **kw)
    nada = fs.elegir(componentes=["ninguna"], salida=campana["docs"] / "ninguna.json", **kw)
    assert nada["hipotesis"] is None and nada["componentes"] == []
    el = fs.elegir(componentes=["h3"], salida=campana["docs"] / "eleccion.json", **kw)
    assert el["hipotesis"] == "H3" and len(el["componentes"]) == 2
    assert {c["ya_mirada"] for c in el["componentes"]} == {True, False}
    assert {x["codigo"] for x in el["avisos"]} >= {"ya_mirada"}
    # y «ninguna» no abre la confirmación
    git(campana["repo"], "init", "-q")
    git(campana["repo"], "config", "user.email", "t@example.com")
    git(campana["repo"], "config", "user.name", "t")
    git(campana["repo"], "config", "commit.gpgsign", "false")
    git(campana["repo"], "add", "docs/spot18/ninguna.json")
    git(campana["repo"], "commit", "-q", "-m", "ninguna")
    registro = Registro(a.raiz / "forja.sqlite")
    with registro as reg, pytest.raises(cb.ErrorSpot, match="ninguna hipótesis"):
        fs.confirmar(
            almacen=a, registro=reg, matriz_ruta=campana["mz_ruta"],
            descubrimiento_ruta=campana["docs"] / "descubrimiento.json",
            eleccion_ruta=campana["docs"] / "ninguna.json",
            salida=campana["docs"] / "confirmacion.json", repo=campana["repo"],
        )  # fmt: skip
    assert filas(a, "SELECT count(*) FROM prueba WHERE tramo = 'oos'")[0][0] == 0


# --- Confirmación ---------------------------------------------------------------------------------


def _confirmar(c: dict[str, Any], **kw: Any) -> dict[str, Any]:
    with Registro(c["almacen"].raiz / "forja.sqlite") as reg:
        return fs.confirmar(
            almacen=c["almacen"], registro=reg, matriz_ruta=c["mz_ruta"],
            descubrimiento_ruta=c["docs"] / "descubrimiento.json",
            eleccion_ruta=c["docs"] / "eleccion.json", salida=c["docs"] / "confirmacion.json",
            repo=c["repo"], **kw,
        )  # fmt: skip


def test_la_confirmacion_mide_con_y_sin_swap_y_p1a_pide_las_dos(campana: dict[str, Any]) -> None:
    a = campana["almacen"]
    with pytest.raises(cb.ErrorSpot, match="no está en git"):
        _confirmar(campana)
    git(campana["repo"], "add", "docs/spot18/eleccion.json")
    git(campana["repo"], "commit", "-q", "-m", "La elección de la fase 18")
    c = _confirmar(campana)
    assert c["fase"] == 18 and c["uso"] == 1 and not c["segundo_uso"]
    assert c["eleccion"]["hipotesis"] == "H3"
    assert set(c["contrastes"]) == {"con_swap", "sin_swap"}
    assert set(c["contrastes"]["con_swap"]) == {"signo"}
    pu = c["puertas"]
    assert set(c["p_por_swap"]) == {"con_swap", "sin_swap"}
    assert c["p_contraste_p1a"] == max(c["p_por_swap"].values())
    assert pu["con_swap"]["p"] == c["p_por_swap"]["con_swap"]
    assert pu["p1a"] == (
        pu["con_swap"]["contraste_ok"] and pu["sin_swap"]["contraste_ok"]
        and pu["con_swap"]["apta"] and pu["sin_swap"]["apta"] and not pu["auditoria_pendiente"]
    )  # fmt: skip
    for v in (
        "con_swap",
        "sin_swap",
    ):  # la cuenta única de cada variante, completa y sin «ya mirada»
        assert set(c["cuenta"][v]) == {"completa", "sin_ya_miradas"}
        assert c["cuenta"][v]["sin_ya_miradas"] is not None
    # una prueba que cuenta (swap de la ficha) y una variante que no (swap cero), ambas enlazadas
    pf = filas(
        a, "SELECT cuenta_seleccion, params_json, timeframe FROM prueba WHERE tipo='portafolio'"
    )
    assert sorted(x[0] for x in pf) == [0, 1] and {x[2] for x in pf} == {"D1"}
    assert {json.loads(x[1])["cartera.swap"] for x in pf} == {"ficha", "cero"}
    assert filas(a, "SELECT count(*) FROM familia_madre")[0][0] >= 1
    # la de swap cero se midió con otra ficha: costes distintos en las pruebas de la confirmación
    assert (
        filas(
            a,
            "SELECT count(DISTINCT costes_hash) FROM prueba WHERE tramo='oos' AND tipo='backtest'",
        )[0][0]
        >= 2
    )
    # el índice sin descubrimiento no entra en H3, y la confirmación no pasa del corte del holdout
    cortes = {
        s: filas(a, f"SELECT corte FROM corte_holdout WHERE simbolo='{s}'")[0][0]
        for s in ("EURUSD", "GBPUSD")
    }
    assert all(m["tramo"][1] <= cortes[m["id"].split("|")[0]] for m in c["miembros"])
    campana["confirmacion"] = c


def test_la_confirmacion_se_abre_una_sola_vez_y_el_segundo_uso_se_marca(
    campana: dict[str, Any],
) -> None:
    with pytest.raises(cb.ErrorSpot, match=r"ya existe|una sola vez"):
        _confirmar(campana)
    c2 = _confirmar(campana, segundo_uso=True)
    assert c2["uso"] == 2 and c2["segundo_uso"]
    assert (campana["docs"] / "confirmacion-2.json").exists()
    with pytest.raises(cb.ErrorSpot, match="ya se confirmó"):
        fs.elegir(
            almacen=campana["almacen"], matriz_ruta=campana["mz_ruta"], componentes=["H3"],
            descubrimiento_ruta=campana["docs"] / "descubrimiento.json",
            salida=campana["docs"] / "otra.json",
            confirmacion_ruta=campana["docs"] / "confirmacion.json",
        )  # fmt: skip


def test_el_informe_junta_todo_con_una_sola_nota_y_el_cli_lo_escribe(
    campana: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    docs = campana["docs"]
    ruta = fs.escribir_informe(
        matriz_ruta=campana["mz_ruta"], salida=docs / "campana-spot-d1.md",
        tiempos_ruta=docs / "t.json", calibracion_ruta=docs / "calibracion.json",
        descubrimiento_ruta=docs / "descubrimiento.json", eleccion_ruta=docs / "eleccion.json",
        confirmacion_ruta=docs / "confirmacion.json",
    )  # fmt: skip
    texto = ruta.read_text(encoding="utf-8")
    for parte in ("# Campaña spot en D1 (fase 18)", "## Tramos de cada activo",
                  "sin descubrimiento",
                  "con swap", "sin swap", "P1-a", "## Calibración"):  # fmt: skip
        assert parte in texto
    assert texto.count("Resultados sobre datos pasados.") == 1
    assert main(["spot-campana", "informe", "--fase", "18", "--matriz", str(campana["mz_ruta"]),
                 "--salida", str(docs / "otro.md")]) == 0  # fmt: skip
    assert (docs / "otro.md").exists()


def test_el_cli_usa_las_rutas_de_la_fase_18_por_defecto(capsys: pytest.CaptureFixture[str]) -> None:
    import argparse

    from cli import spot_campana as cli

    args = argparse.Namespace(accion="descubrir", fase=18, matriz=None, salida=None, salida_md=None)
    cli._rutas_por_defecto(args)
    assert args.matriz.endswith("spot18\\matriz.json") or args.matriz.endswith("spot18/matriz.json")
    assert "descubrimiento.json" in args.salida
    args17 = argparse.Namespace(accion="matriz", fase=17, salida=None)
    cli._rutas_por_defecto(args17)
    assert args17.salida == str(fs.RUTA_MATRIZ)
