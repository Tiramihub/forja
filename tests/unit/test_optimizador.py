"""Optimizador con detección de meseta (§8, plan de la Fase 2 §2).

El núcleo del optimizador no sabe de backtests: recibe una función que puntúa lotes de
combinaciones. Aquí se prueba con funciones analíticas de respuesta conocida.
"""

from typing import Any

import numpy as np
import pytest

from core.graph.migrar import cargar
from core.optimize.espacio import Espacio
from core.optimize.meseta import clasificar, en_el_borde, fuera_del_rango, vecinos
from core.optimize.metodos import genetica, rejilla, sobol
from core.optimize.objetivo import Objetivo
from core.optimize.optimizador import ConfigOptimizacion, Evaluado, optimizar
from core.optimize.top import top_diverso


def grafo(**params: Any) -> Any:
    """Cruce de dos EMA con stop: periodos y distancia optimizables, más la dirección."""
    p = {
        "rapida": {"valor": 10, "min": 5, "max": 30, "paso": 5, "optimizable": True},
        "lenta": {"valor": 100, "min": 50, "max": 200, "paso": 50, "optimizable": True},
        "stop": {"valor": 1.5, "min": 0.5, "max": 2.5, "paso": 0.5, "optimizable": True},
        "direccion": {"valor": "largo"},
    } | params
    return cargar(
        {
            "schema_version": "1.1",
            "id": "opt",
            "nombre": "opt",
            "timeframe": "H1",
            "nodos": [
                {"id": "r", "tipo": "indicador.ema", "entradas": {"serie": "precio.close"},
                 "params": {"periodo": p["rapida"]}},
                {"id": "l", "tipo": "indicador.ema", "entradas": {"serie": "precio.close"},
                 "params": {"periodo": p["lenta"]}},
                {"id": "x", "tipo": "logica.cruza_arriba", "entradas": {"a": "r", "b": "l"}},
                {"id": "e", "tipo": "orden.mercado", "entradas": {"senal": "x"},
                 "params": {"direccion": p["direccion"]}},
                {"id": "k", "tipo": "riesgo.lote_fijo", "entradas": {"orden": "e"}},
                {"id": "s", "tipo": "salida.stop_fijo", "entradas": {"orden": "e"},
                 "params": {"distancia": p["stop"]}},
            ],
        }
    )  # fmt: skip


# --- espacio ----------------------------------------------------------------------


def test_espacio_desde_el_grafo() -> None:
    lado = {"valor": "largo", "optimizable": True, "candidatos": ["largo", "corto"]}
    e = Espacio.desde_grafo(grafo(direccion=lado))
    assert [d.clave for d in e.dims] == ["e.direccion", "l.periodo", "r.periodo", "s.distancia"]
    assert e.dims[1].valores == (50, 100, 150, 200)
    assert e.dims[3].valores == (0.5, 1.0, 1.5, 2.0, 2.5)
    assert e.dims[0].valores == ("largo", "corto")
    assert e.tamano == 2 * 4 * 6 * 5
    assert e.actual == (0, 1, 1, 2)
    # Los enteros siguen siendo enteros; el grafo aplicado es válido y está en la rejilla.
    g = e.aplicar(grafo(direccion=lado), (1, 3, 5, 0))
    assert e.valores((1, 3, 5, 0)) == {
        "e.direccion": "corto", "l.periodo": 200, "r.periodo": 30, "s.distancia": 0.5
    }  # fmt: skip
    params = {(n.id, k): p.valor for n in g.nodos for k, p in n.params.items()}
    assert params[("l", "periodo")] == 200 and isinstance(params[("l", "periodo")], int)
    assert params[("e", "direccion")] == "corto"
    with pytest.raises(ValueError):
        e.aplicar(grafo(), (0, 0, 0, 9))


def test_rejilla_exacta_con_pasos_decimales() -> None:
    g = grafo(stop={"valor": 0.1, "min": 0.1, "max": 0.7, "paso": 0.1, "optimizable": True})
    vals = Espacio.desde_grafo(g).dims[2].valores
    assert vals == (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7)  # sin 0.30000000000000004


def test_sin_parametros_optimizables() -> None:
    fijo = {"valor": 10}
    e = Espacio.desde_grafo(grafo(rapida=fijo, lenta={"valor": 100}, stop={"valor": 1.5}))
    assert e.tamano == 1 and e.dims == ()


# --- métodos ----------------------------------------------------------------------


def test_rejilla_completa_y_sobol_determinista() -> None:
    e = Espacio.desde_grafo(grafo())
    todos = list(rejilla(e))
    assert len(todos) == e.tamano == len(set(todos))
    a, b = sobol(e, 40, semilla=3), sobol(e, 40, semilla=3)
    assert a == b and len(a) == 40 == len(set(a))
    assert sobol(e, 40, semilla=4) != a
    assert all(0 <= i < len(d.valores) for x in a for i, d in zip(x, e.dims, strict=True))
    # Pedir más que el espacio da el espacio entero.
    assert set(sobol(e, 10_000, semilla=0)) == set(todos)


def pico(e: Espacio, centro: tuple[int, ...]) -> Any:
    """Función con un único máximo en `centro` (en índices de la rejilla)."""

    def f(lote: list[tuple[int, ...]]) -> list[float]:
        return [-float(np.sum((np.array(x) - np.array(centro)) ** 2)) for x in lote]

    return f


def test_genetica_encuentra_el_maximo_y_respeta_el_presupuesto() -> None:
    e = Espacio.desde_grafo(grafo())
    llamadas: list[int] = []
    f = pico(e, (2, 4, 3))

    def contar(lote: list[tuple[int, ...]]) -> list[float]:
        llamadas.append(len(lote))
        return f(lote)

    vistos = genetica(e, contar, presupuesto=60, semilla=1)
    assert sum(llamadas) == len(vistos) <= 60  # nunca evalúa dos veces lo mismo
    assert max(vistos, key=lambda x: vistos[x]) == (2, 4, 3)
    assert genetica(e, f, presupuesto=60, semilla=1) == vistos  # determinista


# --- objetivo ---------------------------------------------------------------------


def metricas(sharpe: float, n: int = 200, dd: float = 10.0, pf: float = 1.5) -> dict[str, Any]:
    return {
        "operaciones": {"numero": n},
        "ratios": {"sharpe": sharpe, "profit_factor": pf, "sqn": 2.0, "calmar": 1.2},
        "riesgo": {"max_dd_pct": dd},
        "rentabilidad": {"beneficio_neto": 100.0 * sharpe},
    }


def test_objetivo_y_restricciones() -> None:
    o = Objetivo(metrica="sharpe", min_operaciones=100, max_dd_pct=30.0, min_pf=1.2)
    assert o.puntuar(metricas(1.5)) == 1.5
    assert o.puntuar(metricas(1.5, n=50)) == 0.0
    assert o.puntuar(metricas(1.5, dd=40.0)) == 0.0
    assert o.puntuar(metricas(1.5, pf=1.1)) == 0.0
    assert o.puntuar(metricas(-0.5)) == -0.5
    assert Objetivo(metrica="sqn").puntuar(metricas(1.0)) == 2.0
    assert Objetivo(metrica="retorno_dd").puntuar(metricas(1.0)) == 1.2
    # Compuesto: Sharpe penalizado por pocas operaciones y por el drawdown.
    c = Objetivo(metrica="compuesto", min_operaciones=0)
    assert c.puntuar(metricas(1.0, n=50, dd=20.0)) == pytest.approx(1.0 * 0.5 * 0.8)
    assert Objetivo(metrica="sharpe").puntuar(metricas(1.0) | {"ratios": {"sharpe": None}}) == 0


# --- meseta y Top 5 ---------------------------------------------------------------


def test_vecinos() -> None:
    lado = {"valor": "largo", "optimizable": True, "candidatos": ["largo", "corto"]}
    e = Espacio.desde_grafo(grafo(direccion=lado))
    rng = np.random.Generator(np.random.PCG64(0))
    v = vecinos(e, (0, 1, 1, 2), rng, aleatorios=50)
    assert (0, 1, 1, 2) not in v and len(v) == len(set(v))
    # ±1 y ±2 en cada parámetro numérico (dentro de la rejilla) y el otro lado.
    for x in [(1, 1, 1, 2), (0, 0, 1, 2), (0, 2, 1, 2), (0, 3, 1, 2), (0, 1, 3, 2), (0, 1, 1, 4)]:
        assert x in v
    assert (0, -1, 1, 2) not in v
    assert vecinos(e, (0, 1, 1, 2), np.random.Generator(np.random.PCG64(0)), 50) == v


@pytest.mark.parametrize(
    ("vecinos_", "clase"),
    [
        ([0.9, 1.0, 0.95, 1.1, 0.85], "meseta"),  # mediana ≥ 80 % y todos rentables
        ([0.9, 1.0, 0.95, -0.1, 0.85], "ladera"),  # mediana alta, solo 80 % rentables
        ([0.3, 0.2, 0.25, 0.4, 0.1], "ladera"),  # todos rentables, mediana baja
        ([0.3, -0.2, 0.25, -0.4, 0.1], "pico"),
    ],
)
def test_clasificar_meseta(vecinos_: list[float], clase: str) -> None:
    v = np.array(vecinos_)
    m = clasificar(1.0, v, v > 0)
    assert m.clase == clase
    assert m.p10 == pytest.approx(np.percentile(v, 10))
    assert m.mediana == pytest.approx(np.median(v))
    # Un candidato que no gana nada nunca es meseta.
    assert clasificar(0.0, v, v > 0).clase == "pico"


def test_top_diverso() -> None:
    """Mismo grupo si, en cada parámetro, están a ±2 pasos (la vecindad de la meseta) o a
    menos del 10 % del rango, lo que sea mayor."""
    e = Espacio.desde_grafo(grafo())  # l: 4 valores, r: 6, s: 5
    cand = [
        ((2, 2, 2), 3.0),
        ((2, 2, 3), 2.95),  # a un paso de la primera: su grupo
        ((2, 5, 0), 2.5),  # a 3 pasos en r: otro grupo
        ((3, 5, 1), 2.0),  # junto a la anterior
        ((0, 5, 4), 1.0),  # lejos de las dos
        ((2, 2, 2), 0.0),  # repetida: cuenta la mejor
    ]
    assert top_diverso(e, cand, k=5) == [(2, 2, 2), (2, 5, 0), (0, 5, 4)]
    assert top_diverso(e, cand, k=2) == [(2, 2, 2), (2, 5, 0)]
    lado = {"valor": "largo", "optimizable": True, "candidatos": ["largo", "corto"]}
    e2 = Espacio.desde_grafo(grafo(direccion=lado))
    # Otro lado es otro grupo, aunque el resto coincida.
    assert top_diverso(e2, [((0, 1, 1, 1), 2.0), ((1, 1, 1, 1), 1.0)], k=5) == [
        (0, 1, 1, 1),
        (1, 1, 1, 1),
    ]


# --- optimizar --------------------------------------------------------------------


def evaluador_analitico(e: Espacio, f: Any) -> Any:
    def evaluar(lote: list[tuple[int, ...]]) -> list[Evaluado]:
        return [
            Evaluado(idx=x, valores=e.valores(x), puntuacion=p, rentable=p > 0, metricas={})
            for x, p in zip(lote, f(lote), strict=True)
        ]

    return evaluar


def test_optimizar_prefiere_la_meseta_al_pico() -> None:
    """Un pico alto y aislado frente a una meseta algo más baja: gana la meseta."""
    e = Espacio.desde_grafo(grafo())

    def f(lote: list[tuple[int, ...]]) -> list[float]:
        out = []
        for x in lote:
            if x == (3, 5, 4):
                out.append(5.0)  # pico aislado
            else:
                # Meseta ancha alrededor de (1, 2, 2), un poco más alta en el centro.
                d = np.abs(np.array(x) - np.array((1, 2, 2))).max()
                out.append(2.0 - 0.01 * d if d <= 2 else -1.0)
        return out

    cfg = ConfigOptimizacion(metodo="rejilla")
    r = optimizar(e, evaluador_analitico(e, f), cfg, semilla=0)
    assert r.evaluadas == e.tamano
    assert r.top[0].idx != (3, 5, 4)
    assert r.top[0].meseta.clase == "meseta"
    pico_ = next(c for c in r.candidatos if c.idx == (3, 5, 4))
    assert pico_.meseta.clase == "pico"
    assert r.top == optimizar(e, evaluador_analitico(e, f), cfg, semilla=0).top


def test_fuera_del_rango() -> None:
    e = Espacio.desde_grafo(grafo())  # l: 4 valores, r: 6, s: 5
    assert fuera_del_rango(e, (0, 0, 0)) == 6  # −1 y −2 de cada parámetro
    assert fuera_del_rango(e, (1, 2, 2)) == 1  # solo el −2 de l
    assert fuera_del_rango(e, (3, 5, 4)) == 6
    assert en_el_borde(e, (1, 2, 2)) == []
    assert en_el_borde(e, (0, 2, 4)) == ["l.periodo", "s.distancia"]


def test_el_borde_no_gana_por_tener_menos_vecinos() -> None:
    """El óptimo dentro y una caída suave hacia el borde (la ventaja plantada de 4 barras con
    salidas de 2 a 6): el borde solo ve vecinos buenos, pero los que no existen cuentan como
    malos (ADR-0026), y la elegida no es el borde."""
    e = Espacio.desde_grafo(grafo())
    curva = [0.5, 1.0, 3.6, 3.4, 3.2, 3.1]  # por el índice de r

    def f(lote: list[tuple[int, ...]]) -> list[float]:
        return [curva[x[1]] for x in lote]

    r = optimizar(e, evaluador_analitico(e, f), ConfigOptimizacion(metodo="rejilla"), semilla=0)
    assert r.top[0].idx[1] in (2, 3)


def test_optimizar_respeta_el_presupuesto_y_el_metodo() -> None:
    e = Espacio.desde_grafo(grafo())
    f = pico(e, (2, 4, 3))
    cfg = ConfigOptimizacion(metodo="sobol", presupuesto=30, finalistas=3)
    r = optimizar(e, evaluador_analitico(e, f), cfg, semilla=0)
    # Las de la meseta (vecinos de los finalistas) se cuentan aparte del presupuesto.
    assert r.evaluadas_busqueda == 30
    assert r.evaluadas >= 30
    with pytest.raises(ValueError, match="rejilla"):
        optimizar(e, evaluador_analitico(e, f), ConfigOptimizacion(presupuesto=10), semilla=0)
