"""Blueprint, biblioteca y asistente (core/blueprint): del formulario a un grafo válido."""

import pytest
from pydantic import ValidationError

from core.blueprint import (
    PASOS_AVANZADO,
    PASOS_GUIADO,
    Blueprint,
    Entrada,
    Exclusiones,
    a_grafo,
    lista_de_control,
)
from core.blueprint.plantillas import BASE, REFERENCIA, asistente, plantilla, plantillas
from core.graph.hash import hash_completo
from core.graph.validar import validar
from core.mql.generador import generar

FAMILIAS = ["cruce_medias", "ruptura_donchian", "reversion_rsi_bollinger", "supertrend",
            "ruptura_sesion"]  # fmt: skip


def test_pasos() -> None:
    assert len(PASOS_GUIADO) == 6 and len(PASOS_AVANZADO) == 9
    assert PASOS_GUIADO[-1] == PASOS_AVANZADO[-1] == "test"


@pytest.mark.parametrize("familia", FAMILIAS)
@pytest.mark.parametrize("lados", ["largo", "corto", "ambos"])
def test_cada_familia_da_un_grafo_valido_y_exportable(familia: str, lados: str) -> None:
    g = a_grafo(Blueprint(nombre="P", entrada=Entrada(familia=familia), lados=lados))  # type: ignore[arg-type]
    assert validar(g) == []
    ordenes = [n for n in g.nodos if n.tipo.startswith("orden.")]
    assert len(ordenes) == (2 if lados == "ambos" else 1)
    assert generar(g)  # solo nodos que ya tienen plantilla MQL


def test_avanzado_con_todo() -> None:
    bp = Blueprint(
        modo="avanzado",
        nombre="Avanzado: supertrend y Donchian",
        timeframe="M15",
        entrada=Entrada(familia="supertrend"),
        corto=Entrada(familia="ruptura_donchian", barras=55),
        exclusiones=Exclusiones(
            dias=["lunes", "viernes"],
            desde_hora=8,
            hasta_hora=20,
            volatilidad="solo_alta",
            adx_minimo=20,
        ),
        trailing_atr=3.0,
        breakeven_r=1.0,
        tiempo="barras",
        tiempo_barras=48,
        cierre_viernes=True,
        riesgo="dinero",
        riesgo_valor=50,
    )
    g = a_grafo(bp)
    tipos = {n.tipo for n in g.nodos}
    assert {"filtro.horario", "filtro.dia_semana", "indicador.adx", "indicador.atr",
            "indicador.supertrend", "nivel.minimo_n", "salida.trailing_atr", "salida.breakeven",
            "salida.tiempo", "salida.cierre_viernes", "riesgo.dinero"} <= tipos  # fmt: skip
    assert g.id == "avanzado-supertrend-y-donchian" and g.timeframe == "M15"
    assert validar(g) == []
    assert hash_completo(a_grafo(bp)) == hash_completo(g)  # determinista


def test_lo_que_no_vale() -> None:
    with pytest.raises(ValidationError, match="rápida"):
        Entrada(familia="cruce_medias", rapida=30, lenta=10)
    with pytest.raises(ValidationError, match="guiado"):
        Blueprint(nombre="x", exclusiones=Exclusiones(dias=["lunes"]))
    with pytest.raises(ValidationError, match="cinco"):
        Exclusiones(dias=["lunes", "martes", "miercoles", "jueves", "viernes"])
    with pytest.raises(ValidationError, match="10 %"):
        Blueprint(nombre="x", riesgo_valor=15)
    with pytest.raises(ValidationError):
        Blueprint.model_validate({"nombre": "x", "kelly": True})  # ni Kelly ni Ryan Jones


def test_lista_de_control() -> None:
    g = a_grafo(Blueprint(nombre="P"))
    ps = lista_de_control(g)
    assert all(p.estado == "si" for p in ps[:5])
    assert [p.estado for p in ps[5:]] == ["pendiente"] * 5  # la escalera entera, por subir
    arriesgado = a_grafo(Blueprint(nombre="P", riesgo_valor=5))
    [r] = [p for p in lista_de_control(arriesgado) if "Arriesga" in p.texto]
    assert r.estado == "no" and "5" in r.detalle


def test_biblioteca() -> None:
    ps = plantillas()
    from core.blueprint.plantillas import FONDEO

    fondeo = [f for f in FONDEO.glob("*.json") if f.stem != "resultados"]
    assert (
        len(ps) == 5 + len(list(REFERENCIA.glob("*.json"))) + len(fondeo)
        and [p.origen for p in ps].count("base") == 5
        and [p.origen for p in ps].count("fondeo") == len(fondeo) == 6
    )
    assert {p.id for p in ps if p.origen == "base"} == {f"base-{k}" for k in BASE}
    assert plantilla("base-supertrend").perfil == "tendencia"
    assert plantilla("base-reversion_rsi_bollinger").perfil == "reversion"
    with pytest.raises(KeyError):
        plantilla("no-existe")


def test_asistente() -> None:
    a = asistente("swing", "eurusd", "bajo", perfil_activo="reversion")
    assert a.plantilla == "base-reversion_rsi_bollinger"
    assert (a.blueprint.simbolo, a.blueprint.timeframe, a.blueprint.riesgo_valor) == (
        "EURUSD", "H4", 0.5)  # fmt: skip
    assert a.blueprint.tiempo == "no" and validar(a.grafo) == []
    b = asistente("scalping", "XAUUSD", "alto", perfil_activo="tendencia")
    assert b.plantilla == "base-ruptura_sesion" and b.blueprint.timeframe == "M15"
    assert b.blueprint.riesgo_valor == 2.0 and b.blueprint.tiempo == "fin_dia"
    assert asistente("intradia", "XAUUSD", "medio").plantilla == "base-cruce_medias"
    assert "sin datos" in asistente("intradia", "XAUUSD", "medio").motivo


def test_cada_plantilla_trae_su_reporte_al_dia() -> None:
    """El reporte sintético es del grafo de hoy: si la plantilla cambia, hay que rehacerlo con
    `uv run python scripts/reportes_plantillas.py`."""
    from core.blueprint.plantillas import reporte

    for p in plantillas():
        if p.origen == "fondeo":  # su reporte es la medida real de la fase 13, no el sintético
            continue
        r = reporte(p.id)
        assert r is not None, f"falta el reporte de {p.id}"
        assert r["hash_completo"] == hash_completo(p.grafo), f"el reporte de {p.id} es viejo"
        assert set(r["series"]) == {"paseo", "deriva"}
        assert "valídala" in r["aviso"]
        assert "aparte" in r["registro"]
