"""Clasificador de regímenes de 7 estados (core/regime/clasificador.py): causal, con las reglas
del plan de la fase 5 (respuesta 1)."""

import math

import numpy as np
import pytest

from core.metrics.hurst import rs_esperado
from core.regime.clasificador import (
    ALCISTA,
    BAJISTA,
    CHOQUE,
    ESTADOS,
    PASEO,
    REVERSIVO,
    SIN_DATOS,
    ConfigRegimen,
    _persistir,
    clasificar,
    tamanos_hurst,
)


def velas(r: np.ndarray, inicio: float = 2000.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    c = inicio * np.exp(np.cumsum(r))
    rng = np.random.Generator(np.random.PCG64(7))
    ancho = np.abs(rng.normal(0, 0.0008, len(c))) * c
    return c + ancho, c - ancho, c


def paseo(n: int = 6000, semilla: int = 1, sigma: float = 0.002) -> np.ndarray:
    return np.random.Generator(np.random.PCG64(semilla)).normal(0, sigma, n)


def test_causal_cortado_en_t_da_lo_mismo_hasta_t() -> None:
    """Como la prueba de lookahead de los nodos: nada del futuro cambia el pasado."""
    h, lo, c = velas(paseo())
    completo = clasificar(h, lo, c)
    for t in (900, 2500, len(c) - 2):
        cortado = clasificar(h[: t + 1], lo[: t + 1], c[: t + 1])
        for campo in ("estado", "bruto", "hurst", "atr_debajo", "tr_debajo", "pendiente", "adx"):
            np.testing.assert_array_equal(
                getattr(cortado, campo), getattr(completo, campo)[: t + 1], err_msg=campo
            )


def _hurst_a_mano(r: np.ndarray, t: int, ventana: int) -> float:
    lx, ly = [], []
    for b in tamanos_hurst(ventana):
        b = int(b)
        k = ventana // b
        trozo = r[t + 1 - k * b : t + 1].reshape(k, b)
        dev = trozo - trozo.mean(axis=1, keepdims=True)
        acum = np.cumsum(dev, axis=1)
        rs = (np.maximum(acum.max(axis=1), 0) - np.minimum(acum.min(axis=1), 0)) / trozo.std(axis=1)
        lx.append(math.log(b))
        ly.append(math.log(rs.mean()) - math.log(rs_esperado(b)))
    return 0.5 + float(np.polyfit(lx, ly, 1)[0])


def test_hurst_movil_igual_que_la_definicion_a_mano() -> None:
    r = paseo(1200)
    h, lo, c = velas(r)
    comp = clasificar(h, lo, c)
    rr = np.r_[np.nan, np.diff(np.log(c))]
    for t in (400, 800, 1199):
        assert comp.hurst[t] == pytest.approx(_hurst_a_mano(rr, t, 256), abs=1e-10)


def test_tendencia_clara() -> None:
    r = np.full(3000, 0.0015) + paseo(3000, sigma=0.0004)
    comp = clasificar(*velas(r))
    validos = comp.estado[comp.estado >= 0]
    assert np.mean(validos == ALCISTA) > 0.9
    comp = clasificar(*velas(-r))
    assert np.mean(comp.estado[comp.estado >= 0] == BAJISTA) > 0.9


def test_un_choque_se_marca_en_su_barra() -> None:
    r = paseo(3000)
    r[2500] = 0.08  # un salto de 40 desviaciones
    h, lo, c = velas(r)
    comp = clasificar(h, lo, c)
    assert comp.estado[2500] == CHOQUE and comp.bruto[2500] == CHOQUE
    assert comp.estado[2501] != CHOQUE or comp.bruto[2501] == CHOQUE


def test_reversion_fuerte_sale_reversiva() -> None:
    # Retornos antipersistentes: cada uno deshace parte del anterior.
    e = paseo(6000, semilla=4)
    r = e - 0.9 * np.r_[0.0, e[:-1]]
    comp = clasificar(*velas(r))
    validos = comp.estado[comp.estado >= 0]
    assert np.mean(validos == REVERSIVO) > 0.6


def test_calentamiento_sin_datos() -> None:
    cfg = ConfigRegimen()
    comp = clasificar(*velas(paseo(1500)))
    assert (comp.estado[: cfg.ventana_choque] == SIN_DATOS).all()
    assert (comp.estado[cfg.calentamiento() :] >= 0).all()


def test_persistencia_con_memoria_finita() -> None:
    p = PASEO
    b = np.array([p, p, p, REVERSIVO, REVERSIVO, p, REVERSIVO, REVERSIVO, REVERSIVO, CHOQUE, p])
    e = _persistir(b, 3, 200)
    # Un estado nuevo cuenta tras 3 barras seguidas; el choque, en su barra.
    assert list(e) == [p, p, p, p, p, p, p, p, REVERSIVO, CHOQUE, REVERSIVO]
    # Sin ninguna racha larga en la ventana, el bruto.
    assert list(_persistir(np.array([p, REVERSIVO, p, REVERSIVO]), 3, 200)) == [
        p, REVERSIVO, p, REVERSIVO]  # fmt: skip
    # Con una ventana de 2 barras, la racha vieja ya no cuenta.
    assert list(_persistir(np.array([p, p, p, REVERSIVO, p]), 3, 2))[-1] == p


def test_los_siete_estados() -> None:
    assert len(ESTADOS) == 7 and len(set(ESTADOS)) == 7


def test_analizador() -> None:
    from core.regime.analizador import analizar

    h, lo, c = velas(paseo(5000, semilla=9))
    comp = clasificar(h, lo, c)
    a = analizar(c, comp)
    assert a["barras_con_datos"] == int((comp.estado >= 0).sum())
    assert sum(x["pct"] for x in a["por_estado"]) == pytest.approx(100.0, abs=0.1)
    for fila in a["transicion"]:
        if fila[0] is not None:
            assert sum(fila) == pytest.approx(1.0, abs=1e-3)
    # De racha a racha no hay quedarse: la diagonal es 0.
    for k, fila in enumerate(a["transicion_cambios"]):
        if fila[0] is not None:
            assert fila[k] == 0
    assert set(a["prob_cambio"]) == {"1", "5", "10"}
    assert a["actual"]["estado"] in ESTADOS
    assert a["actual"]["fatiga"] is None or 0 <= a["actual"]["fatiga"] <= 1
    ent = [x["entropia"] for x in a["por_estado"] if x["entropia"] is not None]
    assert all(0 < e <= 1 for e in ent)
    assert "corte del holdout" in a["aviso"]


def test_analizador_a_mano() -> None:
    """Una secuencia corta, con las cuentas hechas a mano."""
    from core.regime.analizador import _rachas

    e = np.array([-1, PASEO, PASEO, REVERSIVO, REVERSIVO, REVERSIVO, PASEO])
    assert _rachas(e) == [(PASEO, 1, 2), (REVERSIVO, 3, 3), (PASEO, 6, 1)]


def test_cada_operacion_trae_el_regimen_con_el_que_entro() -> None:
    """El motor anota el régimen de la última barra cerrada antes de entrar (el Runner lo
    desglosa); antes del calentamiento del clasificador, vacío."""
    import pyarrow as pa

    from core.data.ficha import fichas_ejemplo
    from core.engine.mercado import construir
    from core.engine.motor import ejecutar, regimen_de_barras
    from core.graph.migrar import cargar
    from core.regime.clasificador import ESTADOS

    rng = np.random.default_rng(11)
    n = 24 * 90
    c = 2000 + np.cumsum(rng.normal(0, 1.0, n))
    o = np.r_[c[0], c[:-1]]
    h, lo = np.maximum(o, c) + 0.5, np.minimum(o, c) - 0.5
    dia = np.arange(n) // 24
    fecha = np.datetime64("2024-01-01") + (dia + 2 * (dia // 5)) * np.timedelta64(1, "D")
    hora = (np.arange(n) % 24) * np.timedelta64(1, "h")
    ts = (fecha + hora).astype("datetime64[ns]").astype(np.int64)
    t = pa.table({"ts": ts, "open": o, "high": h, "low": lo, "close": c, "ask_open": o + 0.2,
                  "ask_high": h + 0.2, "ask_low": lo + 0.2, "ask_close": c + 0.2,
                  "tick_volume": np.ones(n)})  # fmt: skip
    m = construir(t, "H1", "H1", fichas_ejemplo()["XAUUSD"])
    g = cargar({"schema_version": "1.1", "id": "x", "nombre": "x", "timeframe": "H1", "nodos": [
        {"id": "r", "tipo": "indicador.ema", "entradas": {"serie": "precio.close"},
         "params": {"periodo": {"valor": 5}}},
        {"id": "l", "tipo": "indicador.ema", "entradas": {"serie": "precio.close"},
         "params": {"periodo": {"valor": 20}}},
        {"id": "x", "tipo": "logica.cruza_arriba", "entradas": {"a": "r", "b": "l"}},
        {"id": "e", "tipo": "orden.mercado", "entradas": {"senal": "x"},
         "params": {"direccion": {"valor": "largo"}}},
        {"id": "q", "tipo": "riesgo.lote_fijo", "entradas": {"orden": "e"},
         "params": {"lotes": {"valor": 0.01}}},
        {"id": "s", "tipo": "salida.stop_atr", "entradas": {"orden": "e"},
         "params": {"multiplo": {"valor": 2.0}, "periodo_atr": {"valor": 14}}},
    ]})  # fmt: skip
    ops = ejecutar(g, m).operaciones.to_pylist()
    estado = regimen_de_barras(m)
    con = [o for o in ops if o["regimen"] is not None]
    assert con and len(con) < len(ops)  # las primeras, en el calentamiento, sin régimen
    for o in con:
        j = int(np.searchsorted(m.i0, o["k_entrada"], side="right")) - 2
        assert o["regimen"] == ESTADOS[int(estado[j])]
