"""Capas 4-6 de la suite (§9): sensibilidad, Monte Carlo y multiactivo."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from core.data.remuestreo import TF_NS
from core.trials.registro import Registro
from core.validate.config import ConfigValidacion
from core.validate.contexto import Contexto
from core.validate.montecarlo import curva, max_dd_pct, montecarlo, ruido
from core.validate.multiactivo import Activo, multiactivo, timeframes_vecinos
from core.validate.sensibilidad import parametros, sensibilidad, variantes
from core.validate.sinteticas import Ventaja, serie_sintetica
from tests.calibration import estrategias as e

H1 = TF_NS["H1"]
CFG = ConfigValidacion.rapida()
VENTAJA = Ventaja(hora=10, barras=4, delta=0.0015)


def tabla_ventaja(semilla: int = 7, dias: int = 6 * 260) -> Any:
    return serie_sintetica(dias=dias, semilla=semilla, vol_diaria=0.005, ventaja=VENTAJA)


_ABIERTOS: list[Registro] = []


def _abrir(ruta: Path) -> Registro:
    r = Registro(ruta)
    _ABIERTOS.append(r)
    return r


@pytest.fixture(autouse=True)
def _cerrar_registros() -> Iterator[None]:
    yield
    while _ABIERTOS:
        _ABIERTOS.pop().cerrar()


def contexto(tmp_path: Path, tabla: Any, grafo: Any, simbolo: str = "SINT") -> Contexto:
    ts = tabla.column("ts").to_numpy()
    return Contexto(
        grafo=grafo,
        tabla=tabla,
        simbolo=simbolo,
        ficha=e.ficha_sintetica(),
        tf_base="H1",
        tf="H1",
        registro=_abrir(tmp_path / "forja.sqlite"),
        raiz=tmp_path,
        corte_ns=int(ts[-1]) + H1,
    )


# --- sensibilidad -----------------------------------------------------------------


def test_parametros_y_variantes() -> None:
    g = e.ventaja()
    ps = parametros(g)
    # Solo los optimizables (las dos salidas por tiempo), no el stop fijo.
    assert [p.clave for p in ps] == ["tiempo_corto.barras", "tiempo_largo.barras"]
    rng = np.random.Generator(np.random.PCG64(0))
    vs = variantes(ps, CFG.sensibilidad, rng)
    uno = {(v.nivel, v.param): v.valores for v in vs if v.param}
    # 4 barras ±5 % no se mueve al redondear: se fuerza a un paso (ADR-0004).
    assert uno[("5", "tiempo_largo.barras")]["tiempo_largo.barras"] in (3, 5)
    assert {uno[("20", "tiempo_corto.barras")]["tiempo_corto.barras"]} <= {3, 5}
    # Ninguna variante repite la base ni se sale del rango del parámetro (2 a 6).
    base = {p.clave: p.valor for p in ps}
    assert all(v.valores != base for v in vs)
    assert all(2 <= x <= 6 for v in vs for x in v.valores.values())
    # Sin optimizables, se mueven todos los numéricos (menos el riesgo).
    sin = parametros(e.solo_compras_cruce_ema().model_copy())
    assert {p.clave for p in sin} >= {"lenta.periodo", "rapida.periodo"}


def test_sensibilidad_con_y_sin_ventaja(tmp_path: Path) -> None:
    ctx = contexto(tmp_path, tabla_ventaja(), e.ventaja())
    r = sensibilidad(ctx, ctx.espacio.actual, CFG.sensibilidad, CFG.umbrales, semilla=0)
    assert r.pct["20"] >= 70 and r.clase == "robusto"
    filas = ctx.registro._con.execute(
        "SELECT count(*), sum(cuenta_seleccion) FROM prueba WHERE tipo = 'sensibilidad'"
    ).fetchone()
    # Dos niveles que redondean a los mismos valores son la misma prueba en el registro.
    distintas = {tuple(v.variante.valores.items()) for v in r.variantes}
    assert filas[0] == len(distintas) and filas[1] == 0  # robustez: no suma a la N
    ruido_ = contexto(tmp_path / "b", serie_sintetica(dias=6 * 260, semilla=8), e.ventaja())
    r2 = sensibilidad(ruido_, ruido_.espacio.actual, CFG.sensibilidad, CFG.umbrales, semilla=0)
    assert r2.pct["20"] < 40 and r2.clase == "fragil"


# --- Monte Carlo ------------------------------------------------------------------


def test_curva_y_drawdown() -> None:
    eq = curva(np.array([100.0, -50.0, -50.0, 200.0]), 1000.0)
    assert eq.tolist() == [1000.0, 1100.0, 1050.0, 1000.0, 1200.0]
    assert max_dd_pct(eq) == pytest.approx(100 / 1100 * 100)


def test_ruido_mantiene_el_ohlc_coherente() -> None:
    t = serie_sintetica(dias=30, semilla=2)
    r = ruido(t, 0.1, np.random.Generator(np.random.PCG64(1)))
    x = {c: r.column(c).to_numpy() for c in r.column_names}
    assert np.all(x["high"] >= np.maximum(x["open"], x["close"]))
    assert np.all(x["low"] <= np.minimum(x["open"], x["close"]))
    sp = t.column("ask_close").to_numpy() - t.column("close").to_numpy()
    assert np.allclose(x["ask_close"] - x["close"], sp)
    assert not np.allclose(x["close"], t.column("close").to_numpy())


def test_montecarlo(tmp_path: Path) -> None:
    ctx = contexto(tmp_path, tabla_ventaja(), e.ventaja())
    r = montecarlo(ctx, ctx.espacio.actual, CFG.montecarlo, semilla=0)
    # Reordenar no cambia el beneficio final, solo el camino.
    assert r.reorden.final_constante
    assert r.dd_p95_pct >= r.dd_historico_pct * 0.5
    # El DD al percentil 95 se compara con el histórico (§9: < 1,5 veces). Aquí el camino
    # histórico tuvo suerte y su DD queda por debajo de lo típico: es lo que debe cazar.
    assert r.aprueba_dd == (r.dd_p95_pct <= 1.5 * r.dd_historico_pct)
    assert r.aprueba_ruina and r.ruina_pct < 1
    netos = {c.nombre: c.neto for c in r.costes}
    assert netos["spread ×2"] < netos["spread ×1,5"] < r.neto_base
    assert netos["comisión ×1,5"] <= r.neto_base
    assert len(r.ruido.finales) == CFG.montecarlo.reejecuciones
    assert len(r.desplazado.finales) == CFG.montecarlo.desplazamientos
    assert r.bootstrap.prob_perdida_pct < 5
    # Determinista con la semilla.
    r2 = montecarlo(ctx, ctx.espacio.actual, CFG.montecarlo, semilla=0)
    assert r2.bootstrap.finales.tolist() == r.bootstrap.finales.tolist()
    tipos = ctx.registro._con.execute(
        "SELECT count(*) FROM prueba WHERE tipo = 'montecarlo' AND cuenta_seleccion = 0"
    ).fetchone()[0]
    assert tipos > 0


# --- multiactivo ------------------------------------------------------------------


def test_timeframes_vecinos() -> None:
    assert timeframes_vecinos("H1", "M15") == ["M30", "H1", "H4"]
    assert timeframes_vecinos("H1", "H1") == ["H1", "H4"]
    assert timeframes_vecinos("D1", "M15") == ["H4", "D1"]


def test_multiactivo(tmp_path: Path) -> None:
    ctx = contexto(tmp_path, tabla_ventaja(), e.ventaja())

    def activo(simbolo: str, tabla: Any) -> Activo:
        ts = tabla.column("ts").to_numpy()
        return Activo(simbolo, tabla, e.ficha_sintetica(), "H1", int(ts[-1]) + H1, "sintetico")

    otros = [
        activo("CON", tabla_ventaja(semilla=31)),
        activo("SIN", serie_sintetica(dias=1560, semilla=32)),
    ]
    r = multiactivo(ctx, ctx.espacio.actual, otros, CFG.umbrales)
    assert set(r.celdas) == {
        ("CON", "H1"),
        ("CON", "H4"),
        ("SIN", "H1"),
        ("SIN", "H4"),
        ("SINT", "H4"),
    }
    assert r.celdas[("CON", "H1")].pasa and not r.celdas[("SIN", "H1")].pasa
    assert r.pct_relacionados == 50.0
    assert multiactivo(ctx, ctx.espacio.actual, [], CFG.umbrales).pct_relacionados is None
    filas = ctx.registro._con.execute(
        "SELECT count(*) FROM prueba WHERE tipo = 'backtest' AND cuenta_seleccion = 0"
    ).fetchone()[0]
    assert filas >= 5
