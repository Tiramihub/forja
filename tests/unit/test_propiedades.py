"""Propiedades del motor con Hypothesis (§14) y determinismo bit a bit (principio 4).

- Más comisión o más swap nunca aumentan el beneficio (con el mismo tamaño, las operaciones
  son las mismas). El spread no entra: con más spread el stop cambia de sitio y otra secuencia
  de precios puede salir mejor, legítimamente.
- La suma de las operaciones iguala la curva de capital.
- Invertir la señal (largo por corto, sin costes ni stops) invierte las operaciones.
"""

from typing import Any

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from core.engine.mercado import construir
from core.engine.motor import Config, ejecutar
from core.graph.migrar import cargar
from tests.unit.test_motor import barras, ficha

SIN_SLIP = Config(slippage_valor=0.0)


def _camino(semilla: int, n: int) -> list[tuple[float, float, float, float]]:
    rng = np.random.Generator(np.random.PCG64(semilla))
    c = 100 + np.cumsum(rng.normal(0, 0.4, n))
    o = np.r_[100.0, c[:-1]]
    r = np.abs(rng.normal(0, 0.2, n))
    return [
        (float(a), float(max(a, b) + x), float(min(a, b) - x), float(b))
        for a, b, x in zip(o, c, r, strict=True)
    ]


def _grafo(direccion: str, barras_tiempo: int, con_stop: bool) -> Any:
    nodos: list[dict[str, Any]] = [
        {"id": "rapida", "tipo": "indicador.ema", "entradas": {"serie": "precio.close"},
         "params": {"periodo": {"valor": 3}}},
        {"id": "lenta", "tipo": "indicador.ema", "entradas": {"serie": "precio.close"},
         "params": {"periodo": {"valor": 8}}},
        {"id": "cruce", "tipo": "logica.cruza_arriba", "entradas": {"a": "rapida", "b": "lenta"}},
        {"id": "entrada", "tipo": "orden.mercado", "entradas": {"senal": "cruce"},
         "params": {"direccion": {"valor": direccion}}},
        {"id": "salida_tiempo", "tipo": "salida.tiempo", "entradas": {"orden": "entrada"},
         "params": {"modo": {"valor": "barras"}, "barras": {"valor": barras_tiempo}}},
        {"id": "riesgo", "tipo": "riesgo.lote_fijo", "entradas": {"orden": "entrada"},
         "params": {"lotes": {"valor": 1.0}}},
    ]  # fmt: skip
    if con_stop:
        nodos.append(
            {"id": "stop", "tipo": "salida.stop_fijo", "entradas": {"orden": "entrada"},
             "params": {"distancia": {"valor": 0.8}, "unidad": {"valor": "precio"}}}
        )  # fmt: skip
    datos = {
        "schema_version": "1.0",
        "id": "propiedad",
        "nombre": "propiedad",
        "timeframe": "M15",
        "nodos": nodos,
        "excepcion_sin_stop": None if con_stop else "Prueba de propiedades: salida por tiempo.",
    }
    return cargar(datos)


@settings(max_examples=25, deadline=None)
@given(semilla=st.integers(0, 10_000), com=st.floats(0.0, 20.0), swap=st.floats(-10.0, 0.0))
def test_mas_costes_nunca_aumentan_el_beneficio(semilla: int, com: float, swap: float) -> None:
    filas = _camino(semilla, 300)
    g = _grafo("largo", 30, con_stop=True)
    barato = construir(barras(filas), "M15", "M15", ficha())
    caro = construir(
        barras(filas), "M15", "M15",
        ficha(comision_modo="por_lote_ida_vuelta", comision=com, swap_largo=swap),
    )  # fmt: skip
    a = ejecutar(g, barato, SIN_SLIP)
    b = ejecutar(g, caro, SIN_SLIP)
    assert b.equity[-1] <= a.equity[-1] + 1e-9


@settings(max_examples=25, deadline=None)
@given(semilla=st.integers(0, 10_000))
def test_suma_de_operaciones_iguala_la_curva(semilla: int) -> None:
    filas = _camino(semilla, 300)
    r = ejecutar(
        _grafo("largo", 20, con_stop=True), construir(barras(filas), "M15", "M15", ficha())
    )
    assert np.isclose(r.equity[-1], 10_000 + r.operaciones.column("neto").to_numpy().sum())


@settings(max_examples=25, deadline=None)
@given(semilla=st.integers(0, 10_000), n=st.integers(2, 40))
def test_invertir_la_senal_invierte_las_operaciones(semilla: int, n: int) -> None:
    filas = _camino(semilla, 300)
    m = construir(barras(filas, spread=0.0), "M15", "M15", ficha())
    largo = ejecutar(_grafo("largo", n, con_stop=False), m, Config(sin_costes=True))
    corto = ejecutar(_grafo("corto", n, con_stop=False), m, Config(sin_costes=True))
    a, b = largo.operaciones, corto.operaciones
    assert a.num_rows == b.num_rows
    for col in ("k_entrada", "k_salida", "precio_entrada", "precio_salida"):
        np.testing.assert_array_equal(a.column(col).to_numpy(), b.column(col).to_numpy())
    np.testing.assert_allclose(a.column("bruto").to_numpy(), -b.column("bruto").to_numpy())


def test_determinismo_bit_a_bit() -> None:
    filas = _camino(42, 2000)
    m = construir(
        barras(filas), "M15", "M15", ficha(comision_modo="pct_nominal_ida_vuelta", comision=0.01)
    )
    c = Config(slippage="aleatorio", slippage_valor=5.0, semilla=86)
    a = ejecutar(_grafo("largo", 15, con_stop=True), m, c)
    b = ejecutar(_grafo("largo", 15, con_stop=True), m, c)
    assert a.operaciones.equals(b.operaciones)
    assert a.equity.tobytes() == b.equity.tobytes()
    assert a.eventos.equals(b.eventos)
