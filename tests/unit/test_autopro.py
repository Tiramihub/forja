"""Auto-Pro (ADR-0019): barrido grueso → fino y exclusiones de días, horas y lados."""

from typing import Any

import numpy as np
import pytest

from core.graph.esquema import ParamOpcion
from core.optimize.autopro import con_exclusiones, indices_gruesos, rejilla_gruesa
from core.optimize.espacio import Espacio
from core.optimize.optimizador import ConfigOptimizacion, optimizar
from tests.calibration import estrategias as e
from tests.unit.test_optimizador import evaluador_analitico, grafo

ANCHO = {"valor": 100, "min": 5, "max": 300, "paso": 5, "optimizable": True}  # 60 valores


def test_indices_gruesos() -> None:
    assert indices_gruesos(5, 8) == [0, 1, 2, 3, 4]
    g = indices_gruesos(60, 8)
    assert len(g) == 8 and g[0] == 0 and g[-1] == 59  # los extremos entran
    assert g == sorted(set(g))


def test_rejilla_gruesa() -> None:
    e = Espacio.desde_grafo(grafo(lenta=ANCHO))  # l: 60, r: 6, s: 5
    g = rejilla_gruesa(e, 8)
    assert len(g) == 8 * 6 * 5
    assert {x[0] for x in g} == set(indices_gruesos(60, 8))


def test_autopro_afina_alrededor_de_la_meseta() -> None:
    """Una meseta estrecha en el parámetro ancho, entre dos puntos de la rejilla gruesa: el
    barrido fino la encuentra con muchas menos evaluaciones que la rejilla completa."""
    e = Espacio.desde_grafo(grafo(lenta=ANCHO))

    def f(lote: list[tuple[int, ...]]) -> list[float]:
        # Máximo en el índice 31 de l, cayendo despacio: cerca, una meseta; lejos, nada.
        return [max(0.0, 3.0 - 0.15 * abs(x[0] - 31)) + 0.01 * x[1] for x in lote]

    cfg = ConfigOptimizacion(metodo="autopro", presupuesto=600)
    r = optimizar(e, evaluador_analitico(e, f), cfg, semilla=0)
    assert abs(r.top[0].idx[0] - 31) <= 2
    assert r.evaluadas_busqueda <= 600 < e.tamano
    # Determinista.
    assert optimizar(e, evaluador_analitico(e, f), cfg, semilla=0).top == r.top


def test_autopro_respeta_el_presupuesto() -> None:
    e = Espacio.desde_grafo(grafo(lenta=ANCHO))

    def f(lote: list[tuple[int, ...]]) -> list[float]:
        return [float(np.sin(x[0] / 5.0) + x[2]) for x in lote]

    r = optimizar(
        e, evaluador_analitico(e, f), ConfigOptimizacion(metodo="autopro", presupuesto=100), 0
    )
    assert r.evaluadas_busqueda <= 100


def _params(g: Any, nodo: str) -> dict[str, Any]:
    return next(n for n in g.nodos if n.id == nodo).params


def test_exclusiones() -> None:
    base = e.ventaja()
    g = con_exclusiones(base, {"dias", "horas", "lados"})
    esp = Espacio.desde_grafo(g)
    claves = {d.clave for d in esp.dims}
    # Días: un filtro nuevo con los siete días optimizables.
    assert {f"excl_dias.{d}" for d in ("lunes", "viernes", "domingo")} <= claves
    dia = _params(g, "excl_dias")["lunes"]
    assert isinstance(dia, ParamOpcion) and dia.candidatos == ["operar", "excluir"]
    # Horas: un filtro horario nuevo con desde y hasta optimizables.
    assert {"excl_horas.desde_hora", "excl_horas.hasta_hora"} <= claves
    # Lados: la dirección de cada orden a mercado, entre largo y corto.
    lado = _params(g, "entrada_largo")["direccion"]
    assert isinstance(lado, ParamOpcion) and lado.candidatos == ["largo", "corto"]
    # El grafo por defecto no excluye nada: es la misma estrategia.
    assert esp.valores(esp.actual)["excl_dias.lunes"] == "operar"
    # Cada orden filtra su señal con los dos filtros.
    orden = next(n for n in g.nodos if n.id == "entrada_largo")
    assert orden.entradas["senal"] == "excl_y_entrada_largo.senal"
    # Solo se optimizan los días con barras.
    laborables = Espacio.desde_grafo(con_exclusiones(base, {"dias"}, ("lunes", "martes")))
    assert {d.clave for d in laborables.dims} >= {"excl_dias.lunes", "excl_dias.martes"}
    assert "excl_dias.sabado" not in {d.clave for d in laborables.dims}
    # Sin exclusiones, el grafo no cambia.
    assert con_exclusiones(base, set()) == base
    with pytest.raises(ValueError, match="exclusión"):
        con_exclusiones(base, {"meses"})
