"""Meta de rendimiento de §7: 10 años de H1 (unas 60.000 barras) en menos de 0,2 s en un
núcleo, ya compilado Numba. Se ejecuta sobre la base M15 (240.000 barras), como un backtest
real. En la CI solo informa: sus máquinas compartidas varían demasiado."""

import os
import time
from datetime import UTC, datetime

import numpy as np
import pyarrow as pa
import pytest

from core.data.ficha import fichas_ejemplo
from core.engine.mercado import construir
from core.engine.motor import ejecutar
from core.graph.migrar import cargar_fichero
from tests.conftest import FIXTURES

META_S = 0.2
M15 = 15 * 60 * 10**9


@pytest.mark.skipif(
    os.environ.get("NUMBA_DISABLE_JIT") == "1", reason="sin compilar no se mide el rendimiento"
)
def test_rendimiento_10_anios_h1() -> None:
    n = 60_000 * 4
    rng = np.random.Generator(np.random.PCG64(60))
    c = 1800 + np.cumsum(rng.normal(0, 1.0, n))
    o = np.r_[c[0], c[:-1]]
    r = np.abs(rng.normal(0, 0.6, n))
    h, lo = np.maximum(o, c) + r, np.minimum(o, c) - r
    t0 = int(datetime(2015, 1, 5, tzinfo=UTC).timestamp()) * 10**9
    # Solo días laborables del bróker: 5 días de 96 barras y se saltan 2.
    dias = np.arange(n) // 96
    ts = t0 + (dias + 2 * (dias // 5)) * 86_400 * 10**9 + (np.arange(n) % 96) * M15
    t = pa.table(
        {
            "ts": ts, "open": o, "high": h, "low": lo, "close": c,
            "ask_open": o + 0.3, "ask_high": h + 0.3, "ask_low": lo + 0.3, "ask_close": c + 0.3,
            "tick_volume": np.ones(n),
        }
    )  # fmt: skip
    m = construir(t, "M15", "H1", fichas_ejemplo()["XAUUSD"])
    assert m.barra.n >= 55_000
    g = cargar_fichero(FIXTURES / "grafos" / "valido_cruce_ema.json")
    ejecutar(g, m)  # compila Numba
    tiempos = []
    for _ in range(5):
        inicio = time.perf_counter()
        r = ejecutar(g, m)
        tiempos.append(time.perf_counter() - inicio)
    mejor = min(tiempos)
    ops = r.operaciones.num_rows
    print(f"\n{m.barra.n} barras H1 sobre {m.base.n} M15: {mejor:.4f} s ({ops} operaciones)")
    if not os.environ.get("CI"):
        assert mejor < META_S, f"{mejor:.3f} s > {META_S} s"
