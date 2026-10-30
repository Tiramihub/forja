"""Valores de los nodos de calendario y de niveles (los que usa el oráculo de la nota 86)."""

from typing import Any

import numpy as np
import pytest

from core.engine.mercado import construir
from core.engine.motor import ejecutar
from core.engine.series import EVALUADORES
from tests.unit.test_motor import SENAL, SIN_SLIP, barras, ficha, grafo, plano, stop

DIA = 96  # barras M15 por día


def _mercado(filas: list[tuple[float, float, float, float]], tf: str = "M15") -> Any:
    return construir(barras(filas), "M15", tf, ficha())


def _dias(n: int) -> list[tuple[float, float, float, float]]:
    """n días del bróker; el día d tiene máximo 100 + d y mínimo 90 - d."""
    filas = []
    for i in range(n * DIA):
        d = (i + 8) // DIA  # el lunes 00:00 UTC ya son las 02:00 del bróker del lunes
        filas.append((95.0, 95.5, 94.5, 95.0))
        if i % DIA == 40:
            filas[-1] = (95.0, 100.0 + d, 90.0 - d, 95.0)
    return filas


def ev(tipo: str, m: Any, entradas: dict[str, np.ndarray] | None = None, **params: Any) -> Any:
    return EVALUADORES[tipo](m, entradas or {}, params)


def test_nivel_dia_anterior_y_en_curso() -> None:
    m = _mercado(_dias(4))
    ant = ev("nivel.dia", m, cual="anterior", precio="bid")
    hoy = ev("nivel.dia", m, cual="en_curso", precio="bid")
    dia = m.base.dia
    cambio = np.flatnonzero(np.r_[False, dia[1:] != dia[:-1]])
    # Antes del primer cambio de día no hay día anterior.
    assert np.isnan(ant["maximo"][: cambio[0]]).all()
    j = cambio[0] + 50  # ya pasada la barra 40 del segundo día
    assert ant["maximo"][j] == pytest.approx(hoy["maximo"][cambio[0] - 1])
    assert hoy["maximo"][j] >= ant["maximo"][j]
    assert ant["rango"][j] == pytest.approx(ant["maximo"][j] - ant["minimo"][j])


def test_nivel_rango_dias() -> None:
    m = _mercado(_dias(6))
    r = ev("nivel.rango_dias", m, dias=2, precio="bid")
    dia = m.base.dia
    cambio = np.flatnonzero(np.r_[False, dia[1:] != dia[:-1]])
    # En el cuarto día (índice 3), la media es la de los rangos de los días 1 y 2.
    j = cambio[2] + 1
    rango_d = [ev("nivel.dia", m, cual="en_curso", precio="bid")["rango"][c - 1] for c in cambio]
    assert r["media"][j] == pytest.approx((rango_d[1] + rango_d[2]) / 2)


def test_primera_vez_y_ultima_barra_del_dia() -> None:
    m = _mercado(plano(3 * DIA))
    ultima = ev("logica.ultima_barra_dia", m)["evento"]
    primera = ev("logica.primera_barra_dia", m)["evento"]
    # La barra de las 21:45 UTC (16:45 NY) cierra el día del bróker en invierno.
    idx = np.flatnonzero(ultima)
    assert idx[0] == 87  # 21:45 UTC del lunes
    assert primera[88]
    s = np.zeros(m.barra.n, bool)
    s[[10, 20, 100, 101]] = True
    pv = ev("logica.primera_vez_dia", m, {"senal": s})["evento"]
    assert np.flatnonzero(pv).tolist() == [10, 100]


def test_filtro_horario() -> None:
    m = _mercado(plano(DIA))
    f = ev(
        "filtro.horario", m, desde_hora=10, desde_minuto=0, hasta_hora=11, hasta_minuto=0,
        reloj="utc",
    )["senal"]  # fmt: skip
    assert np.flatnonzero(f).tolist() == [40, 41, 42, 43]
    noche = ev(
        "filtro.horario", m, desde_hora=23, desde_minuto=0, hasta_hora=1, hasta_minuto=0,
        reloj="utc",
    )["senal"]  # fmt: skip
    assert noche[0] and noche[3] and not noche[4] and noche[92]


def test_filtro_dia_semana() -> None:
    m = _mercado(_dias(5))  # de lunes a viernes del bróker
    dias = {d: "operar" for d in ("lunes", "martes", "miercoles", "jueves", "viernes")}
    dias |= {"sabado": "operar", "domingo": "operar"}
    todo = ev("filtro.dia_semana", m, **dias)["senal"]
    assert todo.all()
    sin = ev("filtro.dia_semana", m, **(dias | {"martes": "excluir", "viernes": "excluir"}))
    dia = m.barra.dia_semana
    assert set(dia[sin["senal"]].tolist()) == {0, 2, 3}  # lunes, miércoles y jueves
    assert not sin["senal"][dia == 1].any() and not sin["senal"][dia == 4].any()


def test_otro_timeframe_alineado_al_cierre() -> None:
    filas = [(float(i), i + 0.5, i - 0.5, i + 0.25) for i in range(2 * DIA)]
    m = _mercado(filas)
    h1 = ev("datos.otro_timeframe", m, timeframe="H1", precio="bid")
    # En la barra M15 3 (la última de la primera hora) ya está cerrada esa H1.
    assert np.isnan(h1["close"][:3]).all()
    assert h1["close"][3] == pytest.approx(3.25)
    assert h1["close"][6] == pytest.approx(3.25)  # la segunda hora aún no ha cerrado
    assert h1["close"][7] == pytest.approx(7.25)
    with pytest.raises(ValueError, match="menor"):
        ev("datos.otro_timeframe", _mercado(filas, "H1"), timeframe="M30", precio="bid")


def test_maximo_minimo_n() -> None:
    filas = [(float(i), i + 1.0, i - 1.0, float(i)) for i in range(10)]
    m = _mercado(filas)
    mx = ev("nivel.maximo_n", m, barras=3, incluir_actual="no", precio="bid")["valor"]
    assert np.isnan(mx[:3]).all()
    assert mx[3] == pytest.approx(3.0)  # máximo de las barras 0-2 (2 + 1)
    mn = ev("nivel.minimo_n", m, barras=3, incluir_actual="si", precio="bid")["valor"]
    assert mn[2] == pytest.approx(-1.0)


def test_precio_medio_y_mercado() -> None:
    m = _mercado(plano(4))
    medio = ev("fuente.precio_medio", m)
    assert medio["close"][0] == pytest.approx(100.05)
    assert ev("fuente.mercado", m)["spread"][0] == pytest.approx(10.0)  # 0,10 / punto 0,01


def test_cierre_del_viernes() -> None:
    viernes = {
        "id": "viernes",
        "tipo": "salida.cierre_viernes",
        "entradas": {"orden": "entrada"},
        "params": {"hora_broker": {"valor": 20}},
    }
    filas = [*SENAL, *plano(5 * DIA, 101)]
    m = construir(barras(filas), "M15", "M15", ficha())
    op = ejecutar(grafo([stop(5.0), viernes]), m, SIN_SLIP).operaciones.to_pylist()[0]
    assert op["motivo"] == "viernes"
    k = op["k_salida"]
    assert m.base.dia_semana[k] == 4
    assert m.base.hora_broker[k] == 20 * 60
