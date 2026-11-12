"""Lookahead de todos los nodos de series y del motor (§14): con los datos cortados en t,
todo lo calculado hasta t sale idéntico, bit a bit.

Se prueba en M15 sobre base M15 y en H1 sobre base M15, para cubrir la alineación de los
timeframes superiores y de los días del bróker.
"""

from datetime import UTC, datetime
from typing import Any

import numpy as np
import pyarrow as pa
import pytest

from core.data.ficha import fichas_ejemplo
from core.engine.compilar import _params
from core.engine.mercado import Mercado, construir
from core.engine.motor import Config, ejecutar
from core.engine.series import EVALUADORES
from core.graph.catalogo import CATALOGO
from core.graph.esquema import Nodo, ParamNumerico, ParamOpcion
from core.graph.migrar import cargar
from core.graph.tipos import TipoPuerto

M15 = 15 * 60 * 10**9
T0 = int(datetime(2024, 1, 8, tzinfo=UTC).timestamp()) * 10**9
N = 96 * 12  # 12 días de M15


def _tabla(n: int = N) -> pa.Table:
    rng = np.random.Generator(np.random.PCG64(1234))
    c = 2000 + np.cumsum(rng.normal(0, 1.5, n))
    o = np.r_[c[0], c[:-1]]
    r = np.abs(rng.normal(0, 1.0, n))
    h, lo = np.maximum(o, c) + r, np.minimum(o, c) - r
    sp = 0.2 + np.abs(rng.normal(0, 0.05, n))
    return pa.table(
        {
            "ts": T0 + np.arange(n) * M15,
            "open": o,
            "high": h,
            "low": lo,
            "close": c,
            "ask_open": o + sp,
            "ask_high": h + sp,
            "ask_low": lo + sp,
            "ask_close": c + sp,
            "tick_volume": np.ones(n),
        }
    )


TABLA = _tabla()
FICHA = fichas_ejemplo()["XAUUSD"]


def _mercado(tf: str, base: pa.Table = TABLA) -> Mercado:
    return construir(base, "M15", tf, FICHA)


def _params_por_defecto(tipo: str) -> dict[str, Any]:
    t = CATALOGO.obtener(tipo)
    params: dict[str, ParamNumerico | ParamOpcion] = {}
    for nombre, e in t.params.items():
        if e.por_defecto is not None:
            v = e.por_defecto
        elif e.tipo == "opcion":
            v = (e.opciones or ("",))[0]
        else:
            v = 5 if e.tipo == "int" else 1.0
        params[nombre] = ParamOpcion(valor=v) if isinstance(v, str) else ParamNumerico(valor=v)
    if tipo == "datos.otro_timeframe":
        params["timeframe"] = ParamOpcion(valor="H4")
    if tipo == "filtro.dia_semana":  # con todo "operar" la señal sería trivial
        params["martes"] = params["viernes"] = ParamOpcion(valor="excluir")
    if t.categoria == "ia":
        # Revisión del cierre de la 5b: con las ventanas por defecto (miles de barras) los nodos
        # de IA no daban nada sobre estos datos y la prueba no probaba. Ventanas pequeñas.
        pequenos = {
            "horizonte": 3, "ventana": 120, "reentreno": 40, "secuencia": 6, "epocas": 2,
            "memoria": 8, "episodios": 3, "arboles": 4, "modelos": 3, "votos": 2,
        }  # fmt: skip
        for k, v in pequenos.items():
            if k in params:
                params[k] = ParamNumerico(valor=v)
    return _params(Nodo(id="x", tipo=tipo, params=params))


def _entradas(tipo: str, m: Mercado) -> dict[str, np.ndarray]:
    t = CATALOGO.obtener(tipo)
    c = m.barra.c
    e: dict[str, np.ndarray] = {}
    todas = {**t.entradas, **(t.entradas_opcionales if t.categoria == "ia" else {})}
    for nombre, puerto in todas.items():
        if puerto in (TipoPuerto.SENAL, TipoPuerto.EVENTO):
            e[nombre] = c > np.r_[c[0], c[:-1]]
        elif nombre == "b":
            e[nombre] = np.r_[c[0], c[:-1]]
        elif nombre in ("x2", "x3", "x4"):  # rasgos distintos: la diferencia y su retraso
            k = int(nombre[1])
            e[nombre] = np.r_[np.zeros(k), np.diff(c)[: len(c) - k]] if len(c) > k else c * 0.0
        else:
            e[nombre] = c
    return e


# Los que con sus valores por defecto no llegan a dar nada con estos datos: unos a su medida.
A_MEDIDA = {
    "ia.pattern_scalp": {"memoria": 100, "patron": 8, "vecinos": 10, "horizonte": 3},
    "filtro.calendario": {"barra": "siguiente", "campo": "hora", "desde": 9, "hasta": 16},
}
SERIES = sorted(t for t in EVALUADORES if not t.startswith("fuente."))
FUENTES = sorted(t for t in EVALUADORES if t.startswith("fuente."))


@pytest.mark.parametrize("tf", ["M15", "H1"])
@pytest.mark.parametrize("tipo", SERIES + FUENTES)
def test_lookahead_nodo(tipo: str, tf: str) -> None:
    completo_m = _mercado(tf)
    params = _params_por_defecto(tipo) if not tipo.startswith("fuente.") else {}
    params |= A_MEDIDA.get(tipo, {})
    completo = EVALUADORES[tipo](completo_m, _entradas(tipo, completo_m), params)
    for corte_barra in (40, 200, completo_m.barra.n - 3):
        k = int(completo_m.i1[corte_barra])  # base (sin fin de semana) hasta esa barra
        m = _mercado(tf, completo_m.agregado.base.slice(0, k))
        assert m.barra.n == corte_barra + 1
        cortado = EVALUADORES[tipo](m, _entradas(tipo, m), params)
        # (El régimen del Smart Router no sale del calentamiento en H1 con estos datos.)
        if (
            tipo.startswith("ia.")
            and corte_barra == completo_m.barra.n - 3
            and not (tipo == "ia.smart_router" and tf == "H1")
        ):
            # Que no sea trivial: el nodo da algo en las barras comparadas.
            assert any(
                np.isfinite(np.asarray(v, np.float64)).any()
                and np.nanmax(np.abs(np.asarray(v, np.float64))) > 0
                for v in cortado.values()
            ), tipo
        for puerto, v in cortado.items():
            np.testing.assert_array_equal(
                v, completo[puerto][: corte_barra + 1], err_msg=f"{tipo}.{puerto} en {tf}"
            )


def test_todos_los_nodos_de_series_tienen_evaluador() -> None:
    for tipo in CATALOGO.tipos():
        t = CATALOGO.obtener(tipo)
        if t.categoria not in ("orden", "salida", "riesgo", "gestion", "guardian"):
            assert tipo in EVALUADORES, tipo


def _grafo_motor(*extra: dict[str, Any]) -> Any:
    g = _definicion_motor()
    g["nodos"] += list(extra)
    return cargar(g)


def _definicion_motor() -> dict[str, Any]:
    return (
        {
            "schema_version": "1.0",
            "id": "lookahead",
            "nombre": "lookahead",
            "timeframe": "H1",
            "nodos": [
                {"id": "rapida", "tipo": "indicador.ema", "entradas": {"serie": "precio.close"},
                 "params": {"periodo": {"valor": 5}}},
                {"id": "lenta", "tipo": "indicador.ema", "entradas": {"serie": "precio.close"},
                 "params": {"periodo": {"valor": 20}}},
                {"id": "cruce", "tipo": "logica.cruza_arriba",
                 "entradas": {"a": "rapida", "b": "lenta"}},
                {"id": "entrada", "tipo": "orden.mercado", "entradas": {"senal": "cruce"}},
                {"id": "stop", "tipo": "salida.trailing_atr", "entradas": {"orden": "entrada"},
                 "params": {"multiplo": {"valor": 2.0}}},
                {"id": "objetivo", "tipo": "salida.objetivo_r", "entradas": {"orden": "entrada"},
                 "params": {"multiplo": {"valor": 2.0}}},
                {"id": "riesgo", "tipo": "riesgo.porcentaje", "entradas": {"orden": "entrada"},
                 "params": {"riesgo_pct": {"valor": 1.0}}},
            ],
        }
    )  # fmt: skip


def test_lookahead_motor() -> None:
    g = _grafo_motor()
    largo = _tabla(96 * 60)
    completo_m = _mercado("H1", largo)
    completo = ejecutar(g, completo_m, Config())
    ops = completo.operaciones
    assert ops.num_rows >= 10
    base = completo_m.agregado.base
    for corte in (base.num_rows // 3, base.num_rows // 2, 2 * base.num_rows // 3):
        cortado = ejecutar(g, _mercado("H1", base.slice(0, corte)), Config())
        # Las operaciones cerradas antes del final del corte son las mismas.
        fin = cortado.operaciones.column("k_salida").to_numpy() < corte - 1
        a = cortado.operaciones.filter(pa.array(fin))
        b = ops.filter(pa.array(ops.column("k_salida").to_numpy() < corte - 1))
        assert a.equals(b)  # también el régimen al entrar
        n = len(cortado.equity) - 1
        np.testing.assert_array_equal(cortado.equity[:n], completo.equity[:n])


GUARDIANES = {
    # La pérdida del día sobre el inicio del día, muy justa: salta a menudo en estos datos.
    "guardian.prop_firm": {"perdida_diaria_pct": {"valor": 0.4},
                           "diaria_sobre": {"valor": "inicio_dia"},
                           "perdida_total_pct": {"valor": 0.0}, "objetivo_pct": {"valor": 0.0}},
    "guardian.kill_switch": {"umbral_1": {"valor": 1.0}, "accion_1": {"valor": "riesgo_mitad"},
                             "umbral_2": {"valor": 2.0}, "accion_2": {"valor": "cerrar_todo"},
                             "umbral_3": {"valor": 0.0}, "accion_3": {"valor": "ninguna"},
                             "umbral_4": {"valor": 0.0}, "accion_4": {"valor": "ninguna"}},
}  # fmt: skip


@pytest.mark.parametrize("tipo", sorted(GUARDIANES))
def test_lookahead_guardianes_de_cuenta(tipo: str) -> None:
    """La prop firm y el kill switch miran la equity de cada barra base al abrirla: con los datos
    cortados, lo anterior al corte no cambia (revisión del cierre de la fase 6a)."""
    guardia = {"id": "guardia", "tipo": tipo, "entradas": {"orden": "entrada"}}
    g = _grafo_motor(guardia | {"params": GUARDIANES[tipo]})
    largo = _tabla(96 * 60)
    completo_m = _mercado("H1", largo)
    completo = ejecutar(g, completo_m, Config())
    sin = ejecutar(_grafo_motor(), completo_m, Config())
    assert not np.array_equal(completo.equity, sin.equity)  # el guardián actúa
    ops = completo.operaciones
    base = completo_m.agregado.base
    for corte in (base.num_rows // 3, base.num_rows // 2, 2 * base.num_rows // 3):
        cortado = ejecutar(g, _mercado("H1", base.slice(0, corte)), Config())
        fin = cortado.operaciones.column("k_salida").to_numpy() < corte - 1
        a = cortado.operaciones.filter(pa.array(fin))
        b = ops.filter(pa.array(ops.column("k_salida").to_numpy() < corte - 1))
        assert a.equals(b)
        n = len(cortado.equity) - 1
        np.testing.assert_array_equal(cortado.equity[:n], completo.equity[:n])


@pytest.mark.parametrize("congelado", [False, True])
def test_lookahead_hmm(congelado: bool) -> None:
    """El HMM con datos suficientes para entrenar (con los de por defecto no llega al mínimo):
    en ventana creciente y congelado, lo anterior al corte no cambia (plan de la fase 7, §2)."""
    from core.regime import hmm

    params = _params_por_defecto("filtro.regimen_hmm") | {
        "minimo": 300, "reentreno": 150, "memoria": 60, "estados": 2,
    }  # fmt: skip
    base = _tabla(96 * 40)
    completo_m = _mercado("M15", base)
    if congelado:
        params["modelo"] = hmm.entrenar(hmm.rasgos(completo_m.barra.c, params["ventana"]), 2)
        params["congelado_siempre"] = True
    completo = EVALUADORES["filtro.regimen_hmm"](completo_m, {}, params)
    assert np.isfinite(completo["estado"]).sum() > 1000
    for corte_barra in (500, 1700, completo_m.barra.n - 3):
        k = int(completo_m.i1[corte_barra])
        m = _mercado("M15", completo_m.agregado.base.slice(0, k))
        cortado = EVALUADORES["filtro.regimen_hmm"](m, {}, params)
        for puerto, v in cortado.items():
            np.testing.assert_array_equal(v, completo[puerto][: corte_barra + 1], err_msg=puerto)
