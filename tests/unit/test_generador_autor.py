"""El generador spot con las salidas del autor (fase 23, parte B, plan §2; ADR-0072). Se escribieron
antes de dar el generador por bueno: el esquema 2 de la ficha, un caso conocido por salida (stop en
%, ROI escalonado, trailing, salida por señal con y sin beneficio, tiempo), la regla de las señales
en conflicto de freqtrade (en el grafo y en el motor), lo que bloquea (otras, esquema 1, R sin stop,
temporalidad) y la regresión: las fichas de la versión 1 dan los mismos grafos que antes.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from core.banco.ficha import validar_ficha
from core.banco.generador import EXCEPCION_SIN_STOP, evaluar_ficha
from core.banco.generador_autor import (
    PCT_INALCANZABLE,
    TEMPORALIDADES_SPOT,
    evaluar_ficha_spot,
    montar_lado_autor,
)
from core.graph.hash import hash_logica
from core.graph.migrar import cargar
from tests.unit.test_banco_generador import EMA10, EMA30, cmp, cte, ficha, px
from tests.unit.test_banco_generador_spot import correr

NO_SPOT = {"propuesta": "no", "falta": "PIEZA: custom_exit"}
RAIZ = Path(__file__).resolve().parents[2]
CRUCE = cmp("cruza_arriba", EMA10, EMA30)
CRUCE_ABAJO = cmp("cruza_abajo", EMA10, EMA30)


def ficha2(salidas: dict[str, Any], arbol: Any = CRUCE, **extra: Any) -> Any:
    return ficha(arbol, version_esquema=2, salidas=salidas, **extra)


class _Nodos(dict[str, dict[str, Any]]):
    """Los nodos por id; también resuelve una referencia «nodo.puerto»."""

    def __getitem__(self, ref: str) -> dict[str, Any]:
        return super().__getitem__(ref.split(".")[0])


def por_id(m: Any) -> _Nodos:
    assert m.datos is not None, m.faltas
    return _Nodos({n["id"]: n for n in m.datos["nodos"]})


def valores(n: dict[str, Any]) -> dict[str, Any]:
    return {k: v["valor"] for k, v in n.get("params", {}).items()}


ROI = {"tipo": "roi", "escalones": [{"minutos": 0, "pct": 0.04}, {"minutos": 30, "pct": 0.02},
                                    {"minutos": 60, "pct": 0.0}]}  # fmt: skip
TIPICA = {
    "stop": {"tipo": "pct", "valor": 0.10},
    "objetivo": ROI,
    "salida_por_senal": {"arbol_largo": CRUCE_ABAJO},
}


# --- el esquema 2 -------------------------------------------------------------------------------


def test_esquema_2_si_y_solo_si_hay_salidas() -> None:
    assert ficha2(TIPICA).version_esquema == 2
    assert ficha(CRUCE).version_esquema == 1
    with pytest.raises(ValueError, match="version_esquema 2"):
        ficha(CRUCE, salidas=TIPICA)
    with pytest.raises(ValueError, match="version_esquema 2"):
        ficha(CRUCE, version_esquema=2)


@pytest.mark.parametrize(
    "malo",
    [
        {"stop": {"tipo": "pct"}},  # sin valor
        {"stop": {"tipo": "atr", "valor": 2}},  # sin periodo
        {"objetivo": {"tipo": "roi", "escalones": []}},
        {
            "objetivo": {
                "tipo": "roi",
                "escalones": [{"minutos": 30, "pct": 0.1}, {"minutos": 0, "pct": 0.2}],
            }
        },
        {"objetivo": {"tipo": "roi", "escalones": [{"minutos": m, "pct": 0.1} for m in range(7)]}},
        {"objetivo": {"tipo": "r"}},
    ],
)
def test_salidas_incoherentes_no_validan(malo: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        ficha2(malo)


def test_otras_bloquea_el_spot_y_no_la_binaria() -> None:
    f = ficha2({**TIPICA, "otras": ["custom_exit por código"]}, montable_spot=NO_SPOT)
    assert "salidas que no encajan (otras)" in f.bloqueos_duros("spot")
    assert not any("otras" in b for b in f.bloqueos_duros("binaria"))
    with pytest.raises(ValueError, match="montable_spot no puede ser 'si'"):
        ficha2({**TIPICA, "otras": ["custom_exit"]})


# --- el grafo, salida a salida ------------------------------------------------------------------


def test_caso_tipico_de_freqtrade() -> None:
    m = montar_lado_autor(ficha2(TIPICA, temporalidad="H1"), "largo")
    ns = por_id(m)
    assert m.datos["timeframe"] == "H1" and "excepcion_sin_stop" not in m.datos
    assert m.datos["id"] == f"autor-{hash_logica(cargar({**m.datos, 'id': 'autor'}))[:16]}"
    # la entrada: el cruce y no la salida; la salida: el cruce a la baja y no la entrada
    orden = ns["orden"]
    assert orden["tipo"] == "orden.mercado" and valores(orden) == {"direccion": "largo"}
    y_ent = ns[orden["entradas"]["senal"]]
    assert y_ent["tipo"] == "logica.y"
    entrada, no_sal = y_ent["entradas"]["a"], y_ent["entradas"]["b"]
    assert ns[entrada]["tipo"] == "logica.cruza_arriba"
    salida = ns[no_sal]["entradas"]["a"]
    assert ns[no_sal]["tipo"] == "logica.no" and ns[salida]["tipo"] == "logica.cruza_abajo"
    sale = ns["sale"]
    assert sale["tipo"] == "salida.senal_contraria"
    y_sal = ns[sale["entradas"]["senal"]]
    assert y_sal["entradas"]["a"] == salida
    no_ent = ns[y_sal["entradas"]["b"]]
    assert no_ent["tipo"] == "logica.no" and no_ent["entradas"] == {"a": entrada}
    # el stop, en % (la ficha va en fracción); el ROI, con sus escalones
    assert ns["stop"]["tipo"] == "salida.stop_pct" and valores(ns["stop"]) == {"pct": 10.0}
    assert valores(ns["roi"]) == {
        "neto": "no", "pct_0": 0.04, "minutos_1": 30, "pct_1": 0.02, "minutos_2": 60, "pct_2": 0.0,
        "minutos_3": 0, "pct_3": 0.0, "minutos_4": 0, "pct_4": 0.0, "minutos_5": 0, "pct_5": 0.0,
    }  # fmt: skip
    assert "mantener" not in ns["roi"]["entradas"]
    assert ns["riesgo"]["tipo"] == "riesgo.porcentaje" and valores(ns["riesgo"]) == {
        "riesgo_pct": 1.0
    }


def test_roi_sin_escalon_en_cero_y_neto() -> None:
    obj = {"tipo": "roi", "neto": True, "escalones": [{"minutos": 120, "pct": 0.01}]}
    ns = por_id(montar_lado_autor(ficha2({**TIPICA, "objetivo": obj}), "largo"))
    v = valores(ns["roi"])
    assert v["pct_0"] == PCT_INALCANZABLE and v["neto"] == "si"
    assert (v["minutos_1"], v["pct_1"], v["minutos_2"]) == (120, 0.01, 0)


def test_ignorar_roi_con_la_entrada_mantiene_con_la_senal_cruda() -> None:
    sps = {"arbol_largo": CRUCE_ABAJO, "ignorar_roi_con_entrada": True}
    ns = por_id(montar_lado_autor(ficha2({**TIPICA, "salida_por_senal": sps}), "largo"))
    assert ns[ns["roi"]["entradas"]["mantener"]]["tipo"] == "logica.cruza_arriba"


def test_salida_solo_con_beneficio() -> None:
    sps = {"arbol_largo": CRUCE_ABAJO, "solo_con_beneficio": True, "margen_pct": 0.01}
    ns = por_id(montar_lado_autor(ficha2({**TIPICA, "salida_por_senal": sps}), "largo"))
    assert ns["sale"]["tipo"] == "salida.senal_con_beneficio"
    assert valores(ns["sale"]) == {"margen_pct": 0.01}


def test_trailing_atr_objetivos_y_tiempo() -> None:
    s = {
        "stop": {"tipo": "atr", "valor": 2.0, "periodo_atr": 14},
        "objetivo": {"tipo": "r", "valor": 3.0},
        "trailing": {"pct": 0.02, "activar_pct": 0.03, "solo_tras_activar": True},
        "tiempo_barras": 48,
    }
    ns = por_id(montar_lado_autor(ficha2(s), "largo"))
    assert valores(ns["stop"]) == {"multiplo": 2.0, "periodo_atr": 14}
    assert ns["objetivo"]["tipo"] == "salida.objetivo_r" and valores(ns["objetivo"]) == {
        "multiplo": 3.0
    }
    assert valores(ns["trailing"]) == {"pct": 0.02, "activar_pct": 0.03, "solo_tras_activar": "si"}
    assert valores(ns["fin"]) == {"modo": "barras", "barras": 48}
    assert "sale" not in ns  # sin salida por señal, la entrada va sola
    assert ns[ns["orden"]["entradas"]["senal"]]["tipo"] == "logica.cruza_arriba"
    obj_atr = {"tipo": "atr", "valor": 4.0, "periodo_atr": 10}
    ns = por_id(montar_lado_autor(ficha2({**s, "objetivo": obj_atr}), "largo"))
    assert ns["objetivo"]["tipo"] == "salida.objetivo_atr"


def test_sin_stop_lote_fijo_y_la_excepcion() -> None:
    m = montar_lado_autor(ficha2({"objetivo": ROI}), "largo")
    assert m.datos["excepcion_sin_stop"] == EXCEPCION_SIN_STOP
    assert por_id(m)["riesgo"]["tipo"] == "riesgo.lote_fijo"
    # el trailing ya es un stop: sin excepción, con lote fijo (no hay distancia inicial que medir)
    m = montar_lado_autor(ficha2({"trailing": {"pct": 0.05}}), "largo")
    assert "excepcion_sin_stop" not in m.datos and por_id(m)["riesgo"]["tipo"] == "riesgo.lote_fijo"


def test_objetivo_en_r_sin_stop_no_se_monta() -> None:
    m = montar_lado_autor(ficha2({"objetivo": {"tipo": "r", "valor": 2.0}}), "largo")
    assert not m.montado and m.faltas == ["objetivo:en R sin stop"]


def test_el_corto_usa_su_arbol_de_salida() -> None:
    sps = {"arbol_largo": CRUCE_ABAJO, "arbol_corto": CRUCE}
    f = ficha2({**TIPICA, "salida_por_senal": sps}, corto=CRUCE_ABAJO)
    ns = por_id(montar_lado_autor(f, "corto"))
    assert valores(ns["orden"]) == {"direccion": "corto"}
    y_sal = ns[ns["sale"]["entradas"]["senal"]]
    assert ns[y_sal["entradas"]["a"]]["tipo"] == "logica.cruza_arriba"


def test_temporalidades_de_la_convencion_3() -> None:
    ev = evaluar_ficha_spot(ficha2(TIPICA))
    assert ev.estado == "montable" and ev.temporalidades == list(TEMPORALIDADES_SPOT)
    assert ev.lados["largo"].datos["timeframe"] == "M5"
    ev = evaluar_ficha_spot(ficha2(TIPICA, temporalidad="H2"))
    assert ev.estado == "fuera" and ev.causa == "temporalidad:H2"


def test_lo_que_no_entra() -> None:
    assert evaluar_ficha_spot(ficha(CRUCE)).causa == "esquema:1"
    f = ficha2({**TIPICA, "otras": ["custom_stoploss"]}, montable_spot=NO_SPOT)
    assert evaluar_ficha_spot(f).causas[0] == "salidas:otras"
    duda = ficha2(TIPICA, montable_spot={"propuesta": "duda", "falta": "si el custom_exit cuenta"})
    assert evaluar_ficha_spot(duda).estado == "duda"
    sin_pieza = ficha2(
        TIPICA,
        entrada_larga=cmp(
            "mayor", {"tipo": "indicador", "nombre": "TSI_CD", "en_catalogo": False}, cte(0)
        ),
    )
    ev = evaluar_ficha_spot(sin_pieza)
    assert ev.estado == "fuera" and ev.causa == "pieza_falta"


def test_determinista() -> None:
    a = montar_lado_autor(ficha2(TIPICA), "largo")
    b = montar_lado_autor(ficha2(dict(reversed(list(TIPICA.items())))), "largo")
    assert a.datos == b.datos and a.hash == b.hash


# --- en el motor: la regla de las señales en conflicto ------------------------------------------


SUBE = cmp("mayor", px("cierre"), cte(100.5))
BAJA = cmp("menor", px("cierre"), cte(99.5))
SERIE = [100.0] * 30 + [101.0] * 5 + [99.0] * 5 + [100.0] * 5


def _grafo(salida: Any) -> Any:
    s = {"stop": {"tipo": "pct", "valor": 0.5}, "salida_por_senal": {"arbol_largo": salida}}
    m = montar_lado_autor(ficha2(s, arbol=SUBE, tipo_senal="estado", temporalidad="H1"), "largo")
    assert m.montado, m.faltas
    return m


def test_con_las_dos_senales_a_la_vez_ni_entra() -> None:
    assert correr(SERIE, _grafo(SUBE)).operaciones.num_rows == 0


def test_la_salida_por_senal_cierra_en_la_apertura_siguiente() -> None:
    ops = correr(SERIE, _grafo(BAJA)).operaciones.to_pylist()
    assert len(ops) == 1
    op = ops[0]
    assert op["motivo"] == "senal_contraria"
    assert op["precio_entrada"] == pytest.approx(101.0 + 0.10)  # abre en t+1, al ask
    assert op["precio_salida"] == pytest.approx(
        99.0
    )  # la primera barra en 99 da la señal; sale en la siguiente


# --- la regresión: las fichas de la versión 1, los mismos grafos ---------------------------------


def test_las_fichas_v1_dan_los_mismos_grafos() -> None:
    indice = json.loads(
        (RAIZ / "docs" / "banco" / "grafos" / "_indice.json").read_text(encoding="utf-8")
    )
    antes = {(r["ficha_id"], r["lado"]): r["hash"] for r in indice["reglas"]}
    ahora = {}
    for f in sorted((RAIZ / "docs" / "banco" / "fichas").glob("*.json")):
        if f.name.startswith("_"):
            continue
        fi = validar_ficha(json.loads(f.read_text(encoding="utf-8")))
        assert fi.version_esquema == 1
        for lado, m in evaluar_ficha(fi).lados.items():
            if m.montado:
                ahora[(fi.id, lado)] = m.hash
    assert ahora == antes


def test_stop_en_un_nivel() -> None:
    minimo = px("minimo")  # el mínimo de la barra de la señal: precio.low, un precio
    s = {"stop": {"tipo": "nivel", "nivel_largo": minimo}, "objetivo": {"tipo": "r", "valor": 2.0}}
    ns = por_id(montar_lado_autor(ficha2(s), "largo"))
    assert ns["stop"]["tipo"] == "salida.stop_nivel"
    assert set(ns["stop"]["entradas"]) == {"orden", "nivel_largo"}
    assert ns["riesgo"]["tipo"] == "riesgo.porcentaje"
    # el corto no tiene su nivel: no se monta ese lado
    f = ficha2(s, corto=CRUCE_ABAJO)
    assert montar_lado_autor(f, "corto").faltas == ["stop:en un nivel sin el del lado corto"]
    with pytest.raises(ValueError, match="nivel de algún lado"):
        ficha2({"stop": {"tipo": "nivel"}})
    with pytest.raises(ValueError, match="solo van con el stop en un nivel"):
        ficha2({"stop": {"tipo": "pct", "valor": 0.1, "nivel_largo": minimo}})
    # un nivel que no es un precio (el mínimo de hace una barra es una serie): la pieza falta
    hace1 = {**s, "stop": {"tipo": "nivel", "nivel_largo": px("minimo", desplazamiento=1)}}
    m = montar_lado_autor(ficha2(hace1), "largo")
    assert m.faltas == ["stop:el nivel no es un precio (precio o nivel.*)"]
