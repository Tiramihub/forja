"""Quant Lab (plan de la fase 5, §4): retorno futuro junto a la tasa base, permutación,
veredictos. Series sintéticas en H1 sobre base M15."""

from datetime import UTC, datetime

import numpy as np
import pyarrow as pa
import pytest

from core.data.ficha import fichas_ejemplo
from core.engine.mercado import Mercado, construir
from core.indicators.volatilidad import atr
from core.quantlab import _base_por_hora, estudiar, permutacion, retornos

M15 = 15 * 60 * 10**9
T0 = int(datetime(2020, 1, 6, tzinfo=UTC).timestamp()) * 10**9


def mercado(cierres: np.ndarray, ruido: float = 0.2) -> Mercado:
    """Barras M15 con esos cierres (cuatro por hora), agrupadas en H1."""
    c = np.repeat(np.asarray(cierres, float), 4)
    n = len(c)
    # Solo de lunes a viernes: el fin de semana no tiene barras.
    horas = np.arange(len(cierres))
    dia = horas // 24
    dia_real = dia + 2 * (dia // 5)
    ts_h = T0 + (dia_real * 24 + horas % 24) * 4 * M15
    ts = (ts_h[:, None] + np.arange(4)[None, :] * M15).ravel()
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) + ruido
    lo = np.minimum(o, c) - ruido
    t = pa.table({
        "ts": ts, "open": o, "high": h, "low": lo, "close": c,
        "ask_open": o + 0.1, "ask_high": h + 0.1, "ask_low": lo + 0.1, "ask_close": c + 0.1,
        "tick_volume": np.ones(n),
    })  # fmt: skip
    m = construir(t, "M15", "H1", fichas_ejemplo()["BTCUSDT"])  # cotiza todos los días
    assert m.barra.n == len(cierres)
    return m


def _atr(m: Mercado) -> np.ndarray:
    return atr(m.barra.h, m.barra.lo, m.barra.c, 14)


def test_retorno_desde_la_apertura_siguiente() -> None:
    m = mercado(np.array([100.0, 101.0, 103.0, 102.0, 106.0]))
    b = m.barra
    r = retornos(m, 2, 1)
    # En t = 0: entra en la apertura de la barra 1 y sale al cierre de la 2.
    assert r[0] == pytest.approx((b.c[2] - b.o[1]) / b.o[1])
    assert np.isnan(r[-1]) and np.isnan(r[-2])
    assert retornos(m, 2, -1)[0] == pytest.approx(-r[0])


def test_la_tasa_base_es_la_de_la_misma_hora() -> None:
    """Si la «señal» son todas las barras de una hora, su ventaja sobre la base es 0."""
    rng = np.random.default_rng(1)
    m = mercado(2000 + np.cumsum(rng.normal(0, 1, 24 * 200)))
    r = retornos(m, 5, 1)
    hora = (np.asarray(m.barra.hora_broker) // 60).astype(int)
    sel = hora == 10
    base, _ = _base_por_hora(r, hora, sel)
    assert base == pytest.approx(np.nanmean(r[sel]))


def test_una_señal_al_azar_en_un_mercado_que_sube_no_tiene_ventaja() -> None:
    """El ejemplo de la spec: un activo que sube casi siempre da mucho «acierto» a cualquier
    compra. Frente a la tasa base, no es nada."""
    rng = np.random.default_rng(2)
    m = mercado(1000 + np.cumsum(rng.normal(0.4, 1.0, 24 * 300)))
    senal = rng.random(m.barra.n) < 0.05
    e = estudiar(m, senal, direccion=1, atr=_atr(m), regimen=None, coste=0.0001, n_variantes=1,
                 n_perm=300, semilla=0)  # fmt: skip
    h20 = next(x for x in e.horizontes if x.barras == 20)
    assert h20.senal.acierto > 0.9 and h20.base_acierto > 0.9
    assert abs(h20.ventaja_acierto) < 0.05
    assert e.veredicto == "sin_ventaja"


def test_una_ventaja_plantada_se_detecta() -> None:
    """Tras cada señal el precio sube 3 durante las 5 barras siguientes."""
    rng = np.random.default_rng(3)
    pasos = rng.normal(0, 1.0, 24 * 300)
    senal = np.zeros(len(pasos), bool)
    senal[50:-30:37] = True
    for t in np.flatnonzero(senal):
        pasos[t + 2 : t + 7] += 0.6
    m = mercado(2000 + np.cumsum(pasos))
    e = estudiar(m, senal[: m.barra.n], direccion=1, atr=_atr(m), regimen=None, coste=0.00001,
                 n_variantes=3, n_perm=300, semilla=0)  # fmt: skip
    assert e.principal in (5, 10, 20)
    assert e.p_corregido < 0.05
    assert e.veredicto in ("real", "fina", "fragil")
    assert e.edge_score > 0
    assert e.salidas is not None and e.salidas.objetivo_atr > 0


def test_la_permutacion_es_determinista() -> None:
    rng = np.random.default_rng(4)
    m = mercado(2000 + np.cumsum(rng.normal(0, 1, 24 * 100)))
    r = retornos(m, 5, 1)
    hora = (np.asarray(m.barra.hora_broker) // 60).astype(int)
    sel = rng.random(m.barra.n) < 0.1
    assert permutacion(r, hora, sel, 200, 7) == permutacion(r, hora, sel, 200, 7)


def test_corregir_por_mas_variantes_sube_el_valor_p() -> None:
    rng = np.random.default_rng(5)
    m = mercado(2000 + np.cumsum(rng.normal(0, 1, 24 * 150)))
    senal = rng.random(m.barra.n) < 0.05
    kw = {"direccion": 1, "atr": _atr(m), "regimen": None, "coste": 0.0, "n_perm": 200}
    pocas = estudiar(m, senal, n_variantes=1, **kw)  # type: ignore[arg-type]
    muchas = estudiar(m, senal, n_variantes=50, **kw)  # type: ignore[arg-type]
    assert muchas.p_corregido >= pocas.p_corregido


# --- Fusionador, ingeniería inversa y Recrear como EA -------------------------------------------

from core.engine.motor import ejecutar  # noqa: E402
from core.graph.migrar import cargar  # noqa: E402
from core.quantlab.herramientas import (  # noqa: E402
    buscar_parametros,
    coincidencia,
    diversidad,
    fusionar,
    puertos_de_senal,
    recrear_como_ea,
    senal_de,
)


def cruce(rapida: int, lenta: int, optimizable: bool = False) -> object:
    rango = {"min": 4, "max": 20, "paso": 2, "optimizable": True} if optimizable else {}
    return cargar({
        "schema_version": "1.1", "id": "cruce", "nombre": "cruce", "timeframe": "H1",
        "nodos": [
            {"id": "r", "tipo": "indicador.ema", "entradas": {"serie": "precio.close"},
             "params": {"periodo": {"valor": rapida, **rango}}},
            {"id": "l", "tipo": "indicador.ema", "entradas": {"serie": "precio.close"},
             "params": {"periodo": {"valor": lenta}}},
            {"id": "x", "tipo": "logica.cruza_arriba", "entradas": {"a": "r", "b": "l"}},
            {"id": "e", "tipo": "orden.mercado", "entradas": {"senal": "x"},
             "params": {"direccion": {"valor": "largo"}}},
            {"id": "q", "tipo": "riesgo.lote_fijo", "entradas": {"orden": "e"},
             "params": {"lotes": {"valor": 0.01}}},
            {"id": "s", "tipo": "salida.stop_atr", "entradas": {"orden": "e"},
             "params": {"multiplo": {"valor": 2.0}, "periodo_atr": {"valor": 14}}},
        ],
    })  # fmt: skip


def test_fusionar_y_diversidad() -> None:
    rng = np.random.default_rng(6)
    a = rng.random(2000) < 0.1
    b = rng.random(2000) < 0.1
    assert fusionar([a, b], "todas").sum() == (a & b).sum()
    assert fusionar([a, b], "alguna").sum() == (a | b).sum()
    assert fusionar([a, b, a], "votos", 2).sum() == a.sum()
    assert diversidad([a, a, a]).n_efectivo == pytest.approx(1.0)
    assert diversidad([a, b]).n_efectivo > 1.9  # casi independientes


def test_coincidencia_con_tolerancia() -> None:
    s = np.zeros(100, bool)
    s[[10, 40, 70]] = True
    assert coincidencia(s, np.array([11, 39, 70]), 2)[0] == pytest.approx(1.0)
    _f1, pr, ex = coincidencia(s, np.array([10, 90]), 2)
    assert pr == pytest.approx(1 / 3) and ex == pytest.approx(0.5)


def test_la_ingenieria_inversa_encuentra_los_parametros_de_las_marcas() -> None:
    rng = np.random.default_rng(7)
    m = mercado(2000 + np.cumsum(rng.normal(0, 1, 24 * 60)))
    marcas = np.flatnonzero(senal_de(cruce(10, 30), "x", m))
    mejores, probadas, _ = buscar_parametros(cruce(6, 30, optimizable=True), "x", m, marcas,
                                             tolerancia=0, presupuesto=50)  # fmt: skip
    assert mejores[0].params == {"r.periodo": 10}
    assert mejores[0].f1 == pytest.approx(1.0)
    assert len(probadas) == 9  # la rejilla entera, que cabe en el presupuesto


def test_recrear_como_ea_da_una_estrategia_que_opera() -> None:
    rng = np.random.default_rng(8)
    m = mercado(2000 + np.cumsum(rng.normal(0, 1, 24 * 60)))
    g = cruce(10, 30)
    assert "x.evento" in puertos_de_senal(g)
    ea = recrear_como_ea(g, "x", "corto", None)
    tipos = sorted(n.tipo for n in ea.nodos)
    assert tipos.count("orden.mercado") == 1 and "salida.objetivo_atr" in tipos
    assert ejecutar(ea, m).operaciones.num_rows > 0
