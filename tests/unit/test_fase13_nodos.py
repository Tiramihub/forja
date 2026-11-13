"""El nodo `nivel.rango_sesion` y el campo `habil_mes` (plan de la fase 13): casos a mano, el
cambio de horario de verano de Nueva York, el día sin franja y los meses que acaban en fin de
semana."""

from datetime import UTC, datetime

import numpy as np
import pyarrow as pa
import pytest

from core.data.ficha import fichas_ejemplo
from core.engine.mercado import construir
from core.engine.series import EVALUADORES

M5 = 5 * 60 * 10**9
FICHA = fichas_ejemplo()["XAUUSD"]  # servidor a la hora de Nueva York + 7


def _tabla(inicio: datetime, n: int, tf_ns: int = M5) -> pa.Table:
    t0 = int(inicio.timestamp()) * 10**9
    k = np.arange(n, dtype=float)
    c = 100 + k * 0.01
    return pa.table(
        {
            "ts": t0 + np.arange(n) * tf_ns,
            "open": c,
            "high": c + 0.5 + (k % 7) * 0.1,
            "low": c - 0.5 - (k % 5) * 0.1,
            "close": c,
            "ask_open": c + 0.2,
            "ask_high": c + 0.7 + (k % 7) * 0.1,
            "ask_low": c - 0.3 - (k % 5) * 0.1,
            "ask_close": c + 0.2,
            "tick_volume": np.ones(n),
        }
    )


def _rango(tabla: pa.Table, dh: int, dm: int, hh: int, hm: int) -> tuple:
    m = construir(tabla, "M5", "M5", FICHA)
    p = {"desde_hora": dh, "desde_minuto": dm, "hasta_hora": hh, "hasta_minuto": hm,
         "precio": "bid"}  # fmt: skip
    return m, {k: np.asarray(v) for k, v in EVALUADORES["nivel.rango_sesion"](m, {}, p).items()}


def test_rango_de_apertura_a_mano() -> None:
    """Franja de 16:30 a 17:00 del servidor: vacío hasta el cierre de la barra de las 16:55, y desde
    ahí el máximo y el mínimo de las seis barras de la franja, hasta el final del día."""
    tabla = _tabla(datetime(2024, 1, 10, 13, 0, tzinfo=UTC), 12 * 12)  # 12 horas de M5
    m, r = _rango(tabla, 16, 30, 17, 0)
    local = m.calendario.broker(m.barra.ts)
    minuto = (local % (86_400 * 10**9)) // (60 * 10**9)
    h = tabla.column("high").to_numpy()
    lo = tabla.column("low").to_numpy()
    franja = (minuto >= 16 * 60 + 30) & (minuto < 17 * 60)
    assert franja.sum() == 6
    ultima = int(np.flatnonzero(franja)[-1])
    assert np.isnan(r["maximo"][:ultima]).all()  # sin mirar el futuro
    dia = m.barra.dia
    mismo = dia == dia[ultima]
    tras = np.arange(len(h)) >= ultima
    assert np.allclose(r["maximo"][tras & mismo], h[franja].max())
    assert np.allclose(r["minimo"][tras & mismo], lo[franja].min())
    assert np.allclose(r["rango"][tras & mismo], h[franja].max() - lo[franja].min())
    assert np.isnan(r["maximo"][~mismo & tras]).all()  # el día siguiente empieza vacío


def test_las_930_de_nueva_york_con_y_sin_horario_de_verano() -> None:
    """El servidor va con Nueva York: las 16:30 del servidor son las 9:30 de Nueva York en
    invierno (14:30 UTC) y en verano (13:30 UTC)."""
    for fecha, utc_apertura in ((datetime(2024, 1, 10, 12, 0, tzinfo=UTC), 14),
                                (datetime(2024, 7, 10, 11, 0, tzinfo=UTC), 13)):  # fmt: skip
        tabla = _tabla(fecha, 12 * 6)
        _, r = _rango(tabla, 16, 30, 16, 35)  # solo la barra de las 16:30
        ts = tabla.column("ts").to_numpy()
        apertura = datetime(fecha.year, fecha.month, fecha.day, utc_apertura, 30, tzinfo=UTC)
        k = int(np.flatnonzero(ts == int(apertura.timestamp()) * 10**9)[0])
        assert r["maximo"][k] == pytest.approx(tabla.column("high").to_numpy()[k])
        assert np.isnan(r["maximo"][k - 1])


def test_un_dia_sin_franja_y_desde_mayor_que_hasta() -> None:
    tabla = _tabla(datetime(2024, 1, 10, 0, 0, tzinfo=UTC), 12 * 6)  # de 7:00 a 13:00 del servidor
    _, r = _rango(tabla, 16, 30, 17, 0)
    assert np.isnan(r["maximo"]).all()
    _, r = _rango(tabla, 10, 0, 9, 0)
    assert np.isnan(r["maximo"]).all()


def _habil(fechas: list[datetime], desde: int, hasta: int) -> list[bool]:
    tabla = _tabla(fechas[0], 1)
    ts = np.array([int(f.timestamp()) * 10**9 for f in fechas])
    n = len(ts)
    base = {c: np.full(n, 100.0) for c in tabla.column_names if c != "ts"}
    tabla = pa.table({"ts": ts, **base})
    m = construir(tabla, "M5", "M5", FICHA)
    p = {"campo": "habil_mes", "desde": desde, "hasta": hasta, "barra": "esta"}
    return [bool(x) for x in np.asarray(EVALUADORES["filtro.calendario"](m, {}, p)["senal"])]


def test_habil_mes_a_mano() -> None:
    """Noviembre de 2026 empieza en domingo y acaba en lunes: el 1.º hábil es el lunes 2 y el
    último, el lunes 30; el viernes 27 es el penúltimo. Mediodía del servidor (5:00 UTC)."""

    def d(dia: int, mes: int = 11) -> datetime:
        return datetime(2026, mes, dia, 5, 0, tzinfo=UTC)  # 12:00 del servidor

    fechas = [d(2), d(3), d(4), d(5), d(27), d(30), d(1, 12), d(3, 12), d(4, 12)]
    assert _habil(fechas, 1, 1) == [True] + [False] * 5 + [
        True,
        False,
        False,
    ]  # el 1 de dic., martes
    assert _habil(fechas, -1, -1) == [False] * 5 + [True, False, False, False]
    assert _habil(fechas, -2, -1) == [False] * 4 + [True, True, False, False, False]
    # El centro del mes: del 4.º hábil al 4.º por el final (el 5 de nov. y el 4 de dic. son el 4.º).
    assert _habil(fechas, 4, -4) == [False, False, False, True, False, False, False, False, True]
    # La ventana del cambio de mes, del último hábil al 3.º del siguiente.
    assert _habil(fechas, -1, 3) == [True, True, True, False, False, True, True, True, False]
    # Un fin de semana nunca es hábil (el motor no tiene barras de fin de semana: directo).
    from core.engine.series import _en_habil_mes

    finde = np.array([int(d(7).timestamp()), int(d(8).timestamp())]) * 10**9
    assert not _en_habil_mes(finde, 1, 31).any()
