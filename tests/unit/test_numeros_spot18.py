"""La asignación de pruebas a familias y el recuento de lo ya mirado del paso 2 de la fase 18
(`docs/spot18/numeros.py`), con un registro sintético."""

import importlib.util
import json
import sqlite3
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def numeros():
    spec = importlib.util.spec_from_file_location(
        "numeros_spot18", RAIZ / "docs" / "spot18" / "numeros.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize(
    ("tipo", "params", "esperado"),
    [
        ("backtest", {"ema1.periodo": 50, "ema2.periodo": 200}, ("cruce_ema", "")),
        ("azar", {"roc1.periodo": 120, "cte1.valor": 0}, ("momento", "")),
        ("backtest", {"canal1.barras": 55, "canal1.precio": "bid"}, ("ruptura", "")),
        ("backtest", {"rsi1.periodo": 2, "sma1.periodo": 200, "cmp1.operador": ">"},
         ("rsi_corto", "")),
        ("backtest", {"ema1.periodo": 50, "rsi1.periodo": 2}, (None, "mezcla")),
        ("backtest", {"agente.x": 1, "ema1.periodo": 50}, (None, "ia")),
        ("backtest", {"bollinger1.periodo": 20}, (None, "otra_regla")),
        ("quantlab", {"campana.patron": "senales:RSI > 70@H1"}, ("rsi_corto", "")),
        ("quantlab", {"campana.patron": "calendario:primeros 5 d�as del mes"},
         ("cambio_mes", "")),
        ("quantlab", {"campana.patron": "calendario:�ltimos 5 d�as del mes@D1"},
         ("cambio_mes", "")),
        ("quantlab", {"campana.patron": "calendario:ene"}, (None, "otra_regla")),
        ("quantlab", {"campana.patron": "hora:00:00"}, (None, "otra_regla")),
        ("backtest", {"rapida.periodo": 5, "lenta.periodo": 13}, ("cruce_ema", "")),
    ],
)
def test_familia_f18(numeros, tipo, params, esperado):
    assert numeros.familia_f18(tipo, params) == esperado


def test_exactos(numeros):
    emas = {"ema1.periodo": 50, "ema2.periodo": 200}
    assert numeros.exactos_f18("backtest", "H1", emas) == ["H3"]
    assert numeros.exactos_f18("backtest", "H1", {"canal1.barras": 55}) == ["H4"]
    assert numeros.exactos_f18("backtest", "D1", {"roc1.periodo": 63}) == ["H2"]
    assert numeros.exactos_f18("backtest", "H1", {"roc1.periodo": 63}) == []
    assert numeros.exactos_f18("quantlab", "D1", {"canal1.barras": 55}) == []


def _registro(filas):
    con = sqlite3.connect(":memory:")
    con.execute(
        "CREATE TABLE prueba (id INTEGER PRIMARY KEY, simbolo TEXT, timeframe TEXT, tipo TEXT, "
        "cuenta_seleccion INTEGER, desde TEXT, hasta TEXT, params_json TEXT)"
    )
    for i, (tf, tipo, sel, d, h, p) in enumerate(filas, 1):
        con.execute(
            "INSERT INTO prueba VALUES (?, 'EURUSD', ?, ?, ?, ?, ?, ?)",
            (i, tf, tipo, sel, d, h, json.dumps(p)),
        )
    return con


def test_lo_mirado_hasta_exclusivo_y_corte(numeros):
    ema = {"ema1.periodo": 50, "ema2.periodo": 200}
    con = _registro([
        ("H1", "backtest", 1, "2004-01-01", "2018-01-01", ema),   # acaba el 2018-01-01: no mira
        ("H1", "backtest", 1, "2004-01-01", "2018-01-02", ema),   # mira un día: cuenta, sel
        ("D1", "azar", 0, "2018-01-01", "2020-01-01", ema),       # cal
        ("D1", "backtest", 1, "2023-11-01", "2024-01-01", ema),   # desde >= corte: fuera
        ("H1", "backtest", 1, "2010-01-01", "2012-01-01", ema),   # antes de 2018: fuera
        ("H1", "backtest", 1, None, None, ema),                   # sin fechas
        ("H1", "backtest", 1, "2019-01-01", "2020-01-01", {"x.y": 1}),  # sin identificar
    ])
    r = numeros.numero_lo_mirado(con, {"EURUSD": "2023-10-21T00:00:00Z"}, 10)["EURUSD"]
    assert r["total_desde_2018"] == 3
    assert r["terminan_el_2018_01_01"] == 1
    assert r["sin_fechas"] == 1
    assert r["por_familia"]["cruce_ema"] == {
        "seleccion": 1, "calibracion": 1, "por_tf": {"H1": 1, "D1": 1},
    }
    assert r["por_familia"]["sin_familia"]["seleccion"] == 1
    assert r["parametros_exactos"]["H3"] == {"seleccion": 1, "calibracion": 1}
    pares = numeros.parejas_miradas({"EURUSD": r})
    assert [(p["activo"], p["familia"], p["ya_mirada"]) for p in pares] == [
        ("EURUSD", "cruce_ema", True)
    ]
    assert pares[0]["hipotesis_en_universo"] == ["H3"]
    assert numeros.numero_lo_mirado(con, {}, 10)["EURUSD"]["corte"] is None
