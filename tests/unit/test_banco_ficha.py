"""Esquema de la ficha y de la revisión del banco de reglas (fase 15, plan §2)."""
# ruff: noqa: E501

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from core.banco.ficha import (
    COMPROBACIONES,
    ErrorFicha,
    Ficha,
    escribir_esquemas,
    recorrer_arbol,
    validar_ficha,
    validar_respuesta_fichas,
    validar_respuesta_revision,
    validar_revision,
)

NO = {"valor": "no", "motivo": ""}


def cruce() -> dict[str, Any]:
    return {
        "op": "cruza_arriba",
        "a": {"tipo": "indicador", "nombre": "ema", "en_catalogo": True,
              "parametros": {"periodo": 10}, "fuente_lineas": "12"},
        "b": {"tipo": "indicador", "nombre": "ema", "en_catalogo": True,
              "parametros": {"periodo": 30}},
    }  # fmt: skip


def ficha_base() -> dict[str, Any]:
    return {
        "nombre": "Cruce de EMA",
        "descripcion": "Compra cuando la media rápida cruza por encima de la lenta.",
        "lados_fuente": "largo",
        "entrada_larga": cruce(),
        "entrada_corta": None,
        "tipo_senal": "evento",
        "temporalidad": "M15",
        "clase_activo": "divisas",
        "simbolos": ["EURUSD"],
        "zona_horaria": None,
        "ejecucion": "cierre_barra",
        "parametros": [{"nombre": "FastPeriod", "valor": 10}],
        "rejilla": NO, "martingala": NO, "promedia_a_la_baja": NO,
        "arbitraje": NO, "usa_ticks": NO, "repinta": NO,
        "montable_binaria": {"propuesta": "si"},
        "montable_spot": {"propuesta": "si"},
    }  # fmt: skip


def ficha_completa() -> dict[str, Any]:
    d = ficha_base()
    d["id"] = "autor__repo-ea-1a2b3c4d-01"
    d["fuente"] = {
        "repo_id": "autor__repo", "ruta": "ea.mq5", "url": "https://github.com/autor/repo",
        "licencia": "MIT", "sha256": "a" * 64,
        "primer_commit": "2024-01-02T10:00:00+01:00",
        "ultimo_commit": "2025-03-04T10:00:00+01:00",
        "fecha_publicacion": "2025-03-04T10:00:00+01:00",
    }  # fmt: skip
    return d


def test_ficha_valida() -> None:
    f = validar_ficha(ficha_completa())
    assert isinstance(f, Ficha) and f.fuente.repo_id == "autor__repo"
    nombres = [type(n).__name__ for n in recorrer_arbol(f.entrada_larga)]
    assert nombres == ["CondComparacion", "OpIndicador", "OpIndicador"]


def test_arbol_complejo_con_todo_el_vocabulario() -> None:
    d = ficha_completa()
    d["lados_fuente"] = "ambos"
    d["zona_horaria"] = "servidor"
    d["entrada_larga"] = {
        "op": "y",
        "args": [
            cruce(),
            {"op": "no", "arg": {"op": "menor", "a": {"tipo": "precio", "campo": "cierre"},
                                 "b": {"tipo": "minimo_n", "n": 20,
                                       "serie": {"tipo": "precio", "campo": "minimo"},
                                       "desplazamiento": 1}}},
            {"op": "entre", "valor": {"tipo": "hora", "zona_horaria": "servidor"},
             "minimo": {"tipo": "hora", "hora": 8, "minuto": 0, "zona_horaria": "servidor"},
             "maximo": {"tipo": "hora", "hora": 17, "zona_horaria": "Europe/London"}},
            {"op": "mayor_igual",
             "a": {"tipo": "resta", "a": {"tipo": "precio", "campo": "maximo"},
                   "b": {"tipo": "precio", "campo": "minimo"}},
             "b": {"tipo": "constante", "valor": 15, "unidad": "pips"}},
            {"op": "menor", "a": {"tipo": "dia_semana", "zona_horaria": "utc"},
             "b": {"tipo": "constante", "valor": 6}},
            {"op": "o", "args": [
                {"op": "mayor", "a": {"tipo": "indicador", "nombre": "rsi", "en_catalogo": True,
                                      "parametros": {"periodo": 14}, "desplazamiento": 1,
                                      "temporalidad": "H1"},
                 "b": {"tipo": "constante", "valor": 50.5}},
                {"op": "cruza_abajo", "a": {"tipo": "indicador", "nombre": "Jaw", "en_catalogo": False,
                                            "salida": "linea"},
                 "b": {"tipo": "cociente", "a": {"tipo": "producto",
                       "a": {"tipo": "precio", "campo": "tipico"},
                       "b": {"tipo": "constante", "valor": 2}},
                       "b": {"tipo": "suma", "a": {"tipo": "precio", "campo": "medio"},
                             "b": {"tipo": "precio", "campo": "apertura"}}}},
            ]},
        ],
    }  # fmt: skip
    d["entrada_corta"] = copy.deepcopy(d["entrada_larga"])
    f = validar_ficha(d)
    assert len(list(recorrer_arbol(f.entrada_larga))) > 20


@pytest.mark.parametrize(
    ("cambio", "texto"),
    [
        (lambda d: d["entrada_larga"].update(op="cruza_mucho"), "entrada_larga"),
        (lambda d: d["entrada_larga"].update(op="y", args=[cruce()]), "args"),
        (lambda d: d["entrada_larga"]["a"].update(en_catalogo=False), "catálogo"),
        (lambda d: d["entrada_larga"]["a"].update(nombre="zigzag_raro"), "catálogo"),
        (lambda d: d["entrada_larga"]["a"].update(desplazamiento=-1), "desplazamiento"),
        (lambda d: d["entrada_larga"]["a"].update(fuente_lineas="doce"), "fuente_lineas"),
        (lambda d: d["entrada_larga"]["a"].update(temporalidad="M7"), "temporalidad"),
        (lambda d: d["entrada_larga"]["a"].update(extra=1), "extra"),
        (lambda d: d["entrada_larga"].update(b={"tipo": "hora", "hora": 25, "zona_horaria": "utc"}), "hora"),
        (lambda d: d["entrada_larga"].update(b={"tipo": "hora", "hora": 3, "zona_horaria": "Marte/Fobos"}), "zona"),
        (lambda d: d["entrada_larga"].update(b={"tipo": "minimo_n", "n": 5, "serie": {"tipo": "precio", "campo": "cierre", "desplazamiento": 2}}), "desplazamiento 0"),
        (lambda d: d.update(lados_fuente="corto"), "entrada_larga debe ser null"),
        (lambda d: d.update(tipo_senal=None), "tipo_senal"),
        (lambda d: d["fuente"].update(sha256="xyz"), "sha256"),
        (lambda d: d["fuente"].pop("sha256"), "sha256"),
        (lambda d: d["fuente"].update(ultimo_commit="ayer"), "ISO"),
        (lambda d: d.update(id="a b"), "id"),
        (lambda d: d.update(ambiguedades=["¿periodo 14 o 21?"]), "ambigüedades"),
        (lambda d: d.update(rejilla={"valor": "si", "motivo": "abre niveles"}), "montable_spot"),
        (lambda d: d.update(usa_ticks={"valor": "si", "motivo": "lee el libro"}), "montable_binaria"),
        (lambda d: d.update(martingala={"valor": "si", "motivo": ""}), "motivo"),
        (lambda d: d.update(repinta={"valor": "duda", "motivo": "usa ZigZag"}), "duda"),
        (lambda d: d.update(ejecucion="orden_pendiente"), "orden pendiente"),
        (lambda d: d.update(entrada_larga=None, tipo_senal=None), "sin árbol"),
        (lambda d: d.update(montable_binaria={"propuesta": "no"}), "falta"),
        (lambda d: d.update(parametros=[{"nombre": "a", "valor": 1}, {"nombre": "a", "valor": 2}]), "repetidos"),
        (lambda d: d.update(simbolos="EURUSD"), "simbolos"),
    ],
)  # fmt: skip
def test_fichas_invalidas(cambio: Any, texto: str) -> None:
    d = ficha_completa()
    cambio(d)
    with pytest.raises(ErrorFicha) as e:
        validar_ficha(d)
    assert texto.lower() in str(e.value).lower()


def test_la_gestion_solo_bloquea_el_spot() -> None:
    d = ficha_completa()
    d.update(rejilla={"valor": "si", "motivo": "abre niveles"}, martingala={"valor": "duda", "motivo": "dobla el lote"})
    d["montable_spot"] = {"propuesta": "no", "falta": "rejilla"}
    f = validar_ficha(d)
    assert f.montable_binaria.propuesta == "si"
    assert f.bloqueos_duros("binaria") == [] and f.bloqueos_duros("spot") == ["marca rejilla = si"]


def test_ficha_sin_entrada_se_acepta_si_no_se_monta() -> None:
    d = ficha_completa()
    d.update(entrada_larga=None, tipo_senal=None)
    d["montable_binaria"] = {"propuesta": "no", "falta": "la regla no es de señal"}
    d["montable_spot"] = {"propuesta": "no", "falta": "la regla no es de señal"}
    assert validar_ficha(d).entrada_larga is None


def test_decision_no_puede_saltarse_un_bloqueo() -> None:
    d = ficha_completa()
    d["ambiguedades"] = ["no está claro el periodo"]
    d["montable_binaria"] = {"propuesta": "no", "falta": "ambigua", "decision": "si",
                             "decidido_por": "principal"}  # fmt: skip
    with pytest.raises(ErrorFicha):
        validar_ficha(d)
    d["montable_binaria"]["decision"] = "no"
    d["montable_spot"] = {"propuesta": "no", "falta": "ambigua"}
    validar_ficha(d)


def test_decision_y_decidido_por_van_juntas() -> None:
    d = ficha_completa()
    d["montable_binaria"] = {"propuesta": "si", "decision": "si"}
    with pytest.raises(ErrorFicha):
        validar_ficha(d)


def test_no_es_un_objeto() -> None:
    with pytest.raises(ErrorFicha):
        validar_ficha([1, 2])


def test_respuesta_de_fichas() -> None:
    r = validar_respuesta_fichas({"fichas": [ficha_base()]})
    assert len(r.fichas) == 1
    vacia = validar_respuesta_fichas({"fichas": [], "motivo_sin_fichas": "solo gestión de riesgo"})
    assert vacia.fichas == []
    with pytest.raises(ErrorFicha):
        validar_respuesta_fichas({"fichas": []})
    # el modelo no pone id ni fuente
    with pytest.raises(ErrorFicha):
        validar_respuesta_fichas({"fichas": [{**ficha_base(), "id": "x"}]})


def revision_base() -> dict[str, Any]:
    return {
        "comprobaciones": [{"id": c, "resultado": "ok", "detalle": "sin novedad"}
                           for c in COMPROBACIONES],
        "otras_discrepancias": [],
    }  # fmt: skip


def test_revision_valida() -> None:
    d = {**revision_base(), "ficha_id": "autor__repo-ea-1a2b3c4d-01", "revisor": "claude:sonnet"}
    r = validar_revision(d)
    assert not r.hay_discrepancias and r.resolucion is None
    d["comprobaciones"][2] = {
        "id": "repintado",
        "resultado": "discrepancia",
        "detalle": "usa ZigZag",
    }
    d["resolucion"] = {"decidido_por": "principal", "fecha": "2026-11-16", "texto": "no se monta"}
    assert validar_revision(d).hay_discrepancias


def test_revision_invalida() -> None:
    d = revision_base()
    d["comprobaciones"].pop()
    with pytest.raises(ErrorFicha, match="faltan"):
        validar_respuesta_revision(d)
    d = revision_base()
    d["comprobaciones"][0]["detalle"] = " "
    with pytest.raises(ErrorFicha):
        validar_respuesta_revision(d)
    d = revision_base()
    d["comprobaciones"][1]["id"] = "zona_horaria"
    with pytest.raises(ErrorFicha):
        validar_respuesta_revision(d)
    with pytest.raises(ErrorFicha):
        validar_revision({**revision_base(), "revisor": "x"})  # sin ficha_id


def test_esquemas_escritos(tmp_path: Path) -> None:
    rutas = escribir_esquemas(tmp_path)
    assert {r.name for r in rutas} == {
        "ficha.schema.json", "revision.schema.json",
        "respuesta_fichas.schema.json", "respuesta_revision.schema.json",
    }  # fmt: skip
    ficha = json.loads((tmp_path / "ficha.schema.json").read_text(encoding="utf-8"))
    assert "$defs" in ficha and "CondLogica" in ficha["$defs"]
    assert "id" in ficha["properties"] and "fuente" in ficha["properties"]
