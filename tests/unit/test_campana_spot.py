"""La parte pura de la campaña spot (fase 17, `core/banco/campana_spot.py`): la matriz fijada, lo ya
mirado, la medida ligera, los filtros con Benjamini-Hochberg, la propuesta, la elección sellada y su
commit, las puertas y los ganchos de la calibración. Sin almacén y sin motor: series sintéticas."""

import json
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from core.banco import campana_spot as cb
from core.banco import cartera_spot as cs
from core.banco.cartera_spot import Candidata
from core.banco.contraste_cartera import (
    calibrar_con_ventaja,
    calibrar_sin_ventaja,
    plantar_en_universo,
    universo_sintetico,
)
from core.banco.generador_spot import ACTIVOS, GRAFOS_POR_ACTIVO
from core.quantlab.mercado import benjamini_hochberg

REPO = Path(__file__).resolve().parents[2]
CORTE = "2023-10-21T14:42:00Z"


def info(inicios: dict[str, str] | None = None) -> dict[str, dict[str, Any]]:
    return {
        a: {
            "inicio": (inicios or {}).get(a, cb.INICIOS_DEFECTO[a]),
            "dataset_id": f"ds-{a}",
            "tf_base": "M15",
            "corte": CORTE,
            "primer_ts": "2003-12-31T22:00:00Z",
        }
        for a in ACTIVOS
    }


def matriz(
    entradas: list[str] | None = None,
    activos: dict[str, dict[str, Any]] | None = None,
    **cambios: Any,
) -> dict[str, Any]:
    return cb.construir_matriz(
        activos=activos or info(), parametros=cb.con_parametros(cambios or None), entradas=entradas
    )


# --- La matriz ----------------------------------------------------------------------------------


def test_la_matriz_tiene_las_416_combinaciones_y_52_ya_miradas() -> None:
    mz = matriz()
    t = mz["totales"]
    assert t["combinaciones"] == 416 == len(mz["combinaciones"])
    assert t["ya_miradas"] == 52
    assert t["por_activo"] == {a: GRAFOS_POR_ACTIVO for a in ACTIVOS}
    ids = [c["id"] for c in mz["combinaciones"]]
    assert len(set(ids)) == 416
    assert len({c["hash_grafo"] for c in mz["combinaciones"]}) == 416
    # las parejas ya miradas llevan la marca en todas sus variantes, lados y salidas
    marcadas = {(c["activo"], c["familia"]) for c in mz["combinaciones"] if c["ya_mirada"]}
    assert marcadas == cb.PAREJAS_YA_MIRADAS
    cb.verificar_matriz(mz)


def test_las_parejas_ya_miradas_son_las_de_numeros_json() -> None:
    """Las 8 parejas activo-familia de `docs/objetivo-1m/numeros.json` (versión 2) con pruebas
    asignadas a una familia: la constante del código es esa lista."""
    n = json.loads((REPO / "docs/objetivo-1m/numeros.json").read_text(encoding="utf-8"))
    assert n["meta"]["version_guion"] == 2
    leidas = {
        (a, cb.FAMILIA_NUMEROS[f])
        for a, v in n["numero4"].items()
        if a in ACTIVOS
        for f, x in v["por_familia"].items()
        if f != "sin_familia" and (x["seleccion"] or x["calibracion"])
    }
    assert leidas == cb.PAREJAS_YA_MIRADAS and len(leidas) == 8


def test_la_matriz_es_determinista_y_su_hash_depende_de_todo() -> None:
    assert matriz()["hash"] == matriz()["hash"]
    base = matriz(entradas=["canal N20"])["hash"]
    assert matriz(entradas=["canal N20", "canal N55"])["hash"] != base
    assert matriz(entradas=["canal N20"], vol_objetivo=0.02)["hash"] != base
    assert matriz(entradas=["canal N20"], activos=info({"EURUSD": "2005-01-01"}))["hash"] != base
    otro = info()
    otro["EURUSD"]["dataset_id"] = "otro"
    assert matriz(entradas=["canal N20"], activos=otro)["hash"] != base


def test_la_matriz_lleva_los_tramos_y_los_parametros_del_registro_previo() -> None:
    mz = matriz(entradas=["canal N20"])
    t = mz["tramos"]["EURUSD"]
    assert t["descubrimiento"] == {"desde": "2004-01-01", "hasta": "2018-01-01"}
    assert t["confirmacion"] == {"desde": "2018-01-01", "hasta": CORTE}  # hasta: el holdout
    assert t["calibracion"]["descubrimiento"]["hasta"] == "2011-01-01"
    assert t["calibracion"]["confirmacion"] == {"desde": "2011-01-01", "hasta": "2018-01-01"}
    # nada de la calibración toca la confirmación real ni el holdout
    assert t["calibracion"]["confirmacion"]["hasta"] <= t["confirmacion"]["desde"]
    assert mz["tramos"]["AUDUSD"]["inicio"] == "2008-01-01"
    assert mz["tramos"]["XAUUSD"]["inicio"] == "2006-01-01"
    p = mz["parametros"]
    for clave in ("semilla", "vol_objetivo", "cuenta", "perfil", "puertas", "escalera",
                  "calibracion", "tiempos", "sorteos", "remuestreos_cartera"):  # fmt: skip
        assert clave in p
    assert p["cuenta"]["capital"] == 5000 and p["cuenta"]["redondeo_lote"] in ("ficha", "exacto")
    assert p["calibracion"]["semillas"] == 200
    assert p["calibracion"]["semilla_base"] != p["calibracion"]["semilla_base_repeticion"]


def test_una_matriz_tocada_a_mano_no_pasa_la_verificacion() -> None:
    mz = matriz(entradas=["canal N20"])
    cb.comprobar_sello(mz, "x")
    malo = json.loads(json.dumps(mz))
    malo["combinaciones"][0]["ya_mirada"] = not malo["combinaciones"][0]["ya_mirada"]
    with pytest.raises(cb.ErrorSpot, match="sello"):
        cb.verificar_matriz(malo)
    # y un generador que cambia después de fijar la matriz tampoco
    otro = cb.sellar({**{k: v for k, v in mz.items() if k != "hash"}})
    otro["combinaciones"][0]["hash_grafo"] = "0" * 64
    otro = cb.sellar(otro)
    with pytest.raises(cb.ErrorSpot, match="generador"):
        cb.verificar_matriz(otro)


def test_tramos_incoherentes_se_rechazan() -> None:
    with pytest.raises(cb.ErrorSpot, match="confirmación"):
        cb.construir_matriz(
            activos={"EURUSD": {**info()["EURUSD"], "corte": "2017-06-01T00:00:00Z"}},
            parametros=cb.con_parametros(None),
            entradas=["canal N20"],
        )
    with pytest.raises(cb.ErrorSpot, match="calibración"):
        cb.construir_matriz(
            activos={"EURUSD": {**info()["EURUSD"], "inicio": "2012-01-01"}},
            parametros=cb.con_parametros(None),
            entradas=["canal N20"],
        )
    with pytest.raises(cb.ErrorSpot, match="plan"):
        cb.construir_matriz(activos={"ES": info()["EURUSD"]}, parametros=cb.con_parametros(None))


def test_los_parametros_se_mezclan_y_un_desconocido_es_un_error() -> None:
    p = cb.con_parametros({"cuenta": {"capital": 10_000.0}, "vol_objetivo": 0.02})
    assert p["cuenta"]["capital"] == 10_000 and p["cuenta"]["redondeo_lote"] == "ficha"
    assert p["vol_objetivo"] == 0.02
    assert cb.PARAMETROS_DEFECTO["cuenta"]["capital"] == 5000  # los de por defecto no cambian
    with pytest.raises(cb.ErrorSpot, match="desconocido"):
        cb.con_parametros({"inventado": 1})


def test_la_semilla_por_combinacion_es_estable_y_distinta() -> None:
    assert cb.semilla_de(5, "a", 1) == cb.semilla_de(5, "a", 1)
    assert cb.semilla_de(5, "a", 1) != cb.semilla_de(5, "a", 2)
    assert cb.semilla_de(5, "a") != cb.semilla_de(6, "a")


# --- La medida ligera -----------------------------------------------------------------------------


def ligera(
    cid: str, *, edge: float, semilla: int, n_dias: int = 600, n_ops: int = 300, p: float = 0.5,
    coste: float = 0.05, positivo: bool = True, azar_p: float | None = None,
) -> cb.Ligera:  # fmt: skip
    rng = np.random.default_rng(semilla)
    rend = rng.normal(edge / np.sqrt(252) * 0.01, 0.01, n_dias)
    activo, _, lado, _ = cid.split("|")
    return cb.Ligera(
        id=cid, simbolo=activo, lado=lado, familia=cid.split("|")[1].split()[0],  # type: ignore[arg-type]
        tramo="is", desde=0, hasta=n_dias, dias=np.arange(n_dias, dtype=np.int64) + 20_000,
        rend=rend, posicion=np.ones(n_dias, bool), n_operaciones=n_ops,
        sharpe=cs.sharpe_anual(rend),
        coste_pct_bruta=coste, positivo_spread_x15=positivo,
        referencias={
            "azar": cb.RefLigera(rng.normal(0, 0.01, n_dias), n_ops, azar_p if azar_p else p),
            "diaria": cb.RefLigera(rng.normal(0, 0.01, n_dias), n_ops, p),
        },
        avisos=["uno"],
    )  # fmt: skip


def test_la_medida_ligera_se_guarda_y_se_lee_igual(tmp_path: Path) -> None:
    lig = ligera("EURUSD|canal N20|largo|tiempo", edge=1.0, semilla=1)
    ruta = tmp_path / "a" / "000.npz"
    cb.guardar_ligera(ruta, lig)
    assert not list(ruta.parent.glob("*.tmp*"))  # se escribe de golpe
    b = cb.leer_ligera(ruta)
    assert (b.id, b.simbolo, b.lado, b.familia, b.tramo) == (
        lig.id,
        "EURUSD",
        "largo",
        "canal",
        "is",
    )
    np.testing.assert_array_equal(b.dias, lig.dias)
    np.testing.assert_array_equal(b.rend, lig.rend)
    np.testing.assert_array_equal(b.posicion, lig.posicion)
    assert b.referencias.keys() == lig.referencias.keys()
    np.testing.assert_array_equal(b.referencias["azar"].rend, lig.referencias["azar"].rend)
    assert b.p_referencia == lig.p_referencia == 0.5 and b.avisos == ["uno"]
    assert (b.n_operaciones, b.positivo_spread_x15) == (300, True)
    # sin ganancia bruta el coste es infinito y vuelve igual
    inf = ligera("EURUSD|canal N20|largo|tiempo", edge=0, semilla=2, coste=float("inf"))
    cb.guardar_ligera(ruta, inf)
    assert cb.leer_ligera(ruta).coste_pct_bruta == float("inf")
    # la referencia que falta es una serie de ceros
    assert not lig.referencia("inexistente").any() and len(lig.referencia("x")) == len(lig.dias)


# --- El descubrimiento -------------------------------------------------------------------------


def descubrimiento() -> tuple[dict[str, Any], dict[str, Any], dict[str, cb.Ligera]]:
    mz = matriz(
        entradas=["canal N20", "momento N24", "cruce_ema 10-50"],
        activos={a: info()[a] for a in ACTIVOS[:3]},
    )
    ligeras: dict[str, cb.Ligera] = {}
    for i, c in enumerate(mz["combinaciones"]):
        # unas pocas con ventaja y p chico, las demás ruido
        buena = i % 5 == 0
        ligeras[c["id"]] = ligera(
            c["id"], edge=2.0 if buena else 0.0, semilla=i, p=0.0005 if buena else 0.4,
            n_ops=300 if i % 7 else 100,  # algunas con pocas operaciones
            coste=0.30 if i % 9 == 0 else 0.05, positivo=i % 11 != 0,
        )  # fmt: skip
    d, _ = cb.resumen_descubrimiento(mz, ligeras)
    return mz, d, ligeras


def test_el_descubrimiento_aplica_bh_sobre_todas_y_los_cinco_filtros() -> None:
    mz, d, ligeras = descubrimiento()
    cb.comprobar_sello(d, "d")
    filas = d["filas"]
    assert len(filas) == len(mz["combinaciones"]) == 36
    ps = np.array([ligeras[f["id"]].p_referencia for f in filas])
    np.testing.assert_allclose([f["q_bh"] for f in filas], benjamini_hochberg(ps))
    # p_referencia es el mayor de los p de las dos referencias
    assert all(f["p_referencia"] == max(f["p_azar"], f["p_diaria"]) for f in filas)
    e = d["embudo"]
    orden = ["combinaciones", "operaciones", "sharpe_mitades", "q_bh", "coste", "spread_x15"]
    assert [e[k] for k in orden] == sorted((e[k] for k in orden), reverse=True)
    assert e["combinaciones"] == 36 and e["spread_x15"] == len(d["candidatas"]) > 0
    for f in filas:
        assert f["candidata"] == (not f["motivos"]) == (f["id"] in d["candidatas"])
        if f["n_operaciones"] <= cs.MIN_OPERACIONES:
            assert "operaciones" in f["motivos"]
        if f["coste_pct_bruta"] >= cs.COSTE_MAX:
            assert "coste" in f["motivos"]
        if not f["positivo_spread_x15"]:
            assert "spread_x15" in f["motivos"]
        if f["q_bh"] >= cs.Q_BH_MAX:
            assert "q_bh" in f["motivos"]
        if min(f["sharpe_a"], f["sharpe_b"]) <= cs.MIN_SHARPE_MITAD:
            assert "sharpe_mitades" in f["motivos"]
    # el filtro de BH usa las 24 de la matriz: con solo las candidatas daría q más chicas
    cands = [f for f in filas if f["candidata"]]
    assert all(f["q_bh"] < cs.Q_BH_MAX for f in cands)


def test_la_propuesta_es_la_regla_mecanica_y_el_informe_lleva_todas_las_combinaciones() -> None:
    mz, d, ligeras = descubrimiento()
    por_id = {f["id"]: f for f in d["filas"]}
    cands = [
        ligeras[i].candidata(q_bh=por_id[i]["q_bh"], ya_mirada=por_id[i]["ya_mirada"])
        for i in d["candidatas"]
    ]
    esperada = [c.id for c in cs.seleccionar(cands)]
    assert d["propuesta"]["ids"] == esperada
    assert [por_id[i]["en_propuesta"] for i in esperada] == [True] * len(esperada)
    if esperada:
        f = cs.riesgo_igualado([c for c in cands if c.id in esperada][: len(esperada)], 0.015)
        assert len(d["propuesta"]["factores"]) == len(esperada)
        assert all(x > 0 for x in d["propuesta"]["factores"]) or len(f) == 0
    assert set(d["propuesta_sin_ya_miradas"]["ids"]).isdisjoint(
        d["propuesta_sin_ya_miradas"]["ya_miradas"]
    )
    md = cb.informe_descubrimiento_md(d, mz)
    assert md.count(cb.NOTA) == 1 and md.endswith("\n")
    assert all(c["id"] in md for c in mz["combinaciones"])  # TODAS, candidatas o no
    assert "ya mirada" in md.lower()


def test_el_descubrimiento_pide_todas_las_medidas() -> None:
    mz, _, ligeras = descubrimiento()
    ligeras.pop(next(iter(ligeras)))
    with pytest.raises(cb.ErrorSpot, match="faltan"):
        cb.resumen_descubrimiento(mz, ligeras)


# --- La elección ----------------------------------------------------------------------------------


def test_la_eleccion_se_sella_y_avisa_de_lo_que_no_cumple() -> None:
    mz, d, ligeras = descubrimiento()
    por_id = {f["id"]: f for f in d["filas"]}
    no_cand = next(f["id"] for f in d["filas"] if not f["candidata"])
    buenas = d["candidatas"][:2]
    cands = [
        ligeras[i].candidata(q_bh=por_id[i]["q_bh"], ya_mirada=por_id[i]["ya_mirada"])
        for i in [*buenas, no_cand]
    ]
    el = cb.construir_eleccion(mz, d, cands, "manual")
    cb.comprobar_eleccion(el, mz, d)
    assert [c["id"] for c in el["componentes"]] == [*buenas, no_cand]
    assert all(c["factor_riesgo"] > 0 for c in el["componentes"])
    codigos = {a["codigo"] for a in el["avisos"]}
    assert codigos & {"operaciones", "q_bh", "coste", "spread_x15", "sharpe_mitades"}  # no_cand
    assert any(no_cand in a["componentes"] for a in el["avisos"])
    # tocada a mano: ya no cuadra
    malo = json.loads(json.dumps(el))
    malo["componentes"][0]["factor_riesgo"] *= 2
    with pytest.raises(cb.ErrorSpot, match="sello"):
        cb.comprobar_eleccion(malo, mz, d)
    # de otra matriz o de otro descubrimiento
    otra = matriz(entradas=["canal N20"], activos={"EURUSD": info()["EURUSD"]})
    with pytest.raises(cb.ErrorSpot, match="otra matriz"):
        cb.comprobar_eleccion(el, otra, d)
    d2 = cb.sellar({**{k: v for k, v in d.items() if k != "hash"}, "vol_objetivo": 0.5})
    with pytest.raises(cb.ErrorSpot, match="otro descubrimiento"):
        cb.comprobar_eleccion(el, mz, d2)
    with pytest.raises(cb.ErrorSpot, match="vacía"):
        cb.construir_eleccion(mz, d, [], "manual")
    with pytest.raises(cb.ErrorSpot, match="repetidos"):
        cb.construir_eleccion(mz, d, [cands[0], cands[0]], "manual")


def test_una_eleccion_con_ya_miradas_las_marca() -> None:
    mz, d, ligeras = descubrimiento()
    ya = next(c["id"] for c in mz["combinaciones"] if c["ya_mirada"])
    otra = next(c["id"] for c in mz["combinaciones"] if not c["ya_mirada"])
    por_id = {f["id"]: f for f in d["filas"]}
    cands = [
        ligeras[i].candidata(q_bh=por_id[i]["q_bh"], ya_mirada=por_id[i]["ya_mirada"])
        for i in (ya, otra)
    ]
    el = cb.construir_eleccion(mz, d, cands, "manual")
    assert [c["ya_mirada"] for c in el["componentes"]] == [True, False]
    assert any(a["codigo"] == "ya_mirada" for a in el["avisos"])


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def test_la_eleccion_tiene_que_estar_en_un_commit_sin_cambios(tmp_path: Path) -> None:
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "t@example.com")
    git(tmp_path, "config", "user.name", "t")
    git(tmp_path, "config", "commit.gpgsign", "false")
    f = tmp_path / "docs" / "spot" / "eleccion.json"
    f.parent.mkdir(parents=True)
    f.write_text("{}\n", encoding="utf-8")
    with pytest.raises(cb.ErrorSpot, match="no está en git"):  # sin añadir
        cb.comprobar_commiteado(f, tmp_path)
    git(tmp_path, "add", "docs/spot/eleccion.json")
    with pytest.raises(cb.ErrorSpot, match=r"sin commitear|ningún commit"):  # añadida
        cb.comprobar_commiteado(f, tmp_path)
    git(tmp_path, "commit", "-q", "-m", "elección")
    commit = cb.comprobar_commiteado(f, tmp_path)
    assert len(commit) == 40
    f.write_text('{"otra": 1}\n', encoding="utf-8")  # cambiada después del commit
    with pytest.raises(cb.ErrorSpot, match="sin commitear"):
        cb.comprobar_commiteado(f, tmp_path)
    git(tmp_path, "commit", "-qam", "cambio")
    assert cb.comprobar_commiteado(f, tmp_path) != commit
    fuera = tmp_path.parent / "fuera.json"
    fuera.write_text("{}", encoding="utf-8")
    with pytest.raises(cb.ErrorSpot, match="no está dentro"):
        cb.comprobar_commiteado(fuera, tmp_path)


# --- Las puertas ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "p,apta,sharpe,prob,ya,p1a,p1b,aud",
    [
        (0.004, True, 1.5, 0.25, False, True, True, False),  # las dos
        (0.004, True, 1.5, 0.10, False, True, False, False),  # cobra pero no el millón
        (0.02, True, 1.5, 0.30, False, False, False, False),  # el contraste no llega
        (0.004, False, 1.5, 0.30, False, False, False, False),  # no es apta para la cuenta
        (0.004, True, 3.1, 0.90, False, False, False, True),  # Sharpe sospechoso: auditoría
        (0.004, True, 1.5, 0.30, True, False, False, False),  # todo «ya mirada»: descriptiva
        (0.004, True, 1.5, None, False, True, False, False),  # sin escalera, no hay P1-b
    ],
)
def test_las_puertas_p1a_y_p1b(
    p: float,
    apta: bool,
    sharpe: float,
    prob: float | None,
    ya: bool,
    p1a: bool,
    p1b: bool,
    aud: bool,
) -> None:
    r = cb.puertas(
        p_contraste=p, apta=apta, sharpe=sharpe, prob_millon=prob,
        parametros=cb.con_parametros(None),
        todas_ya_miradas=ya,
    )  # fmt: skip
    assert (r["p1a"], r["p1b"], r["auditoria_pendiente"]) == (p1a, p1b, aud)
    assert r["umbrales"]["p1a_p"] == 0.01 and r["umbrales"]["p1b_prob_min"] == 0.20


# --- Los ganchos de la calibración ---------------------------------------------------------------


def test_plantar_en_universo_sube_el_sharpe_de_los_plantados_y_no_toca_el_original() -> None:
    u = universo_sintetico(3, n_candidatas=6, dias_desc=800, dias_conf=400)
    antes = [c.rend_conf.copy() for c in u]
    v = plantar_en_universo(u, 1.5, 3)
    assert [c.plantada for c in v] == [True] * 3 + [False] * 3
    for a, b in zip(u, v, strict=True):
        np.testing.assert_array_equal(a.rend_conf, antes[u.index(a)])  # el original, intacto
        if b.plantada:
            assert cs.sharpe_anual(b.candidata.rend) > cs.sharpe_anual(a.candidata.rend) + 1.0
            assert cs.sharpe_anual(b.rend_conf) > cs.sharpe_anual(a.rend_conf) + 1.0
            # la volatilidad que se usa es la del descubrimiento: la deriva es la misma en los dos
            d1 = float(np.mean(b.candidata.rend - a.candidata.rend))
            d2 = float(np.mean(b.rend_conf - a.rend_conf))
            assert d1 == pytest.approx(d2, rel=1e-9)
        else:
            assert b is a
    assert plantar_en_universo(u, 0.0, 0)[0] is u[0]


def test_la_fabrica_sustituye_al_universo_sintetico_en_la_calibracion() -> None:
    llamadas: list[int] = []

    def fab(s: int) -> Any:
        llamadas.append(s)
        return universo_sintetico(s, n_candidatas=12, dias_desc=600, dias_conf=300)

    a = calibrar_sin_ventaja(semillas=[1, 2, 3], remuestreos=99, fabrica=fab)
    b = calibrar_sin_ventaja(
        semillas=[1, 2, 3], remuestreos=99, n_candidatas=12, dias_desc=600, dias_conf=300
    )
    assert llamadas == [1, 2, 3] and a.p == b.p  # el mismo universo, el mismo p
    filas = calibrar_con_ventaja(
        [0.0, 1.5], semillas=[1, 2], remuestreos=99, n_plantadas=4, fabrica=fab
    )
    assert [f.efecto for f in filas] == [0.0, 1.5]
    assert filas[1].sharpe_medio > filas[0].sharpe_medio  # un efecto plantado se nota
    assert filas[1].plantadas_elegidas_medias >= filas[0].plantadas_elegidas_medias


_ = Candidata
