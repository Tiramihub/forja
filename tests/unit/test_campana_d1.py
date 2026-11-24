"""La parte pura de la segunda campaña spot, en D1 (fase 18): la matriz de las siete carteras con lo
que decide Adrián para los índices (descubrimiento con los datos que haya, «poco fiable», «sin
descubrimiento», confirmación desde 2018-01-01 o el inicio fiable), lo «ya mirado» de
`docs/spot18/numeros.json`, el inicio fiable del oro en 2004, el descubrimiento por cartera, la
elección de una hipótesis o ninguna, y las puertas con y sin swap. Todo sin almacén ni motor. Y que
la matriz de la fase 17 sigue dando la misma huella."""

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from core.banco import campana_d1 as cd
from core.banco import campana_spot as cb
from core.banco import generador_d1 as gd
from core.banco.campana_spot import ErrorSpot, Ligera, RefLigera

REPO = Path(__file__).resolve().parents[2]
NUMEROS = REPO / "docs" / "spot18" / "numeros.json"
CORTE = "2023-10-21T14:42:00Z"


def info(activo: str, primer: str, **extra: Any) -> dict[str, Any]:
    return {"dataset_id": f"ds-{activo}", "tf_base": "M1", "corte": CORTE,
            "primer_ts": f"{primer}T00:00:00Z", **extra}  # fmt: skip


def activos_reales() -> dict[str, dict[str, Any]]:
    """Los 18 activos con el primer dato que dice `numeros.json`."""
    n = json.loads(NUMEROS.read_text(encoding="utf-8"))
    return {a: info(a, n["coste_inicio"][a]["dataset"]["desde"][:10]) for a in gd.ACTIVOS}


def matriz(**kw: Any) -> dict[str, Any]:
    args: dict[str, Any] = {
        "activos": activos_reales(), "parametros": cd.con_parametros_d1(None),
        "numeros": cd.leer_numeros(NUMEROS),
    }  # fmt: skip
    return cd.construir_matriz_d1(**(args | kw))


# --- la fase 17 no cambia -------------------------------------------------------------------------


def test_la_matriz_de_la_fase_17_da_la_misma_huella() -> None:
    """Se vuelve a construir desde lo que lleva `docs/spot/matriz.json` y sale el mismo sello:
    generalizar el flujo no tocó ni el generador, ni los parámetros, ni la matriz de la fase 17."""
    mz = json.loads((REPO / "docs" / "spot" / "matriz.json").read_text(encoding="utf-8"))
    activos = {
        a: {"inicio": t["inicio"], "dataset_id": t["dataset_id"], "tf_base": t["tf_base"],
            "corte": t["confirmacion"]["hasta"], "primer_ts": t["primer_ts"]}
        for a, t in mz["tramos"].items()
    }  # fmt: skip
    nuevo = cb.construir_matriz(
        activos=activos, parametros=mz["parametros"],
        confirmacion_desde=mz["tramos"]["EURUSD"]["confirmacion"]["desde"],
    )  # fmt: skip
    assert nuevo["hash"] == mz["hash"]
    assert cd.fase_de(mz) == 17 and cd.temporalidad(mz) == "H1"
    assert cb.coste_max(mz) == 0.15
    cb.verificar_matriz(mz)


def test_una_matriz_sin_las_claves_nuevas_se_lee_como_la_fase_17() -> None:
    assert cd.fase_de({}) == 17 and cd.temporalidad({"parametros": {}}) == "H1"
    assert cb.coste_max({"parametros": {}}) == 0.15


# --- numeros.json ---------------------------------------------------------------------------------


def test_numeros_da_las_quince_parejas_ya_miradas_y_el_inicio_fiable() -> None:
    n = cd.leer_numeros(NUMEROS)
    assert n.estado == "leido" and len(n.parejas) == 15 and n.hash is not None
    assert {("EURUSD", "H3"), ("XAUUSD", "H3")} <= n.parejas
    h6 = {a for a, h in n.parejas if h == "H6"}
    h7 = {a for a, h in n.parejas if h == "H7"}
    assert h6 == {"ES", "NQ", "GDAXI", "EUS.IDX", "CHE.IDX", "FRA.IDX"}
    assert h7 == h6 | {"USA30.IDX"}
    assert n.inicios_fiables["XAUUSD"] == "2004-01-01"  # el oro, 2004 y no 2006
    assert n.inicios_fiables["ES"] == "2018-01-01"
    assert n.primeros_datos["ES"] == "2011-09-19"


def test_sin_numeros_la_entrada_queda_pendiente_y_no_marca_nada(tmp_path: Path) -> None:
    n = cd.leer_numeros(tmp_path / "no-existe.json")
    assert n.estado == "pendiente" and not n.parejas and n.hash is None
    mz = matriz(numeros=n)
    assert mz["numeros"]["estado"] == "pendiente" and mz["totales"]["ya_miradas"] == 0
    with pytest.raises(ErrorSpot, match="no está"):
        matriz(numeros=n, exigir_numeros=True)


# --- la matriz de las siete carteras --------------------------------------------------------------


def test_la_matriz_son_siete_carteras_y_66_combinaciones_con_la_marca_de_numeros() -> None:
    mz = matriz()
    assert mz["fase"] == 18 and mz["totales"]["pruebas"] == 7
    assert [c["hipotesis"] for c in mz["carteras"]] == list(gd.IDS)
    assert mz["totales"]["combinaciones"] == 66 and mz["totales"]["ya_miradas"] == 15
    assert [len(c["miembros"]) for c in mz["carteras"]] == [10, 10, 10, 10, 10, 8, 8]
    assert all(len(c["miembros"]) <= 10 for c in mz["carteras"])
    marcados = {(c["activo"], c["hipotesis"]) for c in mz["combinaciones"] if c["ya_mirada"]}
    assert marcados == {tuple(p) for p in mz["parejas_ya_miradas"]} and len(marcados) == 15
    h3 = next(c for c in mz["carteras"] if c["hipotesis"] == "H3")
    assert len(h3["ya_miradas"]) == 2
    cd.verificar_matriz_d1(mz)
    assert mz["hash"] == matriz()["hash"]  # determinista


def test_los_parametros_de_la_fase_18_salen_de_la_matriz() -> None:
    p = matriz()["parametros"]
    assert p["temporalidad"] == "D1" and cd.temporalidad(matriz()) == "D1"
    assert p["bloque"] == 20 and p["coste_max"] == 0.15
    assert p["cuenta"]["max_divisa_neta"] == 3
    assert p["puertas"]["con_y_sin_swap"] is True and p["medida"]["d1"] is True
    assert cb.coste_max(matriz()) == 0.15
    # cambiar un parámetro cambia la huella; uno desconocido se rechaza
    otro = cd.con_parametros_d1({"bloque": 10})
    assert matriz(parametros=otro)["hash"] != matriz()["hash"]
    with pytest.raises(ErrorSpot, match="desconocido"):
        cd.con_parametros_d1({"inventado": 1})


def test_el_oro_descubre_desde_2004_y_las_divisas_desde_su_inicio_fiable() -> None:
    t = matriz()["tramos"]
    assert t["XAUUSD"]["inicio"] == "2004-01-01" and not t["XAUUSD"]["poco_fiable"]
    assert t["XAUUSD"]["descubrimiento"] == {"desde": "2004-01-01", "hasta": "2018-01-01"}
    assert t["XAUUSD"]["confirmacion"]["desde"] == "2018-01-01"
    assert not t["EURUSD"]["sin_descubrimiento"]


def test_los_indices_descubren_con_lo_que_haya_marcado_poco_fiable() -> None:
    mz = matriz()
    es = mz["tramos"]["ES"]
    assert es["descubrimiento"] == {"desde": "2011-09-19", "hasta": "2018-01-01"}
    assert es["poco_fiable"] and not es["sin_descubrimiento"]
    assert es["inicio_fiable"] == "2018-01-01"
    assert es["confirmacion"]["desde"] == "2018-01-01"
    # su calibración parte el tramo corto en dos (el 2011 de las divisas no cabe)
    assert es["calibracion"]["partida_a_la_mitad"]
    assert es["calibracion"]["descubrimiento"]["desde"] == "2011-09-19"
    h6 = next(c for c in mz["carteras"] if c["hipotesis"] == "H6")
    assert set(h6["poco_fiables"]) == {c for c in h6["miembros"]}  # todos los índices con datos


def test_un_indice_sin_datos_antes_de_2018_sale_sin_descubrimiento_con_su_confirmacion() -> None:
    activos = activos_reales()
    activos["GBR.IDX"] = info(
        "GBR.IDX", "2018-03-01"
    )  # primer dato tras el corte del descubrimiento
    mz = matriz(activos=activos)
    t = mz["tramos"]["GBR.IDX"]
    assert t["sin_descubrimiento"] and t["descubrimiento"] is None and t["calibracion"] is None
    assert not t["poco_fiable"]
    assert t["confirmacion"]["desde"] == max("2018-01-01", t["inicio_fiable"])
    c = next(x for x in mz["combinaciones"] if x["id"].startswith("GBR.IDX|") and "H6" in x["id"])
    assert c["sin_descubrimiento"]
    h6 = next(x for x in mz["carteras"] if x["hipotesis"] == "H6")
    assert c["id"] in h6["miembros"] and c["id"] in h6["sin_descubrimiento"]
    assert len(cd.con_descubrimiento(mz)) == 66 - 2  # H6 y H7 de GBR.IDX no se miden
    # menos de un año de datos antes de 2018 tampoco da para descubrir
    activos["GBR.IDX"] = info("GBR.IDX", "2017-09-01")
    assert matriz(activos=activos)["tramos"]["GBR.IDX"]["sin_descubrimiento"]


def test_la_confirmacion_empieza_en_2018_o_en_el_inicio_fiable_lo_que_sea_mas_tarde() -> None:
    activos = activos_reales()
    activos["NQ"]["inicio_fiable"] = "2019-06-03"
    t = matriz(activos=activos)["tramos"]["NQ"]
    assert t["inicio_fiable"] == "2019-06-03" and t["confirmacion"]["desde"] == "2019-06-03"
    assert t["descubrimiento"]["hasta"] == "2018-01-01"  # el descubrimiento sigue acabando en 2018
    activos["NQ"]["inicio_fiable"] = (
        "2014-01-01"  # un inicio fiable anterior no adelanta la confirmación
    )
    assert matriz(activos=activos)["tramos"]["NQ"]["confirmacion"]["desde"] == "2018-01-01"
    activos["NQ"]["inicio_fiable"] = "2030-01-01"
    with pytest.raises(ErrorSpot, match="tras el corte"):
        matriz(activos=activos)


def test_una_cartera_de_mas_de_diez_miembros_se_rechaza(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cd.cs, "MAX_COMPONENTES", 9)
    with pytest.raises(ErrorSpot, match="el máximo es 9"):
        matriz()


def test_la_matriz_solo_con_algunas_hipotesis_y_activos() -> None:
    n = cd.leer_numeros(NUMEROS)
    activos = {a: v for a, v in activos_reales().items() if a in ("EURUSD", "GBPUSD", "ES")}
    mz = matriz(activos=activos, numeros=n, hipotesis=["H3", "H6"])
    assert [c["hipotesis"] for c in mz["carteras"]] == ["H3", "H6"]
    assert [len(c["miembros"]) for c in mz["carteras"]] == [2, 1]


def test_un_sello_roto_o_un_generador_distinto_se_detecta() -> None:
    mz = matriz()
    cd.verificar_matriz_d1(mz)
    roto = json.loads(json.dumps(mz))
    roto["parametros"]["bloque"] = 5
    with pytest.raises(ErrorSpot, match="sello"):
        cd.verificar_matriz_d1(roto)
    otro = json.loads(json.dumps(mz))
    otro["combinaciones"][0]["hash_grafo"] = "x"
    with pytest.raises(ErrorSpot):
        cd.verificar_matriz_d1(cb.sellar(otro))


# --- el descubrimiento por cartera ----------------------------------------------------------------

DIAS = 1800


def ligera(
    i: str, simbolo: str, semilla: int, deriva: float = 0.0, ref_sesgo: float = 0.0
) -> Ligera:
    rng = np.random.default_rng(semilla)
    rend = rng.normal(deriva, 0.002, DIAS)
    ref = rng.normal(ref_sesgo, 0.002, DIAS)
    tipo = "signo" if "ambos" in i else "azar"
    refs = {tipo: RefLigera(ref, 100, 0.5)}
    if tipo == "azar":
        refs["diaria"] = RefLigera(rng.normal(ref_sesgo, 0.002, DIAS), 100, 0.5)
    return Ligera(
        id=i, simbolo=simbolo, lado="ambos" if tipo == "signo" else "largo", familia="x",
        tramo="is", desde=0, hasta=DIAS, dias=np.arange(DIAS), rend=rend,
        posicion=np.ones(DIAS, bool), n_operaciones=200, sharpe=0.0, coste_pct_bruta=0.1,
        positivo_spread_x15=True, referencias=refs, bruta_media=10.0, coste_medio=1.0,
        neto_x15=500.0, n_stops=0, descriptivo={"comprar_y_mantener": rng.normal(0, 0.002, DIAS)},
    )  # fmt: skip


def mz_pequena() -> dict[str, Any]:
    activos = {a: info(a, "2004-01-02") for a in ("EURUSD", "GBPUSD", "USDJPY")}
    activos["ES"] = info("ES", "2012-03-01")
    activos["NQ"] = info("NQ", "2018-03-01")  # sin descubrimiento
    return cd.construir_matriz_d1(
        activos=activos, parametros=cd.con_parametros_d1({"remuestreos_cartera": 199}),
        numeros=cd.leer_numeros(NUMEROS), hipotesis=["H3", "H6"],
    )  # fmt: skip


def ligeras_de(mz: dict[str, Any], deriva_h3: float = 0.0) -> dict[str, Ligera]:
    out = {}
    for k, c in enumerate(cd.con_descubrimiento(mz)):
        d = deriva_h3 if c["hipotesis"] == "H3" else 0.0
        out[c["id"]] = ligera(c["id"], c["activo"], 100 + k, d)
    return out


def test_el_descubrimiento_da_una_fila_por_cartera_con_bh_sobre_las_de_la_matriz() -> None:
    mz = mz_pequena()
    desc = cd.resumen_descubrimiento_d1(mz, ligeras_de(mz))
    assert [f["hipotesis"] for f in desc["filas"]] == ["H3", "H6"]
    assert desc["embudo"]["carteras"] == 2
    f6 = desc["filas"][1]
    assert f6["sin_descubrimiento"] and len(f6["miembros"]) == 2  # ES con descubrimiento y NQ sin
    assert f6["poco_fiables"]  # ES, con datos anteriores al inicio fiable
    nq = next(m for m in f6["miembros"] if m["activo"] == "NQ")
    es = next(m for m in f6["miembros"] if m["activo"] == "ES")
    assert nq["sin_descubrimiento"] and nq["origen_factor"] == "media de la cartera"
    assert nq["factor_riesgo"] == pytest.approx(es["factor_riesgo"])  # la media de los demás
    assert es["origen_factor"] == "descubrimiento"
    assert desc["hash"] == cd.resumen_descubrimiento_d1(mz, ligeras_de(mz))["hash"]
    for f in desc["filas"]:
        assert 0 < f["q_bh"] <= 1 and f["p"] == max(f["p_por_referencia"].values())
    assert set(desc["filas"][0]["p_por_referencia"]) == {"signo"}
    assert set(f6["p_por_referencia"]) == {"azar", "diaria"}
    assert f6["comprar_y_mantener"] is not None
    cb.comprobar_sello(desc, "descubrimiento")


def test_la_candidata_pide_sharpe_en_las_dos_mitades_q_coste_y_diferencial() -> None:
    mz = mz_pequena()
    malo = cd.resumen_descubrimiento_d1(mz, ligeras_de(mz))
    assert not any(f["candidata"] for f in malo["filas"])  # sin ventaja, nada pasa
    # con una ventaja clara en la cartera H3 (deriva y referencia sin nada) pasa los filtros
    bueno = cd.resumen_descubrimiento_d1(mz, ligeras_de(mz, deriva_h3=0.0015))
    h3 = bueno["filas"][0]
    assert h3["candidata"] and h3["motivos"] == []
    assert bueno["candidatas"] == ["H3"]
    # el coste por encima del umbral de la matriz la descalifica
    lig = ligeras_de(mz, deriva_h3=0.0015)
    for k, v in list(lig.items()):
        if "H3" in k:
            lig[k] = Ligera(**{**v.__dict__, "coste_medio": 3.0})  # 30 % de la bruta
    caro = cd.resumen_descubrimiento_d1(mz, lig)["filas"][0]
    assert "coste" in caro["motivos"] and not caro["candidata"]
    lig2 = ligeras_de(mz, deriva_h3=0.0015)
    for k, v in list(lig2.items()):
        if "H3" in k:
            lig2[k] = Ligera(**{**v.__dict__, "neto_x15": -1.0})
    assert "spread_x15" in cd.resumen_descubrimiento_d1(mz, lig2)["filas"][0]["motivos"]


def test_sin_descubrimiento_en_ninguna_se_dice_y_faltan_medidas_se_rechaza() -> None:
    mz = mz_pequena()
    lig = ligeras_de(mz)
    falta = {k: v for k, v in lig.items() if "H3" not in k}
    with pytest.raises(ErrorSpot, match="faltan"):
        cd.resumen_descubrimiento_d1(mz, falta)
    md = cd.informe_descubrimiento_d1_md(cd.resumen_descubrimiento_d1(mz, lig), mz)
    assert (
        "poco fiables" in md
        and "sin descubrimiento" in md
        and "Resultados sobre datos pasados" in md
    )


# --- la elección: una hipótesis o ninguna ------------------------------------------------------


def test_se_elige_una_hipotesis_con_sus_factores_y_avisos_o_ninguna() -> None:
    mz = mz_pequena()
    desc = cd.resumen_descubrimiento_d1(mz, ligeras_de(mz))
    el = cd.construir_eleccion_d1(mz, desc, "H6")
    assert el["hipotesis"] == "H6" and len(el["componentes"]) == 2
    assert {c["origen_factor"] for c in el["componentes"]} == {
        "descubrimiento",
        "media de la cartera",
    }
    codigos = {a["codigo"] for a in el["avisos"]}
    assert {"no_candidata", "ya_mirada", "sin_descubrimiento", "poco_fiable"} <= codigos
    cd.comprobar_eleccion_d1(el, mz, desc)
    ninguna = cd.construir_eleccion_d1(mz, desc, None)
    assert ninguna["hipotesis"] is None and ninguna["componentes"] == []
    cd.comprobar_eleccion_d1(ninguna, mz, desc)
    with pytest.raises(ErrorSpot, match="no es una cartera"):
        cd.construir_eleccion_d1(mz, desc, "H1")
    roto = json.loads(json.dumps(el))
    roto["componentes"][0]["factor_riesgo"] = 9.0
    with pytest.raises(ErrorSpot, match="sello"):
        cd.comprobar_eleccion_d1(roto, mz, desc)
    otra = cd.resumen_descubrimiento_d1(mz, ligeras_de(mz, deriva_h3=0.001))
    with pytest.raises(ErrorSpot, match="otro descubrimiento"):
        cd.comprobar_eleccion_d1(el, mz, otra)


def test_sin_ningun_miembro_con_descubrimiento_no_se_puede_igualar_el_riesgo() -> None:
    activos = {"ES": info("ES", "2018-03-01"), "NQ": info("NQ", "2018-03-01")}
    mz = cd.construir_matriz_d1(
        activos=activos, parametros=cd.con_parametros_d1(None), numeros=cd.leer_numeros(NUMEROS),
        hipotesis=["H6"],
    )  # fmt: skip
    desc = cd.resumen_descubrimiento_d1(mz, {})
    assert desc["filas"][0]["motivos"] == ["sin_descubrimiento"] and not desc["candidatas"]
    with pytest.raises(ErrorSpot, match="ningún miembro tiene descubrimiento"):
        cd.construir_eleccion_d1(mz, desc, "H6")


def test_los_ya_miradas_se_reigualan_sin_ellos_y_el_factor_sin_descubrimiento_es_la_media() -> None:
    mz = mz_pequena()
    desc = cd.resumen_descubrimiento_d1(mz, ligeras_de(mz))
    f3 = desc["filas"][0]
    assert f3["ya_miradas"] and len(f3["ya_miradas"]) == 1  # EURUSD en H3
    assert f3["factores_sin_ya_miradas"] is not None and len(f3["factores_sin_ya_miradas"]) == 2
    assert f3["p_sin_ya_miradas"] is not None
    f6 = desc["filas"][1]  # ES y NQ de H6 son «ya mirada»: nada que juzgar sin ellos
    assert f6["factores_sin_ya_miradas"] is None and f6["p_sin_ya_miradas"] is None


def test_factores_cartera_iguala_el_riesgo_y_rellena_con_la_media() -> None:
    lig = ligeras_de(mz_pequena())
    ids = list(lig)[:3]
    cand = {ids[0]: lig[ids[0]].candidata(), ids[1]: lig[ids[1]].candidata(), ids[2]: None}
    f, origen = cd.factores_cartera(cand, ids, 0.015)
    assert origen == ["descubrimiento", "descubrimiento", "media de la cartera"]
    assert f[2] == pytest.approx((f[0] + f[1]) / 2)
    with pytest.raises(ErrorSpot):
        cd.factores_cartera({ids[0]: None}, [ids[0]], 0.015)


# --- el contraste de la confirmación y las puertas ---------------------------------------------


def test_el_contraste_de_confirmacion_juzga_sin_las_ya_miradas() -> None:
    mz = mz_pequena()
    lig = ligeras_de(mz, deriva_h3=0.002)
    ids = [i for i in lig if "H3" in i]
    cand = {i: lig[i].candidata() for i in ids}
    f, _ = cd.factores_cartera(cand, ids, 0.015)
    ya = {ids[0]}
    f_sin, _ = cd.factores_cartera({i: cand[i] for i in ids[1:]}, ids[1:], 0.015)
    kw = {"bloque": 20, "remuestreos": 199, "semilla": 3}
    r = cd.contraste_de_confirmacion(
        lig, ids, f, ya, dict(zip(ids[1:], f_sin, strict=True)), "signo", **kw
    )
    assert r["p_p1a"] == r["p_sin_ya_miradas"] and r["p"] < 0.05
    sin = cd.contraste_de_confirmacion(lig, ids, f, set(), None, "signo", **kw)
    assert sin["p_p1a"] == sin["p"] == r["p"]  # sin ya miradas, la cartera entera
    todas = cd.contraste_de_confirmacion(lig, ids, f, set(ids), None, "signo", **kw)
    assert todas["p_p1a"] == 1.0 and todas["p_sin_ya_miradas"] is None


def test_p1a_exige_pasar_con_y_sin_swap() -> None:
    p = cd.con_parametros_d1(None)
    kw = {"sharpe": 1.0, "prob_millon": None, "parametros": p, "todas_ya_miradas": False}
    ok = cd.puertas_d1(
        p_con_swap=0.001, p_sin_swap=0.002, apta_con_swap=True, apta_sin_swap=True, **kw
    )
    assert ok["p1a"] and ok["con_swap"]["contraste_ok"] and ok["sin_swap"]["contraste_ok"]
    solo_con = cd.puertas_d1(
        p_con_swap=0.001, p_sin_swap=0.02, apta_con_swap=True, apta_sin_swap=True, **kw
    )
    assert not solo_con["p1a"] and not solo_con["sin_swap"]["contraste_ok"]
    no_apta = cd.puertas_d1(
        p_con_swap=0.001, p_sin_swap=0.001, apta_con_swap=True, apta_sin_swap=False, **kw
    )
    assert not no_apta["p1a"] and not no_apta["sin_swap"]["apta"]
    # P1-b solo si P1-a pasa; y un Sharpe de más de 2 deja la auditoría pendiente
    b = cd.puertas_d1(p_con_swap=0.001, p_sin_swap=0.001, apta_con_swap=True, apta_sin_swap=True,
                      **(kw | {"prob_millon": 0.3}))  # fmt: skip
    assert b["p1b"]
    aud = cd.puertas_d1(p_con_swap=0.001, p_sin_swap=0.001, apta_con_swap=True, apta_sin_swap=True,
                        **(kw | {"sharpe": 2.1}))  # fmt: skip
    assert not aud["p1a"] and aud["auditoria_pendiente"]
    todas = cd.puertas_d1(
        p_con_swap=0.001, p_sin_swap=0.001, apta_con_swap=True, apta_sin_swap=True,
        **(kw | {"todas_ya_miradas": True}),
    )  # fmt: skip
    assert not todas["p1a"] and "descriptiva" in todas["estado"]


def test_la_matriz_elige_la_referencia_de_signo_y_cambia_la_huella() -> None:
    from core.flujos import spot_campana as fs

    assert fs._signo_modo(matriz()) == "rotacion"  # la que aprobó Adrián (plan §3b)
    mon = matriz(parametros=cd.con_parametros_d1({"medida": {"referencia_signo": True}}))
    per = matriz(parametros=cd.con_parametros_d1({"medida": {"referencia_signo": "permutacion"}}))
    assert fs._signo_modo(mon) == "moneda" and fs._signo_modo(per) == "permutacion"
    assert len({matriz()["hash"], mon["hash"], per["hash"]}) == 3
    assert fs._signo_modo({"parametros": {}}) == "moneda"  # la fase 17
