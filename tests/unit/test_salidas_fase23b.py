# ruff: noqa: E501
"""Fase 23, parte B (ADR-0072): las salidas de freqtrade con la ejecución prudente de Forja
(`docs/bots23/lectura-freqtrade.md`).

- `salida.roi`: el objetivo cambia con el tiempo; el escalón vigente en una barra de la estrategia es
  el de mayor `minutos` con su apertura ≥ entrada + minutos. Con `neto`, el beneficio neto de la
  comisión de la ficha es el del escalón. −1 fuerza la salida. Con `mantener` cierta en la barra
  cerrada, no sale por ROI.
- `salida.trailing_pct`: se mueve con el cierre de la barra de la estrategia y actúa desde la
  siguiente; dos distancias (la del stop inicial y la de después de activar).
- `salida.senal_con_beneficio`: la señal solo cierra si el beneficio neto al cierre de su barra supera
  el margen.
- G18 y los gemelos con las mismas salidas.
"""

from __future__ import annotations

import json
from typing import Any

import numpy as np
import pyarrow as pa
import pytest

from core.data.ficha import fichas_ejemplo
from core.engine.mercado import construir
from core.engine.motor import Config, ejecutar
from core.graph.catalogo import CATALOGO
from core.graph.migrar import cargar
from core.graph.validar import validar_datos
from core.validate.significacion import gemelos, posiciones

MIN = 60 * 10**9
H = 60 * MIN
T0 = np.datetime64("2019-01-07", "D").astype(np.int64) * 86_400 * 10**9  # lunes
SIN = Config(slippage="fijo", slippage_valor=0.0)


def _tabla(precios_por_hora: list[float], ruido: float = 0.0, semilla: int = 0) -> pa.Table:
    """M1 continuo (7 días) que va en línea recta de un precio horario al siguiente."""
    rng = np.random.default_rng(semilla)
    p = np.repeat(np.asarray(precios_por_hora, float), 60)
    n = len(p)
    ts = T0 + np.arange(n, dtype=np.int64) * MIN
    c = p + (rng.normal(0, ruido, n) if ruido else 0.0)
    o = np.r_[c[0], c[:-1]]
    h, lo = np.maximum(o, c), np.minimum(o, c)
    sp = 0.0
    return pa.table({"ts": ts, "open": o, "high": h, "low": lo, "close": c, "ask_open": o + sp,
                     "ask_high": h + sp, "ask_low": lo + sp, "ask_close": c + sp,
                     "tick_volume": np.ones(n)})  # fmt: skip


def _mercado(t: pa.Table, simbolo: str = "BTCUSDT") -> Any:
    f = fichas_ejemplo()[simbolo]
    return construir(t, "M1", "H1", f, divisa_cuenta=f.divisa_beneficio, spread_puntos=1,
                     siete_dias=True)  # fmt: skip


def _grafo(salidas: list[dict[str, Any]], senal: str = "primera", extra: list | None = None,
           direccion: str = "largo") -> dict[str, Any]:  # fmt: skip
    """Entra en la apertura de la segunda hora (señal en la primera barra) y una sola vez."""
    nodos: list[dict[str, Any]] = [
        {"id": "primera", "tipo": "filtro.horario", "params": {
            "desde_hora": {"valor": 0}, "hasta_hora": {"valor": 1}, "reloj": {"valor": "utc"}}},
        {"id": "entrada", "tipo": "orden.mercado", "entradas": {"senal": f"{senal}.senal"},
         "params": {"direccion": {"valor": direccion}}},
        {"id": "lote", "tipo": "riesgo.lote_fijo", "entradas": {"orden": "entrada.orden"},
         "params": {"lotes": {"valor": 0.01}}},
        {"id": "fin", "tipo": "salida.tiempo", "entradas": {"orden": "entrada.orden"},
         "params": {"modo": {"valor": "barras"}, "barras": {"valor": 40}}},
    ]  # fmt: skip
    for s in salidas:
        nodos.append({**s, "entradas": {"orden": "entrada.orden", **s.get("entradas", {})}})
    nodos += extra or []
    if senal != "primera":
        nodos = [n for n in nodos if n["id"] != "primera"]
    return {"schema_version": "1.1", "id": "prueba-salidas", "nombre": "Salidas", "timeframe": "H1",
            "excepcion_sin_stop": "prueba", "nodos": nodos}  # fmt: skip


def _roi(pct0: float, pares: list[tuple[int, float]] = (), neto: str = "no",
         mantener: str | None = None) -> dict[str, Any]:  # fmt: skip
    p: dict[str, Any] = {"pct_0": {"valor": pct0}, "neto": {"valor": neto}}
    for i in range(1, 6):
        m, v = pares[i - 1] if i <= len(pares) else (0, 0.0)
        p[f"minutos_{i}"] = {"valor": m}
        p[f"pct_{i}"] = {"valor": v}
    nodo = {"id": "roi", "tipo": "salida.roi", "params": p}
    if mantener:
        nodo["entradas"] = {"mantener": mantener}
    return nodo


def _una(g: dict[str, Any], t: pa.Table, cfg: Config = SIN, simbolo: str = "BTCUSDT") -> Any:
    r = ejecutar(cargar(json.dumps(g)), _mercado(t, simbolo), cfg)
    assert r.operaciones.num_rows >= 1
    return r.operaciones.slice(0, 1).to_pylist()[0]


def _hora(ts: int) -> float:
    return (ts - T0) / H


# --- catálogo y validación -----------------------------------------------------------------


def test_los_nodos_estan_en_el_catalogo() -> None:
    roi = CATALOGO.obtener("salida.roi")
    assert {"pct_0", "minutos_5", "pct_5", "neto"} <= set(roi.params)
    assert "mantener" in roi.entradas_opcionales
    assert roi.params["pct_1"].min <= -1 and roi.params["pct_0"].min <= -1
    tr = CATALOGO.obtener("salida.trailing_pct")
    assert {"pct", "activar_pct", "solo_tras_activar"} <= set(tr.params) and tr.es_stop
    sb = CATALOGO.obtener("salida.senal_con_beneficio")
    assert "senal" in sb.entradas and "margen_pct" in sb.params
    for t in ("salida.roi", "salida.trailing_pct", "salida.senal_con_beneficio"):
        assert CATALOGO.obtener(t).exportable


def _codigos(g: dict[str, Any]) -> set[str]:
    return {e.codigo for e in validar_datos(g)}


def test_g18_minutos_crecientes_y_pares_apagados_canonicos() -> None:
    assert "G18" not in _codigos(_grafo([_roi(0.05, [(30, 0.02), (60, 0.0)])]))
    assert "G18" in _codigos(_grafo([_roi(0.05, [(60, 0.02), (30, 0.0)])]))
    g = _grafo([_roi(0.05, [(30, 0.02)])])
    g["nodos"][-1]["params"]["pct_3"] = {"valor": 0.01}  # par apagado (minutos 0) con pct ≠ 0
    assert "G18" in _codigos(g)


# --- salida.roi ------------------------------------------------------------------------------


def test_roi_de_un_tramo_sale_en_su_precio() -> None:
    # sube 1 % por hora desde 100: el 2,5 % se toca durante la tercera hora tras entrar
    t = _tabla([100 * (1.01**i) for i in range(30)])
    op = _una(_grafo([_roi(0.025)]), t)
    assert op["motivo"] == "objetivo"
    assert op["precio_salida"] == pytest.approx(op["precio_entrada"] * 1.025, rel=1e-9)


def test_roi_escalonado_cambia_en_la_apertura_de_su_barra() -> None:
    # plano en 100: solo el escalón de 0 % (desde los 180 minutos) puede salir, en la barra de
    # la hora 3 tras entrar
    t = _tabla([100.0] * 30)
    op = _una(_grafo([_roi(0.10, [(60, 0.05), (180, 0.0)])]), t)
    assert op["motivo"] == "objetivo"
    assert _hora(op["salida_ts"]) - _hora(op["entrada_ts"]) == pytest.approx(3.0)


def test_roi_neto_cubre_la_comision_de_la_ficha() -> None:
    t = _tabla([100 * (1.01**i) for i in range(30)])
    f = fichas_ejemplo()["BTCUSDT"].comision / 100.0 / 2.0  # por lado
    op = _una(_grafo([_roi(0.02, neto="si")]), t)
    esperado = op["precio_entrada"] * 1.02 * (1 + f) / (1 - f)
    assert op["precio_salida"] == pytest.approx(esperado, rel=1e-9)


def test_roi_menos_uno_fuerza_la_salida_en_su_barra() -> None:
    t = _tabla([100 - 0.5 * i for i in range(30)])  # baja: nunca habría beneficio
    op = _una(_grafo([_roi(0.10, [(120, -1.0)])]), t)
    assert _hora(op["salida_ts"]) - _hora(op["entrada_ts"]) == pytest.approx(2.0)
    assert op["precio_salida"] < op["precio_entrada"]


def test_mantener_impide_salir_por_roi() -> None:
    t = _tabla([100 * (1.01**i) for i in range(30)])
    siempre = {"id": "siempre", "tipo": "filtro.horario"}
    sin = _una(_grafo([_roi(0.025)]), t)
    con = _una(_grafo([_roi(0.025, mantener="siempre.senal")], extra=[siempre]), t)
    assert sin["motivo"] == "objetivo"
    assert con["motivo"] != "objetivo" and con["salida_ts"] > sin["salida_ts"]


# --- salida.trailing_pct ----------------------------------------------------------------------


def _tr(pct: float, activar: float = 0.0, solo: str = "no") -> dict[str, Any]:
    return {"id": "trail", "tipo": "salida.trailing_pct", "params": {
        "pct": {"valor": pct}, "activar_pct": {"valor": activar}, "solo_tras_activar": {"valor": solo}}}  # fmt: skip


def _stop(pct: float) -> dict[str, Any]:
    return {"id": "stop", "tipo": "salida.stop_pct", "params": {"pct": {"valor": pct}}}


def test_trailing_se_mueve_con_el_cierre_y_actua_desde_la_barra_siguiente() -> None:
    # sube a 110 en 10 horas y cae: con 2 % tras activar al 3 %, el stop queda en cierre·0,98
    sube = [100 + i for i in range(11)]
    t = _tabla(sube + [110 - 0.5 * i for i in range(1, 20)])
    op = _una(_grafo([_stop(10.0), _tr(0.02, activar=0.03, solo="si")]), t)
    assert op["motivo"] == "stop"
    assert op["precio_salida"] == pytest.approx(110 * 0.98, rel=2e-3)


def test_trailing_sin_activar_no_se_mueve_con_solo_tras_activar() -> None:
    t = _tabla([100, 100.5, 101, 101.5, 101, 100] + [99 - i for i in range(20)])
    op = _una(_grafo([_stop(5.0), _tr(0.01, activar=0.05, solo="si")]), t)
    assert op["precio_salida"] == pytest.approx(op["precio_entrada"] * 0.95, rel=1e-6)


def test_trailing_antes_de_activar_sigue_a_la_distancia_del_stop() -> None:
    t = _tabla([100, 102, 104, 106] + [106 - i for i in range(1, 25)])
    op = _una(_grafo([_stop(5.0), _tr(0.01, activar=0.50, solo="no")]), t)
    assert op["precio_salida"] == pytest.approx(106 * 0.95, rel=2e-3)


# --- salida.senal_con_beneficio -------------------------------------------------------------


def _sb(margen: float, senal: str) -> dict[str, Any]:
    return {"id": "sb", "tipo": "salida.senal_con_beneficio", "entradas": {"senal": senal},
            "params": {"margen_pct": {"valor": margen}}}  # fmt: skip


def test_la_senal_solo_cierra_con_beneficio_al_cierre_de_su_barra() -> None:
    siempre = {"id": "siempre", "tipo": "filtro.horario"}
    baja = _tabla([100 - 0.2 * i for i in range(30)])
    sube = _tabla([100 + 0.5 * i for i in range(30)])
    en_baja = _una(_grafo([_sb(0.0, "siempre.senal")], extra=[siempre]), baja)
    en_sube = _una(_grafo([_sb(0.0, "siempre.senal")], extra=[siempre]), sube)
    assert en_baja["motivo"] != "senal_contraria"  # nunca hay beneficio: no sale por la señal
    assert en_sube["motivo"] == "senal_contraria"
    assert _hora(en_sube["salida_ts"]) - _hora(en_sube["entrada_ts"]) >= 1.0


# --- sin lookahead y gemelos ----------------------------------------------------------------


def _completo() -> dict[str, Any]:
    siempre = {"id": "rsi", "tipo": "indicador.rsi", "entradas": {"serie": "precio.close"},
               "params": {"periodo": {"valor": 14}}}  # fmt: skip
    alto = {"id": "alto", "tipo": "logica.comparar", "entradas": {"a": "rsi.valor", "b": "c70.valor"},
            "params": {"operador": {"valor": ">"}}}  # fmt: skip
    c70 = {"id": "c70", "tipo": "matematica.constante", "params": {"valor": {"valor": 70.0}}}
    bajo = {"id": "bajo", "tipo": "logica.comparar", "entradas": {"a": "rsi.valor", "b": "c30.valor"},
            "params": {"operador": {"valor": "<"}}}  # fmt: skip
    c30 = {"id": "c30", "tipo": "matematica.constante", "params": {"valor": {"valor": 30.0}}}
    g = _grafo([_roi(0.03, [(120, 0.01), (480, 0.0)], neto="si", mantener="bajo.senal"),
                _stop(4.0), _tr(0.01, activar=0.02), _sb(0.005, "alto.senal")],
               senal="bajo", extra=[siempre, alto, c70, bajo, c30])  # fmt: skip
    for n in g["nodos"]:
        if n["id"] == "fin":
            n["params"]["barras"]["valor"] = 48
    return g


def test_sin_lookahead_con_las_tres_salidas() -> None:
    rng = np.random.default_rng(4)
    precios = list(100 * np.exp(np.cumsum(rng.normal(0, 0.01, 24 * 30))))
    t = _tabla(precios, ruido=0.05, semilla=1)
    g = cargar(json.dumps(_completo()))
    r = ejecutar(g, _mercado(t), Config())
    assert r.operaciones.num_rows > 5
    corte = T0 + 24 * 15 * H
    cols = {c: t.column(c).to_numpy().copy() for c in t.column_names}
    desde = cols["ts"] >= corte
    for c in cols:
        if c not in ("ts", "tick_volume"):
            cols[c][desde] *= 1.07
    r2 = ejecutar(g, _mercado(pa.table(cols)), Config())

    def antes(x: Any) -> list[tuple[int, int, float]]:
        o = x.operaciones
        return [(e, s, p) for e, s, p in zip(o.column("entrada_ts").to_pylist(),
                o.column("salida_ts").to_pylist(), o.column("precio_salida").to_pylist(), strict=True)
                if s < corte]  # fmt: skip

    assert antes(r) == antes(r2)


def test_los_gemelos_reproducen_el_roi_y_el_trailing_en_las_entradas_reales() -> None:
    """Sin salida por señal ni `mantener`, los gemelos en las mismas barras dan lo mismo."""
    rng = np.random.default_rng(9)
    precios = list(100 * np.exp(np.cumsum(rng.normal(0, 0.01, 24 * 20))))
    t = _tabla(precios, ruido=0.05, semilla=2)
    g = _grafo([_roi(0.03, [(120, 0.01), (480, 0.0)], neto="si"), _stop(4.0),
                _tr(0.01, activar=0.02)], senal="primera")  # fmt: skip
    g["nodos"][0]["params"] = {"desde_hora": {"valor": 0}, "hasta_hora": {"valor": 24},
                               "reloj": {"valor": "utc"}}  # fmt: skip
    m = _mercado(t)
    cfg = Config(sin_costes=True)  # los gemelos no pagan comisión: se compara sin costes
    r = ejecutar(cargar(json.dumps(g)), m, cfg)
    pos = posiciones(m, r)
    assert len(pos) > 5
    res = gemelos(m, r, cfg, pos.k, pos.d, pos.dist_stop, pos.dist_obj, pos.orden, pos.duracion)
    np.testing.assert_allclose(res, pos.resultado, rtol=1e-6, atol=1e-6)
