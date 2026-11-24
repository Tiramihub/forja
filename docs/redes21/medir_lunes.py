# ruff: noqa: E501
"""Tabla de la fase 21: Caporale y Plastun (2017), largo en BitCoin el lunes y cierre al final del
día, en BTC antes del 2022-01-01 (descubrimiento del cripto), con el calendario de 7 días
(ADR-0067). Descriptivo (la puerta de inferencia del paso 0 está cerrada).

Referencia (ADR-0005, la regla es de un solo lado): el rendimiento medio de todos los días de la
semana con la misma operación (abrir a las 00:00 UTC y cerrar a las 24:00), con los mismos costes.
Usa el motor y el grafo `grafos/caporale-plastun-lunes.json`. Cada medida va al registro.

Uso: uv run python docs/redes21/medir_lunes.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy import stats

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

GRAFO = RAIZ / "docs" / "redes21" / "grafos" / "caporale-plastun-lunes.json"
DESDE = np.datetime64("2017-09-01T00:00", "ns").astype(np.int64)
HASTA = np.datetime64("2022-01-01T00:00", "ns").astype(np.int64)


def main() -> int:
    almacen = Almacen(raiz_almacen())
    s = "BTCUSDT"
    ficha = fichas_ejemplo()[s]
    ds = elegir_dataset(almacen, s, None)
    t = almacen.leer(ds.dataset_id, s, "M1")
    ts = t.column("ts").to_numpy()
    t = t.filter((ts >= DESDE) & (ts < HASTA))
    sp = max(1.0, round(float(np.median(t.column("close").to_numpy())) * SPREAD_RELATIVO / ficha.punto))
    m = construir(t, "M1", "D1", ficha, divisa_cuenta=ficha.divisa_beneficio, spread_puntos=sp, siete_dias=True)
    g = cargar_fichero(GRAFO)
    # El día de cada barra: apertura → apertura siguiente (lo que gana una operación de un día).
    o = m.barra.o
    dia_r = np.r_[o[1:] / o[:-1] - 1.0, np.nan]
    dsem = m.barra.dia_semana
    coste_dia = ficha.comision / 100.0 + sp * ficha.punto / float(np.median(o))  # comisión % + diferencial
    filas = []
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        for sin_costes in (True, False):
            cfg = Config(sin_costes=sin_costes)
            r = ejecutar(g, m, cfg)
            op = r.operaciones
            col = {c: op.column(c).to_numpy() for c in op.column_names}
            bruto = (col["precio_salida"] - col["precio_entrada"]) / col["precio_entrada"]
            coste = (col["comision"] - col["swap"]) / (col["precio_entrada"] * col["lotes"] * ficha.contrato)
            neto = bruto - (0.0 if sin_costes else coste)
            # Referencia: todos los días con la misma operación (y los mismos costes).
            ref = dia_r[np.isfinite(dia_r)] - (0.0 if sin_costes else coste_dia)
            otros = dia_r[np.isfinite(dia_r) & (dsem != 0)] - (0.0 if sin_costes else coste_dia)
            p = float(stats.ttest_ind(neto, otros, equal_var=False, alternative="greater").pvalue)
            fila = {"sin_costes": sin_costes, "operaciones": int(op.num_rows),
                    "media_lunes_pct": 100 * float(neto.mean()), "acierto": float((neto > 0).mean()),
                    "media_todos_los_dias_pct": 100 * float(ref.mean()),
                    "media_otros_dias_pct": 100 * float(otros.mean()), "p_lunes_frente_a_otros": p,
                    "neto_acumulado_pct": 100 * float(np.prod(1 + neto) - 1)}  # fmt: skip
            filas.append(fila)
            print(fila, flush=True)
            reg.registrar(Prueba(
                hash_logica=hash_logica(g), hash_familia=hash_familia(g), dataset_id=ds.dataset_id,
                simbolo=s, timeframe="D1", tramo="is", desde=ts_a_iso(int(DESDE)), hasta=ts_a_iso(int(HASTA)),
                tipo="backtest", cuenta_seleccion=False,
                params=params_de(g) | {"redes21.sin_costes": sin_costes, "redes21.siete_dias": True},
                costes_hash=costes_de(ficha, cfg).hash, semilla=0,
                metricas={k: v for k, v in fila.items() if k != "sin_costes"},
                manifiesto_ruta="docs/redes21/lunes.json",
            ))  # fmt: skip
    (RAIZ / "docs" / "redes21" / "lunes.json").write_text(json.dumps(filas, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
