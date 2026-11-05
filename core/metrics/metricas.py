"""Métricas del backtest (§7) a partir de las operaciones y de la curva de capital.

- Los retornos diarios salen de la curva de capital al cierre de cada día del bróker.
- El Sharpe usa tasa libre de riesgo cero y se anualiza con 252 (acciones, ETF e índices),
  260 (forex, metales y materias primas) o 365 (cripto). La convención va junto a la cifra.
- VaR y CVaR al 95 % son históricos, sobre los retornos diarios (ADR-0019).
"""

import math
from typing import Any

import numpy as np

from core.data.tiempo import DIA_NS, Calendario

ANUALIZACION = {
    "accion": 252,
    "etf": 252,
    "indice": 252,
    "forex": 260,
    "metal": 260,
    "materia_prima": 260,
    "cripto": 365,
}
DIAS_SEMANA = ("lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo")


def _p_t(t: float, gl: int) -> float:
    """p bilateral de una t de Student (función beta incompleta regularizada)."""
    if gl <= 0 or not math.isfinite(t):
        return float("nan")
    x = gl / (gl + t * t)
    return _beta_inc(gl / 2.0, 0.5, x)


def _beta_inc(a: float, b: float, x: float) -> float:
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    ln = (
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    )
    if x < (a + 1) / (a + b + 2):
        return math.exp(ln) * _cf(a, b, x) / a
    return 1.0 - math.exp(ln) * _cf(b, a, 1 - x) / b


def _cf(a: float, b: float, x: float) -> float:
    """Fracción continua de la beta incompleta (Numerical Recipes, betacf)."""
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1.0 + aa / c if abs(c) > 1e-300 else 1e-300
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1.0 + aa / c if abs(c) > 1e-300 else 1e-300
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-12:
            break
    return h


def _f(x: float) -> float | None:
    return float(x) if math.isfinite(x) else None


def _rachas(gana: np.ndarray) -> tuple[int, int]:
    mejor = peor = actual = 0
    signo = None
    for g in gana:
        actual = actual + 1 if g == signo else 1
        signo = g
        if g:
            mejor = max(mejor, actual)
        else:
            peor = max(peor, actual)
    return mejor, peor


def _drawdown(eq: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    pico = np.maximum.accumulate(eq)
    return eq - pico, (eq - pico) / pico


def _duracion_max(eq: np.ndarray, ts: np.ndarray) -> int:
    """Mayor tiempo (en días) entre un máximo de la curva y su recuperación."""
    pico = np.maximum.accumulate(eq)
    nuevo = np.flatnonzero(eq >= pico)
    if len(nuevo) == 0:
        return 0
    marcas = np.r_[ts[nuevo], ts[-1]]
    return int(np.max(np.diff(marcas)) // DIA_NS) if len(marcas) > 1 else 0


def _curtosis_robusta(x: np.ndarray) -> float:
    """Curtosis por octiles de Moors (≈1,23 en una normal), insensible a la cola extrema."""
    if len(x) < 8:
        return float("nan")
    e = np.percentile(x, [12.5, 25, 37.5, 62.5, 75, 87.5])
    den = e[4] - e[1]
    return float(((e[5] - e[3]) + (e[2] - e[0])) / den) if den else float("nan")


def retornos_diarios(
    eq: np.ndarray,
    ts: np.ndarray,
    cal: Calendario,
    capital: float | None = None,
    dia: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """(día del bróker, retorno) a partir de la curva de capital por barra. El primer día
    se mide contra el capital inicial (si no se da, contra la primera barra). `dia`, si se
    da, es el día del bróker de cada `ts` ya calculado (el de la serie del mercado). NaN en los
    días que empiezan con el capital agotado."""
    if len(eq) == 0:
        return np.array([], np.int64), np.array([])
    dia = cal.dia(ts) if dia is None else dia
    fin = np.r_[np.flatnonzero(dia[1:] != dia[:-1]), len(dia) - 1]
    cierre = eq[fin]
    previo = np.r_[eq[0] if capital is None else capital, cierre[:-1]]
    # Sobre un capital negativo o nulo no hay retorno: dividir daría una pérdida como ganancia.
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where(previo > 0, cierre / previo - 1.0, np.nan)
    return dia[fin], r


def calcular(
    operaciones: Any,
    equity: np.ndarray,
    equity_ts: np.ndarray,
    *,
    capital: float,
    clase: str,
    calendario: Calendario,
    ts_base: np.ndarray | None = None,
    dia_equity: np.ndarray | None = None,
) -> dict[str, Any]:
    """Todas las métricas de §7. `dia_equity`: el día del bróker de cada punto de la curva,
    si ya se tiene (evita recalcularlo en cada combinación de una optimización)."""
    ops = operaciones
    neto = ops.column("neto").to_numpy() if ops.num_rows else np.array([])
    r_mult = ops.column("r").to_numpy() if ops.num_rows else np.array([])
    eq = np.asarray(equity, np.float64)
    ts = np.asarray(equity_ts, np.int64)
    n = len(neto)
    anual = ANUALIZACION[clase]
    final = float(eq[-1]) if len(eq) else capital
    anios = (ts[-1] - ts[0]) / (365.25 * DIA_NS) if len(ts) > 1 else 0.0

    _, rd = retornos_diarios(eq, ts, calendario, capital, dia_equity)
    rd = rd[np.isfinite(rd)]
    dd_dinero, dd_pct = _drawdown(eq) if len(eq) else (np.array([0.0]), np.array([0.0]))
    max_dd_pct = abs(float(dd_pct.min())) * 100 if len(dd_pct) else 0.0  # sin «-0,00»
    max_dd = float(-dd_dinero.min()) if len(dd_dinero) else 0.0
    cagr = ((final / capital) ** (1 / anios) - 1) * 100 if anios > 0 and final > 0 else float("nan")
    media_d, sd_d = (float(rd.mean()), float(rd.std(ddof=1))) if len(rd) > 1 else (0.0, 0.0)
    abajo = rd[rd < 0]
    sd_abajo = float(np.sqrt(np.mean(np.minimum(rd, 0.0) ** 2))) if len(rd) else 0.0

    met: dict[str, Any] = {}
    met["rentabilidad"] = {
        "beneficio_neto": float(final - capital),
        "retorno_total_pct": (final / capital - 1) * 100,
        "cagr_pct": _f(cagr),
        "por_anio": _por_periodo(ops, "%Y"),
        "por_mes": _por_periodo(ops, "%Y-%m"),
    }
    var95 = float(-np.percentile(rd, 5)) * 100 if len(rd) >= 20 else float("nan")
    cola = rd[rd <= np.percentile(rd, 5)] if len(rd) >= 20 else np.array([])
    met["riesgo"] = {
        "max_dd_pct": max_dd_pct,
        "max_dd_dinero": max_dd,
        "duracion_peor_dd_dias": _duracion_max(eq, ts) if len(eq) else 0,
        "ulcer_index": float(np.sqrt(np.mean((dd_pct * 100) ** 2))) if len(dd_pct) else 0.0,
        "volatilidad_anual_pct": sd_d * math.sqrt(anual) * 100,
        "peor_dia_pct": float(rd.min()) * 100 if len(rd) else None,
        "peor_mes_dinero": _peor_mes(ops),
        "var_95_diario_pct": _f(var95),
        "cvar_95_diario_pct": _f(float(-cola.mean()) * 100) if len(cola) else None,
    }
    ganancias, perdidas = neto[neto > 0], neto[neto < 0]
    pf = float(ganancias.sum() / -perdidas.sum()) if len(perdidas) else float("inf")
    r_ok = r_mult[np.isfinite(r_mult)]
    met["ratios"] = {
        "sharpe": _f(media_d / sd_d * math.sqrt(anual)) if sd_d > 0 else None,
        "sharpe_convencion": f"retornos diarios, rf = 0, anualizado con {anual}",
        "sortino": _f(media_d / sd_abajo * math.sqrt(anual)) if sd_abajo > 0 else None,
        "calmar": _f(cagr / max_dd_pct) if max_dd_pct > 0 else None,
        "mar": _f(cagr / max_dd_pct) if max_dd_pct > 0 else None,
        "profit_factor": _f(pf),
        "recovery_factor": _f((final - capital) / max_dd) if max_dd > 0 else None,
        "sqn": _f(math.sqrt(len(r_ok)) * r_ok.mean() / r_ok.std(ddof=1))
        if len(r_ok) > 1 and r_ok.std(ddof=1) > 0
        else None,
    }
    met["ratios"]["dias_con_perdida"] = len(abajo)

    duracion = (
        (ops.column("salida_ts").to_numpy() - ops.column("entrada_ts").to_numpy()) / 3600e9
        if n
        else np.array([])
    )
    mejor, peor = _rachas(neto > 0)
    met["operaciones"] = {
        "numero": n,
        "acierto_pct": float((neto > 0).mean()) * 100 if n else None,
        "ganancia_media": _f(float(ganancias.mean())) if len(ganancias) else None,
        "perdida_media": _f(float(perdidas.mean())) if len(perdidas) else None,
        "ratio_ganancia_perdida": _f(float(ganancias.mean() / -perdidas.mean()))
        if len(ganancias) and len(perdidas)
        else None,
        "expectativa": _f(float(neto.mean())) if n else None,
        "expectativa_r": _f(float(r_ok.mean())) if len(r_ok) else None,
        "mejor": _f(float(neto.max())) if n else None,
        "peor": _f(float(neto.min())) if n else None,
        "racha_ganadora_max": mejor,
        "racha_perdedora_max": peor,
        "duracion_media_horas": _f(float(duracion.mean())) if n else None,
        "exposicion_pct": _exposicion(ops, ts_base) if ts_base is not None and n else None,
    }
    met["estabilidad"] = _estabilidad(eq, neto, ops)
    t = (
        float(neto.mean() / (neto.std(ddof=1) / math.sqrt(n)))
        if n > 1 and neto.std() > 0
        else float("nan")
    )
    met["distribucion"] = {
        "asimetria": _f(_asimetria(neto)),
        "curtosis_exceso": _f(_curtosis(neto)),
        "curtosis_robusta_moors": _f(_curtosis_robusta(neto)),
        "t_expectativa": _f(t),
        "p_valor": _f(_p_t(t, n - 1)) if n > 1 else None,
        "p1_operaciones": _f(float(np.percentile(neto, 1))) if n else None,
    }
    met["desgloses"] = _desgloses(ops, calendario)
    met["mae_mfe"] = _mae_mfe(ops)
    return met


def _asimetria(x: np.ndarray) -> float:
    if len(x) < 3 or x.std() == 0:
        return float("nan")
    z = (x - x.mean()) / x.std()
    return float(np.mean(z**3))


def _curtosis(x: np.ndarray) -> float:
    if len(x) < 4 or x.std() == 0:
        return float("nan")
    z = (x - x.mean()) / x.std()
    return float(np.mean(z**4) - 3.0)


def _mes_salida(ops: Any, formato: str) -> np.ndarray:
    ts = ops.column("salida_ts").to_numpy().astype("datetime64[ns]")
    unidad = "datetime64[Y]" if formato == "%Y" else "datetime64[M]"
    claves: np.ndarray = ts.astype(unidad).astype(str)
    return claves


def _por_periodo(ops: Any, formato: str) -> dict[str, float]:
    if not ops.num_rows:
        return {}
    clave = _mes_salida(ops, formato)
    neto = ops.column("neto").to_numpy()
    return {str(k): float(neto[clave == k].sum()) for k in sorted(set(clave.tolist()))}


def _peor_mes(ops: Any) -> float | None:
    meses = _por_periodo(ops, "%Y-%m")
    return min(meses.values()) if meses else None


def _exposicion(ops: Any, ts_base: np.ndarray) -> float:
    """% del tiempo (en barras base) con alguna posición abierta."""
    n = len(ts_base)
    marca = np.zeros(n + 1, np.int64)
    for a, b in zip(
        ops.column("k_entrada").to_numpy(), ops.column("k_salida").to_numpy(), strict=True
    ):
        marca[a] += 1
        marca[b + 1] -= 1
    return float((np.cumsum(marca)[:n] > 0).mean()) * 100


def _estabilidad(eq: np.ndarray, neto: np.ndarray, ops: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if len(eq) > 2:
        x = np.arange(len(eq))
        r = np.corrcoef(x, eq)[0, 1] if eq.std() > 0 else float("nan")
        out["r2_curva"] = _f(float(r * r))
        pico = np.maximum.accumulate(eq)
        nuevo = np.flatnonzero(eq >= pico)
        out["estancamiento_max_barras"] = int(np.max(np.diff(np.r_[nuevo, len(eq) - 1])))
    total = neto.sum()
    anios = _por_periodo(ops, "%Y")
    out["pct_beneficio_mejor_anio"] = (
        _f(max(anios.values()) / total * 100) if anios and total > 0 else None
    )
    if len(neto) and total > 0:
        k = max(1, math.ceil(0.05 * len(neto)))
        out["pct_beneficio_5pct_mejores"] = _f(float(np.sort(neto)[-k:].sum() / total * 100))
    else:
        out["pct_beneficio_5pct_mejores"] = None
    return out


def _desgloses(ops: Any, cal: Calendario) -> dict[str, Any]:
    if not ops.num_rows:
        return {}
    ts = ops.column("entrada_ts").to_numpy()
    neto = ops.column("neto").to_numpy()
    reloj = cal.broker(ts)
    dia = (np.floor_divide(reloj, DIA_NS) + 3) % 7
    hora = (reloj % DIA_NS) // (3600 * 10**9)
    d = ops.column("direccion").to_numpy()
    mapa = np.zeros((7, 24))
    for a, b, v in zip(dia, hora, neto, strict=True):
        mapa[a, b] += v
    return {
        "por_dia_semana": {DIAS_SEMANA[k]: float(neto[dia == k].sum()) for k in range(7)},
        "por_hora_broker": {f"{h:02d}": float(neto[hora == h].sum()) for h in range(24)},
        "mapa_dia_hora": mapa.tolist(),
        "por_direccion": {
            "largo": {"numero": int((d > 0).sum()), "neto": float(neto[d > 0].sum())},
            "corto": {"numero": int((d < 0).sum()), "neto": float(neto[d < 0].sum())},
        },
    }


def _mae_mfe(ops: Any) -> dict[str, Any]:
    if not ops.num_rows:
        return {}
    mae = ops.column("mae").to_numpy()
    mfe = ops.column("mfe").to_numpy()
    d = ops.column("direccion").to_numpy()
    movido = d * (ops.column("precio_salida").to_numpy() - ops.column("precio_entrada").to_numpy())
    con_mfe = mfe > 0
    return {
        "mae_percentiles": {f"p{q}": float(np.percentile(mae, q)) for q in (50, 75, 95)},
        "mfe_percentiles": {f"p{q}": float(np.percentile(mfe, q)) for q in (50, 75, 95)},
        "suma_mfe_entre_suma_mae": _f(float(mfe.sum() / mae.sum())) if mae.sum() > 0 else None,
        "eficiencia_mfe_pct": _f(float(np.mean(movido[con_mfe] / mfe[con_mfe])) * 100)
        if con_mfe.any()
        else None,
    }


def resumen(m: dict[str, Any]) -> dict[str, Any]:
    """Las cifras que se guardan en el registro de pruebas para cada prueba."""
    return {
        "n": m["operaciones"]["numero"],
        "neto": m["rentabilidad"]["beneficio_neto"],
        "pf": m["ratios"]["profit_factor"],
        "sharpe": m["ratios"]["sharpe"],
        "sqn": m["ratios"]["sqn"],
        "max_dd_pct": m["riesgo"]["max_dd_pct"],
        "t": m["distribucion"]["t_expectativa"],
    }
