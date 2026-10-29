"""Importación de Dukascopy, calidad, día del bróker y remuestreo (plan de la Fase 1, §1)."""

import hashlib
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pyarrow as pa
import pytest

from core.data.almacen import Almacen
from core.data.calidad import informe_calidad
from core.data.formato import a_canonico
from core.data.importar.dukascopy import importar
from core.data.remuestreo import TF_NS, remuestrear
from core.data.tiempo import Calendario

M15 = 15 * 60 * 10**9
NY = Calendario("America/New_York", "17:00")


def ns(texto: str) -> int:
    return int(datetime.fromisoformat(texto).replace(tzinfo=UTC).timestamp()) * 10**9


def escribir_csv(ruta: Path, filas: list[tuple[str, float, float, float, float, float]]) -> None:
    lineas = ["timestamp,open,high,low,close,volume"]
    lineas += [f"{t}+00:00,{o},{h},{lo},{c},{v}" for t, o, h, lo, c, v in filas]
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")


# --- día del bróker ---------------------------------------------------------------


def test_dia_broker_cierra_a_las_17_ny() -> None:
    # Invierno (EST, UTC-5): 17:00 NY = 22:00 UTC.
    antes = ns("2024-01-10 21:45:00")
    despues = ns("2024-01-10 22:00:00")
    d = NY.dia(np.array([antes, despues]))
    assert d[1] == d[0] + 1
    # Verano (EDT, UTC-4): 17:00 NY = 21:00 UTC.
    antes, despues = ns("2024-07-10 20:45:00"), ns("2024-07-10 21:00:00")
    d = NY.dia(np.array([antes, despues]))
    assert d[1] == d[0] + 1


@pytest.mark.parametrize(
    ("antes_utc", "despues_utc"),
    [
        # Cambio de marzo de 2024 (domingo 10): el viernes 8 sigue en EST, el lunes 11 en EDT.
        ("2024-03-08 21:45:00", "2024-03-08 22:00:00"),
        ("2024-03-11 20:45:00", "2024-03-11 21:00:00"),
        # Cambio de noviembre de 2024 (domingo 3): el viernes 1 en EDT, el lunes 4 en EST.
        ("2024-11-01 20:45:00", "2024-11-01 21:00:00"),
        ("2024-11-04 21:45:00", "2024-11-04 22:00:00"),
    ],
)
def test_dia_broker_con_horario_de_verano(antes_utc: str, despues_utc: str) -> None:
    d = NY.dia(np.array([ns(antes_utc), ns(despues_utc)]))
    assert d[1] == d[0] + 1


def test_fin_de_semana_del_broker() -> None:
    # Viernes 16:45 NY es día de mercado; viernes 17:00 NY ya es sábado del bróker.
    viernes = ns("2024-01-12 21:45:00")
    sabado = ns("2024-01-12 22:00:00")
    domingo_noche = ns("2024-01-14 22:00:00")  # domingo 17:00 NY = lunes del bróker
    fin = NY.fin_de_semana(np.array([viernes, sabado, domingo_noche]))
    assert fin.tolist() == [False, True, False]
    assert NY.dia_semana(np.array([domingo_noche])).tolist() == [0]


def test_calendario_cierre_configurable() -> None:
    otro = Calendario("Europe/Madrid", "00:00")
    d = otro.dia(np.array([ns("2024-01-10 22:59:00"), ns("2024-01-10 23:00:00")]))
    assert d[1] == d[0] + 1  # medianoche de Madrid en invierno = 23:00 UTC


# --- importar ---------------------------------------------------------------------


def test_importar_dukascopy(tmp_path: Path) -> None:
    escribir_csv(tmp_path / "XAUUSD_2023_bid.csv", [])  # año vacío: solo cabecera
    filas_bid = [
        ("2024-01-10 10:00:00", 2000.0, 2001.0, 1999.5, 2000.5, 1.5),
        ("2024-01-10 10:15:00", 2000.5, 2002.0, 2000.0, 2001.5, 2.0),
        ("2024-01-10 10:30:00", 2001.5, 2001.5, 2001.5, 2001.5, 0.0),  # relleno: plana, vol 0
        ("2024-01-10 10:45:00", 2001.5, 2003.0, 2001.0, 2002.0, 1.0),
    ]
    filas_ask = [(t, o + 0.3, h + 0.3, lo + 0.3, c + 0.3, v) for t, o, h, lo, c, v in filas_bid]
    escribir_csv(tmp_path / "XAUUSD_2024_bid.csv", filas_bid)
    escribir_csv(tmp_path / "XAUUSD_2024_ask.csv", filas_ask[:3])  # falta el ask de una barra
    r = importar(tmp_path, "XAUUSD")
    t = r.tabla
    assert t.schema.equals(a_canonico(t).schema)
    assert t.num_rows == 3  # la barra de relleno se elimina
    assert t.column("ts").to_pylist()[0] == ns("2024-01-10 10:00:00")
    assert t.column("ask_open").to_pylist() == [2000.3, 2000.8, None]
    assert t.column("tick_volume").to_pylist() == [1.5, 2.0, 1.0]
    assert r.informe["barras_relleno_eliminadas"] == 1
    assert r.informe["barras_sin_ask"] == 1
    # Origen con el sha256 de cada fichero leído (el vacío también).
    rutas = {Path(o[0]).name: o[1] for o in r.origen}
    assert set(rutas) == {"XAUUSD_2023_bid.csv", "XAUUSD_2024_bid.csv", "XAUUSD_2024_ask.csv"}
    datos = (tmp_path / "XAUUSD_2024_bid.csv").read_bytes()
    assert rutas["XAUUSD_2024_bid.csv"] == hashlib.sha256(datos).hexdigest()


def test_importar_filtra_fechas_y_quita_duplicados(tmp_path: Path) -> None:
    escribir_csv(
        tmp_path / "EURUSD_2024-01_bid.csv",
        [
            ("2024-01-31 23:45:00", 1.1, 1.2, 1.0, 1.1, 5.0),
            ("2024-01-31 23:45:00", 1.1, 1.2, 1.0, 1.1, 5.0),  # repetida idéntica
        ],
    )
    escribir_csv(
        tmp_path / "EURUSD_2024-02_bid.csv", [("2024-02-01 00:00:00", 1.1, 1.2, 1.0, 1.15, 3.0)]
    )
    r = importar(tmp_path, "EURUSD")
    assert r.tabla.num_rows == 2
    assert r.informe["duplicados_eliminados"] == 1
    r2 = importar(tmp_path, "EURUSD", desde=datetime(2024, 2, 1, tzinfo=UTC))
    assert r2.tabla.num_rows == 1


def test_importar_duplicado_distinto_falla(tmp_path: Path) -> None:
    escribir_csv(
        tmp_path / "EURUSD_2024_bid.csv",
        [
            ("2024-01-31 23:45:00", 1.1, 1.2, 1.0, 1.1, 5.0),
            ("2024-01-31 23:45:00", 1.1, 1.2, 1.0, 1.3, 5.0),
        ],
    )
    with pytest.raises(ValueError, match="distintos"):
        importar(tmp_path, "EURUSD")


def test_importar_sin_ficheros(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        importar(tmp_path, "XAUUSD")


# --- calidad ----------------------------------------------------------------------


def serie(inicio: str, n: int, paso: int = M15, base: float = 100.0) -> dict[str, list[float]]:
    t0 = ns(inicio)
    c = [base + 0.01 * i for i in range(n)]
    return {
        "ts": [t0 + i * paso for i in range(n)],
        "open": list(c),
        "high": [x + 0.05 for x in c],
        "low": [x - 0.05 for x in c],
        "close": list(c),
        "tick_volume": [1.0] * n,
    }


def test_calidad() -> None:
    d = serie("2024-01-08 00:00:00", 400)  # lunes: todo dentro de la semana del bróker
    del d["ts"][100:104]  # hueco de una hora
    for k in ("open", "high", "low", "close", "tick_volume"):
        del d[k][100:104]
    d["high"][10] = d["low"][10] - 1  # OHLC incoherente
    d["close"][200] = d["close"][199] * 1.5  # salto anómalo
    d["high"][200] = max(d["high"][200], d["close"][200])
    d["low"][300] = 0.0  # precio cero
    t = a_canonico(pa.table(d))
    inf = informe_calidad(t, paso_ns=M15, calendario=NY)
    assert inf["filas"] == 396
    assert inf["huecos"]["numero"] == 1
    assert inf["huecos"]["mayores"][0]["barras"] == 4
    assert inf["ohlc_incoherente"]["numero"] >= 1
    assert inf["precios_cero"]["numero"] == 1
    assert inf["saltos_anomalos"]["numero"] >= 1
    assert 0 < inf["cobertura_pct"] <= 100
    assert inf["desde"] == "2024-01-08T00:00:00Z"


def test_calidad_spread_por_hora() -> None:
    d = serie("2024-01-08 00:00:00", 96)
    d |= {f"ask_{c}": [x + 0.2 for x in d[c]] for c in ("open", "high", "low", "close")}
    inf = informe_calidad(a_canonico(pa.table(d)), paso_ns=M15, calendario=NY)
    medias = inf["spread_medio_por_hora"]
    assert len(medias) == 24
    assert all(abs(v - 0.2) < 1e-9 for v in medias.values() if v is not None)


def test_almacen_guarda_calidad(tmp_path: Path) -> None:
    t = a_canonico(pa.table(serie("2024-01-08 00:00:00", 8)))
    inf = informe_calidad(t, paso_ns=M15, calendario=NY)
    m = Almacen(tmp_path).escribir(
        {("XAUUSD", "M15"): t}, fuente="dukascopy", calidad={"XAUUSD/M15": inf}
    )
    leido = Almacen(tmp_path).calidad(m.dataset_id)
    assert leido["XAUUSD/M15"]["filas"] == 8


# --- remuestreo -------------------------------------------------------------------


def test_remuestreo_h1() -> None:
    d = serie("2024-01-08 10:00:00", 8)  # dos horas exactas
    d |= {f"ask_{c}": [x + 0.2 for x in d[c]] for c in ("open", "high", "low", "close")}
    base = a_canonico(pa.table(d))
    ag = remuestrear(base, "M15", "H1", NY)
    t = ag.tabla
    assert t.num_rows == 2
    assert t.column("ts").to_pylist() == [ns("2024-01-08 10:00:00"), ns("2024-01-08 11:00:00")]
    assert t.column("open").to_pylist()[0] == d["open"][0]
    assert t.column("close").to_pylist()[0] == d["close"][3]
    assert t.column("high").to_pylist()[0] == max(d["high"][0:4])
    assert t.column("low").to_pylist()[1] == min(d["low"][4:8])
    assert t.column("ask_close").to_pylist()[1] == d["ask_close"][7]
    assert t.column("tick_volume").to_pylist() == [4.0, 4.0]
    # Cada barra sabe qué barras base la forman y cuál es la primera tras su cierre.
    assert ag.i0.tolist() == [0, 4]
    assert ag.i1.tolist() == [4, 8]


def test_remuestreo_d1_al_dia_del_broker() -> None:
    # 24 h de M15 desde las 20:00 UTC del lunes 8 (15:00 NY): cruza el cierre de las 17:00 NY.
    base = a_canonico(pa.table(serie("2024-01-08 20:00:00", 96)))
    ag = remuestrear(base, "M15", "D1", NY)
    assert ag.tabla.num_rows == 2
    # La segunda barra D1 empieza a las 22:00 UTC (17:00 NY), con apertura del día del bróker.
    assert ag.tabla.column("ts").to_pylist()[1] == ns("2024-01-08 22:00:00")
    assert ag.i0.tolist() == [0, 8]


def test_remuestreo_h4_alineado_al_broker() -> None:
    base = a_canonico(pa.table(serie("2024-01-08 21:00:00", 32)))  # 21:00 UTC = 16:00 NY
    ag = remuestrear(base, "M15", "H4", NY)
    # Bróker = NY+7 = UTC+2 en invierno: 21:00 UTC es 23:00 del bróker, dentro de la H4 de
    # 20:00 a 24:00 del bróker, que empieza a las 18:00 UTC. La siguiente empieza a las 00:00
    # del bróker = 22:00 UTC.
    primeras = ag.tabla.column("ts").to_pylist()[:2]
    assert primeras == [ns("2024-01-08 18:00:00"), ns("2024-01-08 22:00:00")]
    assert ag.i0.tolist()[:2] == [0, 4]


def test_remuestreo_ask_a_medias_es_nulo() -> None:
    d = serie("2024-01-08 10:00:00", 4)
    d |= {f"ask_{c}": [x + 0.2 for x in d[c]] for c in ("open", "high", "low", "close")}
    for c in ("open", "high", "low", "close"):
        d[f"ask_{c}"][2] = None  # type: ignore[call-overload]
    ag = remuestrear(a_canonico(pa.table(d)), "M15", "H1", NY)
    assert ag.tabla.column("ask_open").to_pylist() == [None]


def test_remuestreo_mismo_tf_y_errores() -> None:
    base = a_canonico(pa.table(serie("2024-01-08 10:00:00", 4)))
    ag = remuestrear(base, "M15", "M15", NY)
    assert ag.tabla.equals(base)
    assert ag.i1.tolist() == [1, 2, 3, 4]
    with pytest.raises(ValueError, match="menor"):
        remuestrear(base, "H1", "M15", NY)
    assert TF_NS["H1"] == 3600 * 10**9


def test_remuestreo_quita_fin_de_semana() -> None:
    base = a_canonico(pa.table(serie("2024-01-12 21:00:00", 8)))  # cruza viernes 17:00 NY
    ag = remuestrear(base, "M15", "H1", NY)
    assert ag.fin_de_semana_quitadas == 4
    assert ag.tabla.num_rows == 1
