"""La API de Forja sobre un almacén sintético, para las pruebas de Playwright de punta a punta
(plan de la Fase 4, paso 9). La arranca `web/playwright.config.ts`; también vale a mano:

    uv run python scripts/e2e_api.py --puerto 8799

- Un almacén nuevo en una carpeta temporal, con XAUUSD en M15 (paseo aleatorio de
  `scripts/almacen_sintetico.py`): nada toca el almacén ni el registro del usuario.
- Todos los trabajos son los de siempre (el comando del CLI), salvo la **paridad, simulada**: sin
  MetaTrader en la CI, copia el resultado de una paridad real medida en el Strategy Tester
  (`tests/fixtures/paridad_e2e/`). La pantalla que la enseña es la misma.
"""

import argparse
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]
FIXTURE = RAIZ / "tests" / "fixtures" / "paridad_e2e"


def paridad_simulada(opciones: dict[str, Any], progreso: Any) -> dict[str, Any]:
    """El resultado de una paridad real (XAUUSD H1, 2025-01 a 2025-06, 145 de 145 posiciones),
    copiado al almacén de la prueba."""
    import json
    import os

    raiz = Path(os.environ["FORJA_DATA_STORE"])
    destino = raiz / "resultados" / "paridad-e2e"
    if not destino.exists():
        shutil.copytree(FIXTURE, destino)
    p = json.loads((destino / "paridad.json").read_text(encoding="utf-8"))
    return {
        "carpeta": "resultados/paridad-e2e",
        "pasa": p.get("pasa", True),
        "pct_coincidencia": p.get("pct_coincidencia"),
        "dif_neto_pct": p.get("dif_neto_pct"),
        "primera_divergencia": p.get("primera_divergencia"),
        "avisos": ["Paridad simulada para las pruebas: es la copia de una medida real en MT5."],
    }


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--puerto", type=int, default=8799)
    args = p.parse_args()
    sys.path.insert(0, str(RAIZ))

    import uvicorn

    from api.app import crear_app
    from scripts.almacen_sintetico import crear
    from workers.cola import Tarea
    from workers.tareas import TAREAS

    raiz = Path(tempfile.mkdtemp(prefix="forja-e2e-"))
    crear(raiz, dias=400)
    tareas = TAREAS | {"paridad": Tarea("scripts.e2e_api:paridad_simulada", pesada=True)}
    print(f"almacén de la prueba: {raiz}", flush=True)
    try:
        uvicorn.run(
            crear_app(raiz, tareas, web=None),
            host="127.0.0.1",
            port=args.puerto,
            log_level="warning",
        )
    finally:
        shutil.rmtree(raiz, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
