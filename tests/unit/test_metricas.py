"""Métricas contra cálculos a mano (§7)."""

import math
from datetime import UTC, datetime

import numpy as np
import pyarrow as pa
import pytest

from core.data.tiempo import DIA_NS, Calendario
from core.metrics.metricas import _p_t, calcular, retornos_diarios

H = 3600 * 10**9
T0 = int(datetime(2024, 1, 8, 12, tzinfo=UTC).timestamp()) * 10**9
CAL = Calendario()


def ops(neto: list[float], r: list[float] | None = None) -> pa.Table:
    n = len(neto)
    ent = [T0 + i * DIA_NS for i in range(n)]
    return pa.table(
        {
            "neto": neto,
            "r": r or [x / 10 for x in neto],
            "entrada_ts": ent,
            "salida_ts": [t + 2 * H for t in ent],
            "direccion": [1, -1] * (n // 2) + [1] * (n % 2),
            "k_entrada": list(range(0, 2 * n, 2)),
            "k_salida": list(range(1, 2 * n, 2)),
            "mae": [1.0] * n,
            "mfe": [2.0] * n,
            "precio_entrada": [100.0] * n,
            "precio_salida": [101.0] * n,
        }
    )


def test_operaciones_y_ratios() -> None:
    o = ops([10.0, -5.0, 20.0, -5.0])
    eq = np.array([1000.0, 1010.0, 1005.0, 1025.0, 1020.0])
    ts = np.array([T0 + i * DIA_NS for i in range(5)])
    m = calcular(o, eq, ts, capital=1000.0, clase="forex", calendario=CAL)
    op = m["operaciones"]
    assert op["numero"] == 4
    assert op["acierto_pct"] == 50.0
    assert op["expectativa"] == pytest.approx(5.0)
    assert op["ganancia_media"] == pytest.approx(15.0)
    assert op["perdida_media"] == pytest.approx(-5.0)
    assert op["ratio_ganancia_perdida"] == pytest.approx(3.0)
    assert (op["racha_ganadora_max"], op["racha_perdedora_max"]) == (1, 1)
    assert op["duracion_media_horas"] == pytest.approx(2.0)
    assert m["ratios"]["profit_factor"] == pytest.approx(3.0)
    assert m["rentabilidad"]["beneficio_neto"] == pytest.approx(20.0)
    assert m["riesgo"]["max_dd_dinero"] == pytest.approx(5.0)
    assert m["riesgo"]["max_dd_pct"] == pytest.approx(5 / 1010 * 100)
    assert m["ratios"]["recovery_factor"] == pytest.approx(4.0)
    assert "260" in m["ratios"]["sharpe_convencion"]
    assert m["desgloses"]["por_direccion"]["largo"]["numero"] == 2
    assert m["mae_mfe"]["suma_mfe_entre_suma_mae"] == pytest.approx(2.0)
    # Los largos capturan 1 de un MFE de 2 (+50 %); los cortos, con la misma salida, −50 %.
    assert m["mae_mfe"]["eficiencia_mfe_pct"] == pytest.approx(0.0)


def test_sharpe_y_var() -> None:
    rng = np.random.Generator(np.random.PCG64(3))
    r = rng.normal(0.001, 0.01, 300)
    eq = 1000 * np.cumprod(np.r_[1.0, 1 + r])
    ts = np.array([T0 + i * DIA_NS for i in range(len(eq))])
    m = calcular(ops([1.0]), eq, ts, capital=1000.0, clase="cripto", calendario=CAL)
    _, rd = retornos_diarios(eq, ts, CAL, 1000.0)
    rd = rd[np.isfinite(rd)]
    esperado = rd.mean() / rd.std(ddof=1) * math.sqrt(365)
    assert m["ratios"]["sharpe"] == pytest.approx(esperado)
    assert m["riesgo"]["var_95_diario_pct"] == pytest.approx(-np.percentile(rd, 5) * 100)
    assert m["riesgo"]["cvar_95_diario_pct"] >= m["riesgo"]["var_95_diario_pct"]
    assert m["riesgo"]["volatilidad_anual_pct"] == pytest.approx(
        rd.std(ddof=1) * math.sqrt(365) * 100
    )


def test_p_valor_de_t() -> None:
    # Valores de tabla: t = 2,228 con 10 g.l. da p = 0,05; t = 0 da p = 1.
    assert _p_t(2.228, 10) == pytest.approx(0.05, abs=5e-4)
    assert _p_t(0.0, 5) == pytest.approx(1.0)
    assert _p_t(3.0, 1000) == pytest.approx(0.0028, abs=2e-4)


def test_estabilidad_y_distribucion() -> None:
    neto = [1.0] * 19 + [100.0]
    o = ops(neto)
    eq = 1000 + np.cumsum(np.r_[0.0, neto])
    ts = np.array([T0 + i * DIA_NS for i in range(len(eq))])
    m = calcular(o, eq, ts, capital=1000.0, clase="indice", calendario=CAL)
    assert m["estabilidad"]["pct_beneficio_5pct_mejores"] == pytest.approx(100 / 119 * 100)
    assert m["distribucion"]["asimetria"] > 3
    assert m["estabilidad"]["r2_curva"] < 1


def test_sin_operaciones() -> None:
    o = ops([]).slice(0, 0)
    eq = np.array([1000.0, 1000.0])
    ts = np.array([T0, T0 + DIA_NS])
    m = calcular(o, eq, ts, capital=1000.0, clase="metal", calendario=CAL)
    assert m["operaciones"]["numero"] == 0
    assert m["operaciones"]["acierto_pct"] is None
    assert m["desgloses"] == {}


def test_primer_retorno_diario_contra_el_capital() -> None:
    """El primer día se mide contra el capital inicial: lo ganado en la primera barra cuenta."""
    ts = np.array([T0, T0 + H, T0 + DIA_NS])
    eq = np.array([1010.0, 1020.0, 1020.0])
    _, rd = retornos_diarios(eq, ts, CAL, 1000.0)
    assert rd == pytest.approx([0.02, 0.0])
    _, sin_capital = retornos_diarios(eq, ts, CAL)
    assert sin_capital[0] == pytest.approx(1020 / 1010 - 1)
