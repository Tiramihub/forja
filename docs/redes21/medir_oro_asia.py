# ruff: noqa: E501
"""Tabla de la fase 21: Wei (2026, SSRN 7257240), «la sesión de Asia hace el 77 % del rendimiento del
oro y es positiva todos los años» (de 2024-07 a 2026-08). Se mide su lectura directa, largo en oro de
00:00 a 08:00 UTC (grafo `grafos/wei-oro-asia.json`), en el descubrimiento del oro (de 2003-05 a
2018-01-01), años que el autor no vio. Su estrategia de momentum entre sesiones tiene dos lecturas
(qué sesión predice cuál) y no se monta. Descriptivo.

Costes de la ficha: diferencial de las velas bid/ask, comisión 0,005 % ida y vuelta; no cruza el
cierre diario (17:00 de Nueva York), así que no paga financiación.

Referencia (ADR-0005): las otras tenencias de 8 horas (16 barras M30 seguidas, sin huecos) que
empiezan a otra media hora del día y no cruzan el cierre diario, con el mismo modelo de costes.

Uso: uv run python docs/redes21/medir_oro_asia.py
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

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

GRAFO = RAIZ / "docs" / "redes21" / "grafos" / "wei-oro-asia.json"
HASTA = np.datetime64("2018-01-01T00:00", "ns").astype(np.int64)
NY = ZoneInfo("America/New_York")
K = 16


def hhmm(ts: np.ndarray, zona=UTC) -> np.ndarray:
    return np.array(
        [datetime.fromtimestamp(int(x) / 1e9, UTC).astimezone(zona).strftime("%H:%M") for x in ts]
    )


def main() -> int:
    almacen = Almacen(raiz_almacen())
    s = "XAUUSD"
    ficha = fichas_ejemplo()[s]
    ds = elegir_dataset(almacen, s, None)
    t = almacen.leer(ds.dataset_id, s, "M1")
    t = t.filter(t.column("ts").to_numpy() < HASTA)
    m = construir(t, "M1", "M30", ficha, divisa_cuenta=ficha.divisa_beneficio)
    desde = ts_a_iso(int(m.barra.ts[0]))
    g = cargar_fichero(GRAFO)
    res = {}
    for sin_costes in (True, False):
        op = ejecutar(g, m, Config(sin_costes=sin_costes)).operaciones
        col = {c: op.column(c).to_numpy() for c in op.column_names}
        ok = (hhmm(col["entrada_ts"]) == "00:00") & (hhmm(col["salida_ts"]) == "08:00")
        pe, ps = col["precio_entrada"], col["precio_salida"]
        coste = (col["comision"] - col["swap"]) / (pe * col["lotes"] * ficha.contrato)
        neto = ((ps - pe) / pe - (0.0 if sin_costes else coste))[ok]
        res[sin_costes] = (neto, col["entrada_ts"][ok], int(op.num_rows - ok.sum()))
    neto_b, ent_b, _ = res[True]
    bruto_ano = Counter()
    for x, v in zip(ent_b, neto_b, strict=True):
        bruto_ano[ts_a_iso(int(x))[:4]] += v
    neto, ent, fuera = res[False]
    # referencia: tenencias de 8 h a otras horas, sin huecos ni cruzar las 17:00 de Nueva York
    o, ao, ts = m.barra.o, m.barra.ao, m.barra.ts
    h_utc, h_ny = hhmm(ts), hhmm(ts, NY)
    cruza = np.r_[
        False, (h_ny[1:] >= "17:00") & (h_ny[:-1] < "17:00")
    ]  # la barra i abre tras el cierre diario
    cum = np.cumsum(cruza)
    ref = []
    for i in range(len(ts) - K):
        j = i + K
        if h_utc[i] == "00:00" or ts[j] - ts[i] != K * 1800 * 10**9 or cum[j] != cum[i]:
            continue
        ref.append((o[j] - ao[i]) / ao[i] - ficha.comision / 100.0)
    ref = np.array(ref)
    p = float(stats.ttest_ind(neto, ref, equal_var=False, alternative="greater").pvalue)
    anos = Counter()
    suma = Counter()
    for x, v in zip(ent, neto, strict=True):
        a = ts_a_iso(int(x))[:4]
        anos[a] += 1
        suma[a] += v
    fila = {"simbolo": s, "regla": "wei-oro-asia", "desde": desde, "hasta": ts_a_iso(int(HASTA)),
            "operaciones": len(neto), "operaciones_fuera_de_hora": fuera,
            "media_sin_costes_pct": 100 * float(neto_b.mean()), "media_con_costes_pct": 100 * float(neto.mean()),
            "acierto_con_costes": float((neto > 0).mean()),
            "sharpe_anual_sin_costes": float(np.sqrt(252) * neto_b.mean() / neto_b.std(ddof=1)),
            "sharpe_anual_con_costes": float(np.sqrt(252) * neto.mean() / neto.std(ddof=1)),
            "referencia_media_pct": 100 * float(ref.mean()), "referencia_n": len(ref),
            "p_regla_frente_a_referencia": p, "acumulado_con_costes_pct": 100 * float(np.prod(1 + neto) - 1),
            "por_ano_sin_costes_pct": {a: round(100 * bruto_ano[a], 2) for a in sorted(bruto_ano)},
            "por_ano_con_costes_pct": {a: round(100 * suma[a], 2) for a in sorted(anos)}}  # fmt: skip
    print(json.dumps(fila, indent=1))
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        for sin_costes in (True, False):
            reg.registrar(Prueba(
                hash_logica=hash_logica(g), hash_familia=hash_familia(g), dataset_id=ds.dataset_id,
                simbolo=s, timeframe="M30", tramo="is", desde=desde, hasta=ts_a_iso(int(HASTA)),
                tipo="backtest", cuenta_seleccion=False,
                params=params_de(g) | {"redes21.sin_costes": sin_costes},
                costes_hash=costes_de(ficha, Config(sin_costes=sin_costes)).hash, semilla=0,
                metricas={k: v for k, v in fila.items() if isinstance(v, int | float)},
                manifiesto_ruta="docs/redes21/oro_asia.json",
            ))  # fmt: skip
    (RAIZ / "docs" / "redes21" / "oro_asia.json").write_text(
        json.dumps(fila, indent=1), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
