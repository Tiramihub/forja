"""Escribe el reporte de validación de cada plantilla de la biblioteca (plan de la Fase 4, §6,
respuesta 8) en `core/blueprint/reportes/<id>.json`.

- Sobre **series sintéticas**: un paseo aleatorio y el mismo con deriva alcista, en M15 y tres
  años, para XAUUSD y EURUSD (con sus fichas, así que con costes).
- Con un **almacén y un registro aparte**, en una carpeta temporal: no toca el almacén ni el
  registro del usuario ni le enseña ningún activo real (sería sesgo de selección).
- Con la suite completa de siempre (`forja validar`), sin la configuración rápida.

    uv run python scripts/reportes_plantillas.py [--solo base] [--procesos N]

Una plantilla no es una estrategia que funcione: el reporte enseña lo frágil que es.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pyarrow as pa

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import core  # noqa: E402
from core.blueprint.plantillas import REPORTES, plantillas  # noqa: E402
from core.data.almacen import Almacen  # noqa: E402
from core.graph.hash import hash_completo  # noqa: E402

T0 = 1_577_836_800 * 10**9  # 2020-01-01 UTC
M15 = 15 * 60 * 10**9
DIAS = 3 * 365
PRECIO = {"XAUUSD": (1800.0, 0.0009), "EURUSD": (1.10, 0.0004)}  # inicio y volatilidad por barra
SERIES = {
    "paseo": {"deriva": 0.0, "semilla": 11},
    "deriva": {"deriva": 0.4, "semilla": 12},  # en desviaciones por año, alcista
}


def tabla(simbolo: str, deriva: float, semilla: int) -> pa.Table:
    """Paseo aleatorio lognormal en M15, solo de lunes a viernes, con bid y ask."""
    inicio, vol = PRECIO[simbolo]
    ts = T0 + np.arange(96 * DIAS) * M15
    dia = (ts // (86_400 * 10**9) + 3) % 7  # 0 = lunes
    ts = ts[dia < 5]
    n = len(ts)
    rng = np.random.Generator(np.random.PCG64(semilla))
    paso = deriva * vol * np.sqrt(96 * 260) / (96 * 260)
    c = inicio * np.exp(np.cumsum(rng.normal(paso, vol, n)))
    o = np.r_[c[0], c[:-1]]
    r = np.abs(rng.normal(0, vol / 2, n)) * c
    h, lo = np.maximum(o, c) + r, np.minimum(o, c) - r
    sp = 0.3 if simbolo == "XAUUSD" else 0.00012
    return pa.table(
        {
            "ts": ts, "open": o, "high": h, "low": lo, "close": c,
            "ask_open": o + sp, "ask_high": h + sp, "ask_low": lo + sp, "ask_close": c + sp,
            "tick_volume": np.ones(n),
        }
    )  # fmt: skip


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--solo", choices=["base", "referencia"])
    p.add_argument("--procesos", type=int)
    p.add_argument("--id", nargs="*", help="solo estas plantillas (p. ej. ref-44_pausa_noticias)")
    args = p.parse_args()
    REPORTES.mkdir(parents=True, exist_ok=True)
    elegidas = [x for x in plantillas() if (args.solo is None or x.origen == args.solo)
                and (not args.id or x.id in args.id)]  # fmt: skip
    # El calendario de noticias (fase 8): solo horas de eventos, ningún precio. Sin él, las
    # plantillas con la pausa por noticias no compilarían en el almacén sintético.
    calendario = Path(os.environ.get("FORJA_DATA_STORE") or RAIZ / "data_store") / "calendario"
    with tempfile.TemporaryDirectory(prefix="forja-plantillas-") as tmp:
        raiz = Path(tmp)
        entorno = {**os.environ, "FORJA_DATA_STORE": "", "PYTHONIOENCODING": "utf-8"}
        for serie, cfg in SERIES.items():
            for simbolo in PRECIO:
                almacen = raiz / serie
                Almacen(almacen).escribir(
                    {(simbolo, "M15"): tabla(simbolo, cfg["deriva"], cfg["semilla"])},
                    fuente="csv",
                    nota=f"Sintético para los reportes de plantillas: {serie}",
                )
                if calendario.exists() and not (almacen / "calendario").exists():
                    import shutil

                    shutil.copytree(calendario, almacen / "calendario")
        for pl in elegidas:
            simbolo = pl.grafo.simbolo_por_defecto or "XAUUSD"
            fichero = raiz / f"{pl.id}.json"
            fichero.write_text(pl.grafo.model_dump_json(exclude_none=True), encoding="utf-8")
            resultado: dict[str, object] = {}
            for serie in SERIES:
                entorno["FORJA_DATA_STORE"] = str(raiz / serie)
                orden = ["uv", "run", "forja", "validar", str(fichero), "--data", simbolo,
                         "--activos", simbolo, "--semilla", "1"]  # fmt: skip
                if args.procesos:
                    orden += ["--procesos", str(args.procesos)]
                print(f"{pl.id} · {serie}", flush=True)
                subprocess.run(orden, cwd=RAIZ, env=entorno, capture_output=True, check=False)
                carpetas = sorted((raiz / serie / "resultados").glob("validacion-*"),
                                  key=lambda d: d.stat().st_mtime)  # fmt: skip
                if not carpetas:
                    resultado[serie] = {"error": "la validación no dejó resultado"}
                    continue
                inf = json.loads((carpetas[-1] / "informe.json").read_text(encoding="utf-8"))
                resultado[serie] = {
                    "veredicto": inf.get("veredicto"),
                    "explicacion": inf.get("explicacion"),
                    "capas": [
                        {k: c.get(k) for k in ("nombre", "estado", "explicacion")}
                        for c in inf.get("capas", [])
                    ],
                }
                for d in carpetas:  # cada plantilla, con su carpeta limpia
                    os.replace(d, raiz / f"hecho-{serie}-{pl.id}-{d.name}")
            (REPORTES / f"{pl.id}.json").write_text(
                json.dumps(
                    {
                        "plantilla": pl.id,
                        # Si el grafo cambia, el reporte ya no es suyo (la prueba lo detecta).
                        "hash_completo": hash_completo(pl.grafo),
                        "simbolo": simbolo,
                        "series": resultado,
                        "datos": f"sintéticos: {DIAS} días de M15, paseo aleatorio y con deriva",
                        "registro": "aparte (no cuenta en el registro del usuario)",
                        "motor": core.MOTOR_VERSION,
                        "forja": core.__version__,
                        "escrito": datetime.now(UTC).strftime("%Y-%m-%d"),
                        "aviso": "Validación sobre series sintéticas: enseña lo frágil que es "
                        "la plantilla; para un mercado real, valídala con sus datos.",
                    },
                    indent=2,
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
