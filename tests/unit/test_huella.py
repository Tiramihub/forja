"""Huella del bot (core/graph/huella.py): perfil por los nodos, Hurst y compatibilidad."""

from pathlib import Path

from core.graph.huella import AVISO, huella, perfil_de
from core.graph.migrar import cargar_fichero
from core.metrics.hurst import Hurst

REF = Path("tests/paridad/estrategias")


def h(valor: float, datos: int = 5000) -> Hurst:
    return Hurst(h=valor, h_sin_corregir=valor, tamanos=[], rs=[], datos=datos)


def test_perfil_por_los_nodos() -> None:
    assert perfil_de(cargar_fichero(REF / "01_cruce_ema.json"))[0] == "tendencia"  # cruce de medias
    assert perfil_de(cargar_fichero(REF / "03_rsi_media.json"))[0] == "reversion"
    assert perfil_de(cargar_fichero(REF / "07_adx_tendencia.json"))[0] == "tendencia"
    p, votos = perfil_de(cargar_fichero(REF / "08_sar_contraria.json"))
    assert p == "tendencia" and votos["tendencia"]


def test_compatibilidad_con_el_activo() -> None:
    g = cargar_fichero(REF / "01_cruce_ema.json")
    a = huella(g, h(0.62))
    assert (a.compatibilidad, a.perfil_activo) == ("a_favor", "tendencia")
    assert huella(g, h(0.38)).compatibilidad == "en_contra"
    assert huella(g, h(0.5)).compatibilidad == "neutra"
    assert huella(g).compatibilidad == "sin_lectura" and huella(g).hurst is None
    assert huella(g, h(0.62, datos=500)).notas
    assert "no es un backtest" in a.aviso and a.aviso == AVISO
    assert "rentabilidad" in a.aviso


def test_reversion_en_activo_que_revierte() -> None:
    g = cargar_fichero(REF / "03_rsi_media.json")
    assert huella(g, h(0.4)).compatibilidad == "a_favor"
    assert huella(g, h(0.6)).compatibilidad == "en_contra"
