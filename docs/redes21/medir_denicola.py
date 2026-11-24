# ruff: noqa: E501
"""Tabla de la fase 21: De Nicola (2021), «contra la vela anterior, una vela» (umbral 0), en BTC y ETH,
solo antes del 2022-01-01 (el descubrimiento del cripto). Descriptivo: la puerta de inferencia del
paso 0 está cerrada.

Usa el motor de Forja y el grafo `grafos/denicola-contra-vela.json` (la única fuente de la regla).
Binance no da precio de compra: se pone el diferencial relativo de `forja papel` (0,01 %). Costes:
los de la ficha (Binance al contado, 0,2 % ida y vuelta) y, aparte, sin costes, para compararlo con
el bruto que da el autor. Cada medida va al registro.

Uso: uv run python docs/redes21/medir_denicola.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from cli.config import raiz_almacen  # noqa: E402
from core.data.almacen import Almacen  # noqa: E402
from core.data.ficha import fichas_ejemplo  # noqa: E402
from core.data.formato import ts_a_iso  # noqa: E402
from core.engine.mercado import construir  # noqa: E402
from core.engine.motor import Config, ejecutar  # noqa: E402
from core.flujos.backtest import costes_de, elegir_dataset, params_de  # noqa: E402
from core.graph.hash import hash_familia, hash_logica  # noqa: E402
from core.graph.migrar import cargar_fichero  # noqa: E402
from core.trials.registro import Prueba, Registro  # noqa: E402
from core.vivo.sesion import SPREAD_RELATIVO  # noqa: E402

GRAFO = RAIZ / "docs" / "redes21" / "grafos" / "denicola-contra-vela.json"
DESDE = np.datetime64("2017-09-01T00:00", "ns").astype(np.int64)
HASTA = np.datetime64("2022-01-01T00:00", "ns").astype(np.int64)
TFS = ("M5", "M15", "M30", "H1", "H4")  # las del autor que hay en Forja (sin 1 min, sin 2 h)


def medir(almacen: Almacen, reg: Registro, s: str, tf: str, sin_costes: bool) -> dict:
    ficha = fichas_ejemplo()[s]
    ds = elegir_dataset(almacen, s, None)
    t = almacen.leer(ds.dataset_id, s, "M1")
    ts = t.column("ts").to_numpy()
    t = t.filter((ts >= DESDE) & (ts < HASTA))
    precio = float(np.median(t.column("close").to_numpy()))
    sp = max(1.0, round(precio * SPREAD_RELATIVO / ficha.punto))
    m = construir(t, "M1", tf, ficha, divisa_cuenta=ficha.divisa_beneficio, spread_puntos=sp)
    g = cargar_fichero(GRAFO)
    cfg = Config(sin_costes=sin_costes)
    r = ejecutar(g, m, cfg)
    op = r.operaciones
    n = op.num_rows
    if n:
        col = {c: op.column(c).to_numpy() for c in op.column_names}
        d = col["direccion"].astype(float)
        bruto = d * (col["precio_salida"] - col["precio_entrada"]) / col["precio_entrada"]
        coste = (col["comision"] - col["swap"]) / (col["precio_entrada"] * col["lotes"] * ficha.contrato)
        neto = bruto - (0.0 if sin_costes else coste)
        media, acierto = float(neto.mean()), float((neto > 0).mean())
    else:
        media = acierto = float("nan")
    reg.registrar(Prueba(
        hash_logica=hash_logica(g), hash_familia=hash_familia(g), dataset_id=ds.dataset_id,
        simbolo=s, timeframe=tf, tramo="is", desde=ts_a_iso(int(DESDE)), hasta=ts_a_iso(int(HASTA)),
        tipo="backtest", cuenta_seleccion=False,
        params=params_de(g) | {"redes21.sin_costes": sin_costes, "redes21.spread_puntos": sp},
        costes_hash=costes_de(ficha, cfg).hash, semilla=0,
        metricas={"operaciones": n, "media_por_operacion": media, "acierto": acierto},
        manifiesto_ruta="docs/redes21/denicola.json",
    ))  # fmt: skip
    return {"simbolo": s, "tf": tf, "sin_costes": sin_costes, "operaciones": n,
            "media_por_operacion_pct": 100 * media, "acierto": acierto}  # fmt: skip


def main() -> int:
    almacen = Almacen(raiz_almacen())
    filas = []
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        for s in ("BTCUSDT", "ETHUSDT"):
            for tf in TFS:
                for sc in (True, False):
                    f = medir(almacen, reg, s, tf, sc)
                    filas.append(f)
                    print(f, flush=True)
    (RAIZ / "docs" / "redes21" / "denicola.json").write_text(json.dumps(filas, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
