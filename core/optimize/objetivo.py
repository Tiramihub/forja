"""Función objetivo con restricciones duras (§8). Quien no cumple una restricción puntúa 0."""

import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

Metrica = Literal["sharpe", "profit_factor", "retorno_dd", "sqn", "compuesto"]


class Objetivo(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    metrica: Metrica = "sharpe"
    min_operaciones: int = 30
    max_dd_pct: float | None = None
    min_pf: float | None = None
    # Compuesto: las operaciones a partir de las que deja de penalizar por pocas.
    operaciones_referencia: int = 100

    def puntuar(self, m: dict[str, Any]) -> float:
        n = m["operaciones"]["numero"]
        dd = m["riesgo"]["max_dd_pct"]
        ratios = m["ratios"]
        pf = ratios.get("profit_factor")
        if n < self.min_operaciones:
            return 0.0
        if self.max_dd_pct is not None and dd > self.max_dd_pct:
            return 0.0
        if self.min_pf is not None and (pf is None or pf < self.min_pf):
            return 0.0
        valor = {
            "sharpe": ratios.get("sharpe"),
            "profit_factor": pf,
            "retorno_dd": ratios.get("calmar"),
            "sqn": ratios.get("sqn"),
            "compuesto": ratios.get("sharpe"),
        }[self.metrica]
        if valor is None or not math.isfinite(valor):
            return 0.0
        if self.metrica == "compuesto":
            # Sharpe penalizado por pocas operaciones y por el drawdown (como el Auto-Pro).
            valor *= min(1.0, n / self.operaciones_referencia) * max(0.0, 1.0 - dd / 100.0)
        return float(valor)
