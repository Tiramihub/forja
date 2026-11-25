"""Fase 22: paridad real de la CRT (A y B) con el Strategy Tester, en un periodo con al menos 100
operaciones (`docs/plan-fase-22.md`, §1): XAUUSD D1 del bróker (MetaQuotes-Demo), solo el tester en
local, con los criterios de §11. MT5 tiene que estar cerrado.

Uso: uv run python docs/fase22/paridad_crt.py [--desde 2016-01-01] [--hasta 2025-12-31]
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from cli.config import raiz_almacen  # noqa: E402
from core.flujos.paridad import paridad_estrategia  # noqa: E402
from core.graph.migrar import cargar_fichero  # noqa: E402
from core.trials.registro import Registro  # noqa: E402

GRAFOS = RAIZ / "docs" / "redes21" / "grafos"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--desde", default="2016-01-01")
    ap.add_argument("--hasta", default="2025-12-31")
    ap.add_argument("--barras", type=int, default=4_500_000)
    a = ap.parse_args()
    raiz = Path(raiz_almacen())
    filas = {}
    with Registro(raiz / "forja.sqlite") as reg:
        for lectura in ("a", "b"):
            g = cargar_fichero(GRAFOS / f"crt-oro-d1-{lectura}.json")
            p = paridad_estrategia(g, "XAUUSD", date.fromisoformat(a.desde),
                                   date.fromisoformat(a.hasta), raiz=raiz, registro=reg,
                                   barras=a.barras)  # fmt: skip
            r = p.resultado
            filas[lectura] = {"n_mt5": r.n_mt5, "n_motor": r.n_motor,
                              "coincidencia_pct": r.pct_coincidencia, "neto_motor": r.neto_motor,
                              "neto_mt5": r.neto_mt5, "pasa": r.pasa,
                              "primera_divergencia": str(r.primera_divergencia)}  # fmt: skip
            print(lectura, filas[lectura], flush=True)
    (RAIZ / "docs" / "fase22" / "paridad_crt.json").write_text(
        json.dumps({"desde": a.desde, "hasta": a.hasta, "lecturas": filas}, indent=1,
                   ensure_ascii=False) + "\n", encoding="utf-8")  # fmt: skip
    return 0 if all(f["pasa"] and f["n_mt5"] >= 100 for f in filas.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
