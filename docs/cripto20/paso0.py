# ruff: noqa: E501
"""Paso 0 de la fase 20 (docs/plan-fase-20.md): costes, swap y potencia con BTC y ETH, solo con datos
anteriores al 2022-01-01. No mide ninguna regla: solo volatilidad, rango y cuentas.

Uso: uv run python docs/cripto20/paso0.py
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy import stats

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from cli.config import raiz_almacen  # noqa: E402
from core.data.almacen import Almacen  # noqa: E402
from core.flujos.backtest import elegir_dataset  # noqa: E402

FIN = np.datetime64("2022-01-01T00:00:00", "ns").astype(np.int64)
INICIO = np.datetime64("2018-01-01T00:00:00", "ns").astype(np.int64)
DIA = 86_400 * 10**9
ANIOS_CONF = 2.92  # 2022-01-01 a 2024-12-03
DIFERENCIAL = {"BTCUSDT": 0.001, "ETHUSDT": 0.001}  # 0,1 % ida y vuelta (supuesto; FXIFY no lo publica)
SWAPS = (0.10, 0.20, 0.30)  # anual sobre el nominal, cada lado (supuesto; FXIFY no lo publica)
VOL_CUENTA = 0.10  # volatilidad anual de la cuenta, de referencia
CAMBIOS_ANIO = 12  # cambios de posición al año de una regla semanal de tendencia, de referencia


def diarios(almacen: Almacen, s: str) -> dict:
    ds = elegir_dataset(almacen, s, None)
    t = almacen.leer(ds.dataset_id, s, "M1")
    ts = t.column("ts").to_numpy().astype(np.int64)
    c = t.column("close").to_numpy()
    m = (ts >= INICIO) & (ts < FIN)
    ts, c = ts[m], c[m]
    dia = ts // DIA  # día UTC
    ult = np.r_[dia[1:] != dia[:-1], True]
    cierre = c[ult]
    r = np.diff(np.log(cierre))
    return {"dias": len(r), "vol_diaria": float(r.std()), "vol_anual_365": float(r.std() * math.sqrt(365)),
            "curtosis_exceso": float(stats.kurtosis(r)), "peor_dia": float(r.min()),
            "dias_mas_10pc": int((np.abs(r) > 0.10).sum())}


def main() -> int:
    almacen = Almacen(raiz_almacen())
    d = {s: diarios(almacen, s) for s in ("BTCUSDT", "ETHUSDT")}
    out: dict = {"activos": d, "anios_confirmacion": ANIOS_CONF}
    # Potencia con la aproximación de la fase 18: estadístico ≈ Sharpe × √años, p < 0,01 a una cola.
    z = stats.norm.ppf(0.99)
    out["potencia"] = {f"{sr}": round(float(1 - stats.norm.cdf(z - sr * math.sqrt(ANIOS_CONF))), 3) for sr in (0.5, 1.0, 1.37, 1.5, 2.0)}
    out["sharpe_50_80"] = [round(z / math.sqrt(ANIOS_CONF), 2), round((z + stats.norm.ppf(0.8)) / math.sqrt(ANIOS_CONF), 2)]
    # Lo que se lleva el coste a una cuenta con VOL_CUENTA: el nominal medio es VOL_CUENTA / vol del activo.
    costes = {}
    for s, x in d.items():
        nominal = VOL_CUENTA / x["vol_anual_365"]
        por_swap = {f"{sw:.0%}": round(sw * nominal / VOL_CUENTA, 3) for sw in SWAPS}  # Sharpe que resta
        dif = round(CAMBIOS_ANIO * 2 * DIFERENCIAL[s] * nominal / VOL_CUENTA, 3)
        costes[s] = {"nominal_sobre_capital": round(nominal, 3), "sharpe_que_resta_el_swap": por_swap,
                     "sharpe_que_resta_el_diferencial": dif}
    out["costes"] = costes
    # Las reglas de FXIFY Crypto: sin límite de tiempo, +9 % antes de −6 % (aproximación de Brown con deriva).
    def p_pasa(sharpe: float, vol: float) -> float:
        k = 2 * sharpe / vol
        return (1 - math.exp(-0.06 * k)) / (1 - math.exp(-0.15 * k)) if k > 0 else 0.06 / 0.15
    out["fxify_p_pasa_9_antes_de_6"] = {f"S{s}_vol{v:.0%}": round(p_pasa(s, v), 3) for s in (0.0, 0.5, 1.0, 1.5) for v in (0.05, 0.10, 0.20)}
    (RAIZ / "docs" / "cripto20" / "paso0.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
