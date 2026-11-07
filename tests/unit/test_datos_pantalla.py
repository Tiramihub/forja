"""Lo que lee la pantalla de datos (core/flujos/datos.py): solo lee, y del holdout cuenta las
barras sin enseñarlas (ADR-0037)."""

import json
from pathlib import Path

import numpy as np
import pyarrow as pa
import pytest

from core.data.almacen import Almacen
from core.flujos.backtest import a_ns
from core.flujos.datos import (
    barras_por_corte,
    catalogo_almacen,
    detalle_simbolo,
    mercados_descarga,
    ultimas_descargas,
)
from core.trials.registro import Registro
from scripts.almacen_sintetico import M15, T0, tabla


@pytest.fixture
def almacen(tmp_path: Path) -> Almacen:
    a = Almacen(tmp_path)
    # 400 días cruzan de 2024 a 2025: el corte cae en un año con ficheros a los dos lados.
    calidad = {"XAUUSD/M15": {"x": 1}}
    a.escribir({("XAUUSD", "M15"): tabla(400)}, fuente="dukascopy", calidad=calidad)
    return a


def test_barras_por_corte_sigue_la_regla_del_motor(almacen: Almacen) -> None:
    [m] = almacen.listar()
    total = 96 * 400
    assert barras_por_corte(almacen, m.dataset_id, "XAUUSD", "M15", None) == (total, 0)
    # Un corte a mitad de una barra: esa barra ya no es anterior (no termina antes del corte).
    corte_ns = T0 + 30_000 * M15 + M15 // 2
    from core.data.formato import ts_a_iso

    antes, holdout = barras_por_corte(almacen, m.dataset_id, "XAUUSD", "M15", ts_a_iso(corte_ns))
    assert (antes, holdout) == (30_000, total - 30_000)
    ts = T0 + np.arange(total) * M15
    assert antes == int((ts + M15 <= a_ns(ts_a_iso(corte_ns))).sum())


def test_catalogo_y_detalle(almacen: Almacen) -> None:
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        assert catalogo_almacen(almacen, reg)[0]["corte"] is None
        reg.fijar_corte("XAUUSD", "M15", "2024-12-01T00:00:00+00:00")
        [s] = catalogo_almacen(almacen, reg)
        d = detalle_simbolo(almacen, reg, "xauusd")
        with pytest.raises(KeyError):
            detalle_simbolo(almacen, reg, "EURUSD")
    assert (s["simbolo"], s["ficha"], s["clase"]) == ("XAUUSD", True, "metal")
    assert s["corte"] == "2024-12-01T00:00:00Z" and s["aperturas_holdout"] == 0
    assert s["datasets"][0]["timeframes"] == ["M15"]
    assert d["ficha"]["simbolo"] == "XAUUSD" and len(d["ficha"]["hash"]) == 64
    [p] = d["particiones"]
    assert p["calidad"] == {"x": 1}
    assert p["barras_antes_del_corte"] + p["barras_holdout"] == 96 * 400
    assert p["barras_holdout"] > 0
    # Ni precios ni barras: solo recuentos.
    assert not any(k in json.dumps(d) for k in ('"close"', '"ts"'))


def test_mercados_descarga_marca_lo_descargado(tmp_path: Path) -> None:
    a = Almacen(tmp_path)
    t = tabla(3).select(["ts", "open", "high", "low", "close", "ask_open", "ask_high",
                         "ask_low", "ask_close", "tick_volume"])  # fmt: skip
    t = t.set_column(0, "ts", pa.array(T0 + np.arange(t.num_rows) * 60 * 10**9))
    a.escribir({("EURUSD", "M1"): t}, fuente="dukascopy", nota="Descargado de Dukascopy")
    ms = {m["simbolo"]: m for m in mercados_descarga(a)}
    assert ms["EURUSD"]["descargado"] is True
    assert ms["XAUUSD"]["descargado"] is False
    assert {"fuente", "clase", "prioridad", "desde"} <= set(ms["EURUSD"])


def test_ultimas_descargas(tmp_path: Path) -> None:
    assert ultimas_descargas(tmp_path) == []
    f = tmp_path / "descargas" / "registro.jsonl"
    f.parent.mkdir()
    f.write_text('{"simbolo": "A"}\nroto\n{"simbolo": "B"}\n', encoding="utf-8")
    assert [x["simbolo"] for x in ultimas_descargas(tmp_path)] == ["B", "A"]
    assert [x["simbolo"] for x in ultimas_descargas(tmp_path, n=1)] == ["B"]
