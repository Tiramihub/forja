# ruff: noqa: E501
"""Los números de la fase 17 (`docs/objetivo-1m/referencia/numeros.py`, versión 2): asignación de
pruebas a familias con un registro sintético, y el «antes» de la comisión (ADR-0064)."""

import importlib.util
import json
import sqlite3
from pathlib import Path

import pytest

REF = Path(__file__).resolve().parents[2] / "docs" / "objetivo-1m" / "referencia"
_spec = importlib.util.spec_from_file_location("numeros", REF / "numeros.py")
nm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nm)


@pytest.mark.parametrize(
    ("tipo", "params", "esperada"),
    [
        ("backtest", {"ema_rapida.periodo": 20, "ema_lenta.periodo": 50, "stop.multiplo": 2}, "cruce_medias"),
        ("backtest", {"rapida.periodo": 5, "lenta.periodo": 13, "compra.direccion": "largo"}, "cruce_medias"),
        ("backtest", {"rapida.periodo": 5, "lenta.periodo": 13, "rsi.periodo": 14}, "cruce_medias"),
        ("quantlab", {"campana.patron": "senales:RSI > 70"}, "rsi"),
        ("quantlab", {"binaria.patron": "senales:RSI < 30", "binaria.vencimiento": 1}, "rsi"),
        ("quantlab", {"campana.patron": "rangos:barra ancha (> 2 ATR)@3"}, "barra_grande"),
        ("quantlab", {"campana.patron": "momentum:tras una barra grande al alza"}, "barra_grande"),
        ("quantlab", {"binaria.regla": "autor__ea-011-rsi-v2-ea-mq5.de8878e2.01.corto"}, "rsi"),
        ("optimizacion", {"rango.desde_hora": 2, "rango.hasta_hora": 8, "ventana.desde_hora": 9}, "rango_asiatico"),
        ("backtest", {"rango.desde_hora": 0, "rango.hasta_hora": 7, "ventana.desde_hora": 7}, "rango_asiatico"),
        # Fuera de las 7 familias: sin familia (no se adivina).
        ("optimizacion", {"rango.desde_hora": 16, "rango.hasta_hora": 17}, None),
        ("backtest", {"rango.desde_hora": 7, "rango.hasta_hora": 11}, None),
        ("quantlab", {"campana.patron": "hora:04:00"}, None),
        ("quantlab", {"campana.patron": "momentum:tras una barra al alza"}, None),
        ("quantlab", {"proyeccion.patron": 20}, None),
        ("azar", {"senal.campo": "hora", "senal.desde": 12, "senal.hasta": 12}, None),
        ("backtest", {"b0.operador": "<", "c1.barras": 1, "orden.direccion": "largo"}, None),
        # Con nodos de IA es una mezcla: sin familia aunque lleve rsi, roc o medias.
        ("backtest", {"agente.alpha": 0.1, "roc.periodo": 10, "rsi.periodo": 14}, None),
        ("backtest", {"lstm.epocas": 4, "rapida.periodo": 8, "lenta.periodo": 21}, None),
    ],
)
def test_familia_de(tipo, params, esperada):
    assert nm.familia_de(tipo, params) == esperada


def _registro_sintetico() -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.execute(
        "CREATE TABLE prueba (id INTEGER PRIMARY KEY, simbolo TEXT, timeframe TEXT, desde TEXT, "
        "hasta TEXT, tipo TEXT, cuenta_seleccion INTEGER, params_json TEXT)"
    )
    cruce = json.dumps({"ema_rapida.periodo": 20, "ema_lenta.periodo": 50})
    rsi = json.dumps({"campana.patron": "senales:RSI > 70"})
    hora = json.dumps({"campana.patron": "hora:04:00"})
    filas = [
        # EURUSD: cruce en el tramo (sel), RSI en el tramo (cal), hora (sin familia)
        ("EURUSD", "H1", "2010-01-01T00:00:00Z", "2020-01-01T00:00:00Z", "backtest", 1, cruce),
        ("EURUSD", "H1", "2019-01-01T00:00:00Z", "2020-01-01T00:00:00Z", "quantlab", 0, rsi),
        ("EURUSD", "M15", "2010-01-01T00:00:00Z", "2024-01-01T00:00:00Z", "quantlab", 1, hora),
        # EURUSD: termina antes de 2018: no cuenta; empieza en el corte o después: no cuenta
        ("EURUSD", "H1", "2005-01-01T00:00:00Z", "2017-12-31T23:00:00Z", "backtest", 1, cruce),
        ("EURUSD", "H1", "2023-10-21T14:42:00Z", "2024-01-01T00:00:00Z", "backtest", 1, cruce),
        # EURUSD sin fechas: aparte
        ("EURUSD", "H1", None, None, "backtest", 1, cruce),
        # GBPUSD: una sola prueba, sin familia
        ("GBPUSD", "H1", "2018-06-01T00:00:00Z", "2019-06-01T00:00:00Z", "quantlab", 1, hora),
        # Otro activo del registro: no entra
        ("ES", "H1", "2018-06-01T00:00:00Z", "2019-06-01T00:00:00Z", "backtest", 1, cruce),
    ]
    con.executemany(
        "INSERT INTO prueba (simbolo, timeframe, desde, hasta, tipo, cuenta_seleccion, params_json) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)", filas,
    )
    return con


def test_numero4_asigna_a_familias_con_registro_sintetico():
    con = _registro_sintetico()
    cortes = {"EURUSD": "2023-10-21T14:42:00Z", "GBPUSD": "2023-10-21T14:42:00Z"}
    r = nm.numero4(con, cortes, max_id=10_000)
    eur = r["EURUSD"]
    assert eur["total_en_tramo"] == 3
    assert eur["sin_fechas"] == 1
    assert eur["por_familia"]["cruce_medias"] == {"seleccion": 1, "calibracion": 0, "por_tf": {"H1": 1}}
    assert eur["por_familia"]["rsi"] == {"seleccion": 0, "calibracion": 1, "por_tf": {"H1": 1}}
    assert eur["por_familia"]["sin_familia"] == {"seleccion": 1, "calibracion": 0, "por_tf": {"M15": 1}}
    assert r["GBPUSD"]["por_familia"] == {
        "sin_familia": {"seleccion": 1, "calibracion": 0, "por_tf": {"H1": 1}}
    }
    # Sin corte registrado: no se calcula; y los activos sin pruebas salen vacíos.
    assert r["USDJPY"]["corte"] is None
    # ES no es de la fase 17.
    assert "ES" not in r


def test_numero4_respeta_el_id_maximo():
    con = _registro_sintetico()
    cortes = {"EURUSD": "2023-10-21T14:42:00Z"}
    r = nm.numero4(con, cortes, max_id=1)
    assert r["EURUSD"]["total_en_tramo"] == 1
    assert list(r["EURUSD"]["por_familia"]) == ["cruce_medias"]
