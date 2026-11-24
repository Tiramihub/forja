"""El calendario de 7 días (ADR-0067, fase 21): opcional y explícito. Por defecto, el remuestreo
sigue quitando el fin de semana (nada registrado ni congelado cambia); con `siete_dias`, el sábado y
el domingo se conservan, el D1 tiene siete barras por semana y una señal del domingo entra en la
apertura del lunes, sin lookahead."""

import json

import numpy as np
import pyarrow as pa

from core.data.ficha import fichas_ejemplo
from core.data.remuestreo import TF_NS, remuestrear
from core.data.tiempo import Calendario
from core.engine.mercado import construir
from core.engine.motor import Config, ejecutar
from core.graph.migrar import cargar

MIN = 60 * 10**9
DIA = 86_400 * 10**9
LUNES = np.datetime64("2018-01-01", "D").astype(np.int64) * DIA  # 2018-01-01 fue lunes


def _m1(dias: int = 21, semilla: int = 0) -> pa.Table:
    """M1 continuo de `dias` días desde un lunes, los 7 días (como el cripto)."""
    n = dias * 1440
    rng = np.random.default_rng(semilla)
    ts = LUNES + np.arange(n, dtype=np.int64) * MIN
    c = 100.0 * np.exp(np.cumsum(rng.normal(0, 0.001, n)))
    o = np.r_[100.0, c[:-1]]
    h, lo = np.maximum(o, c), np.minimum(o, c)
    sp = 0.01
    return pa.table({"ts": ts, "open": o, "high": h, "low": lo, "close": c, "ask_open": o + sp,
                     "ask_high": h + sp, "ask_low": lo + sp, "ask_close": c + sp,
                     "tick_volume": np.ones(n)})  # fmt: skip


def test_por_defecto_se_quita_el_fin_de_semana() -> None:
    ag = remuestrear(_m1(), "M1", "D1", Calendario("UTC", "00:00"))
    assert ag.fin_de_semana_quitadas == 6 * 1440  # tres fines de semana
    dias = (ag.tabla.column("ts").to_numpy() // DIA + 3) % 7
    assert set(dias.tolist()) == {0, 1, 2, 3, 4}


def test_con_siete_dias_se_conservan_sabado_y_domingo() -> None:
    ag = remuestrear(_m1(), "M1", "D1", Calendario("UTC", "00:00", siete_dias=True))
    assert ag.fin_de_semana_quitadas == 0
    ts = ag.tabla.column("ts").to_numpy()
    assert len(ts) == 21 and (np.diff(ts) == DIA).all()
    assert set(((ts // DIA + 3) % 7).tolist()) == set(range(7))


def test_construir_lo_pide_explicito_y_la_serie_lo_ve() -> None:
    f = fichas_ejemplo()["BTCUSDT"]
    normal = construir(_m1(), "M1", "D1", f, divisa_cuenta=f.divisa_beneficio)
    siete = construir(_m1(), "M1", "D1", f, divisa_cuenta=f.divisa_beneficio, siete_dias=True)
    assert normal.barra.n == 15 and siete.barra.n == 21
    assert set(siete.barra.dia_semana.tolist()) == set(range(7))
    assert siete.calendario.siete_dias and not normal.calendario.siete_dias


def _lunes() -> str:
    return json.dumps({
        "schema_version": "1.1", "id": "prueba-lunes", "nombre": "Largo el lunes",
        "timeframe": "D1",
        "excepcion_sin_stop": "prueba",
        "nodos": [
            {"id": "domingo", "tipo": "filtro.calendario", "entradas": {},
             "params": {"campo": {"valor": "dia_semana"}, "desde": {"valor": 6},
                        "hasta": {"valor": 6}, "barra": {"valor": "esta"}}},
            {"id": "orden", "tipo": "orden.mercado", "entradas": {"senal": "domingo.senal"},
             "params": {"direccion": {"valor": "largo"}}},
            {"id": "sale", "tipo": "salida.tiempo", "entradas": {"orden": "orden.orden"},
             "params": {"modo": {"valor": "barras"}, "barras": {"valor": 1}}},
            {"id": "lote", "tipo": "riesgo.lote_fijo", "entradas": {"orden": "orden.orden"},
             "params": {"lotes": {"valor": 0.01}}},
        ],
    })  # fmt: skip


def test_la_senal_del_domingo_entra_el_lunes_y_sale_el_martes() -> None:
    f = fichas_ejemplo()["BTCUSDT"]
    m = construir(_m1(), "M1", "D1", f, divisa_cuenta=f.divisa_beneficio, siete_dias=True)
    r = ejecutar(cargar(_lunes()), m, Config(sin_costes=True))
    op = r.operaciones
    assert op.num_rows == 2  # los domingos 7 y 14 (el 21 no tiene lunes detrás)
    e = op.column("entrada_ts").to_numpy()
    s = op.column("salida_ts").to_numpy()
    assert (((e // DIA) + 3) % 7 == 0).all()  # entra el lunes
    assert (e % DIA == 0).all()  # en su apertura (00:00 UTC)
    assert ((s - e) == DIA).all()  # y sale en la apertura del martes


def test_sin_lookahead_con_siete_dias() -> None:
    """Cambiar los precios desde el lunes 15 no cambia ninguna operación que acabe antes."""
    f = fichas_ejemplo()["BTCUSDT"]
    t = _m1()
    m = construir(t, "M1", "D1", f, divisa_cuenta=f.divisa_beneficio, siete_dias=True)
    r = ejecutar(cargar(_lunes()), m, Config(sin_costes=True))
    k = 14 * 1440
    cols = {c: t.column(c).to_numpy().copy() for c in t.column_names}
    for c in cols:
        if c not in ("ts", "tick_volume"):
            cols[c][k:] *= 1.2
    m2 = construir(pa.table(cols), "M1", "D1", f, divisa_cuenta=f.divisa_beneficio, siete_dias=True)
    r2 = ejecutar(cargar(_lunes()), m2, Config(sin_costes=True))
    corte = LUNES + 14 * DIA
    a = r.operaciones.filter(pa.compute.less_equal(r.operaciones.column("salida_ts"), corte))
    b = r2.operaciones.filter(pa.compute.less_equal(r2.operaciones.column("salida_ts"), corte))
    assert a.num_rows == b.num_rows == 1
    assert a.column("precio_salida").to_pylist() == b.column("precio_salida").to_pylist()
    assert TF_NS["D1"] == DIA
