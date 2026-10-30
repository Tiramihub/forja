"""Evaluación de combinaciones con backtests reales: caché y paralelismo no cambian nada."""

import numpy as np

from core.engine.mercado import construir
from core.engine.motor import ejecutar
from core.optimize.espacio import Espacio
from core.optimize.evaluador import EvaluadorBacktest, Tarea
from core.optimize.optimizador import ConfigOptimizacion, optimizar
from core.validate.sinteticas import serie_sintetica
from tests.calibration.estrategias import ficha_sintetica
from tests.unit.test_optimizador import grafo

TABLA = serie_sintetica(dias=300, semilla=21)
TAREA = Tarea(grafo=grafo(), tabla=TABLA, tf_base="H1", tf="H1", ficha=ficha_sintetica())
COMBOS = [(0, 0, 0), (1, 2, 3), (3, 5, 4), (0, 0, 1), (1, 2, 4), (2, 1, 0), (3, 0, 2), (0, 4, 1)]


def igual(a: list, b: list) -> bool:  # type: ignore[type-arg]
    return all(
        x.idx == y.idx
        and x.puntuacion == y.puntuacion
        and x.metricas == y.metricas
        and np.array_equal(x.retornos, y.retornos)
        for x, y in zip(a, b, strict=True)
    )


def test_cache_no_cambia_el_resultado() -> None:
    e = Espacio.desde_grafo(TAREA.grafo)
    m = construir(TABLA, "H1", "H1", TAREA.ficha)
    cache: dict = {}  # type: ignore[type-arg]
    for x in COMBOS:
        g = e.aplicar(TAREA.grafo, x)
        con = ejecutar(g, m, TAREA.config, cache=cache).operaciones
        sin = ejecutar(g, m, TAREA.config).operaciones
        assert con.equals(sin)
    # Una EMA por periodo distinto (lenta y rápida), no una por combinación.
    periodos = {e.valores(x)[k] for x in COMBOS for k in ("l.periodo", "r.periodo")}
    assert len([k for k in cache if k[0] == "indicador.ema"]) == len(periodos)


def test_paralelo_igual_que_en_serie() -> None:
    with EvaluadorBacktest(TAREA) as serie, EvaluadorBacktest(TAREA, 2, umbral_paralelo=1) as par:
        a, b = serie(COMBOS), par(COMBOS)
        assert [x.idx for x in b] == COMBOS
        assert igual(a, b)
        assert par._grupo is not None  # de verdad se repartió
        assert len(serie.dias()) == len(a[0].retornos)


def test_optimizar_con_backtests() -> None:
    e = Espacio.desde_grafo(TAREA.grafo)
    cfg = ConfigOptimizacion(metodo="sobol", presupuesto=12, finalistas=2, vecinos_aleatorios=5)
    with EvaluadorBacktest(TAREA) as ev:
        r1 = optimizar(e, ev, cfg, semilla=0)
    with EvaluadorBacktest(TAREA) as ev:
        r2 = optimizar(e, ev, cfg, semilla=0)
    assert r1.evaluadas_busqueda == 12
    assert [c.idx for c in r1.top] == [c.idx for c in r2.top]
    assert all(c.meseta.vecinos > 0 for c in r1.candidatos)
