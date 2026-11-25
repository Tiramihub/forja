# ruff: noqa: E501
"""Tabla de la fase 21: la deriva nocturna del S&P 500 y del Nasdaq 100 (CFD de Dukascopy, ES y NQ),
en el descubrimiento de índices (de 2011-09, el primer dato, a 2018-01-01). Descriptivo: la puerta de
inferencia del paso 0 está cerrada.

Tres reglas, cada una con su grafo en `grafos/` (largo, sin stop, M30, reloj de Nueva York):
- `ccg-noche`: del cierre (16:00) a la apertura (9:30). Cooper, Cliff y Gulen (2008). Sale con
  `salida.senal_contraria` (la barra de las 9:00 da la señal).
- `nyfed-deriva-2a3`: de 2:00 a 3:00. Boyarchenko, Larsen y Whelan (Fed de Nueva York, sr917, 2020).
- `nyfed-deriva-130a330`: de 1:30 a 3:30. La variante de los mismos autores.

Costes de la ficha (clase «índice»): diferencial de las velas bid/ask, comisión 0,005 % ida y
vuelta y financiación de los largos al 5,5 % anual en el cierre diario de las 17:00 (la noche la paga;
la hora de las 2:00 no).

Referencia (ADR-0005, reglas de un solo lado), con el mismo modelo de costes y en el mismo tramo:
- noche: la sesión de día (9:30 a 16:00), que es lo que el estudio compara;
- horas: todas las demás tenencias de la misma duración que empiezan a la misma media hora del reloj
  y no cruzan las 17:00.

**Ojo con los datos:** el CFD de Dukascopy no cotiza de noche en buena parte de 2011-2017 (en 2012,
solo de 9:30 a 16:30; en 2016, de 2:00 a 16:30). Solo cuentan las operaciones que entran y salen a
la hora exacta de la regla; las demás se cuentan aparte y se descartan.

Uso: uv run python docs/redes21/medir_noche.py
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

GRAFOS = RAIZ / "docs" / "redes21" / "grafos"
HASTA = np.datetime64("2018-01-01T00:00", "ns").astype(np.int64)
REGLAS = {  # grafo: (hora de entrada, hora de salida esperadas en Nueva York, barras)
    "ccg-noche": ("16:00", "09:30", 0),
    "nyfed-deriva-2a3": ("02:00", "03:00", 2),
    "nyfed-deriva-130a330": ("01:30", "03:30", 4),
}


NY = ZoneInfo("America/New_York")


def hhmm_ny(ts: np.ndarray) -> np.ndarray:
    """La hora «HH:MM» de Nueva York de cada instante (en ns UTC)."""
    return np.array([datetime.fromtimestamp(int(x) / 1e9, UTC).astimezone(NY).strftime("%H:%M")
                     for x in ts])  # fmt: skip


def referencia(m, ficha, regla: str, barras: int) -> np.ndarray:
    """Tenencias de referencia netas (diferencial de entrada, comisión y, si cruzan las 17:00, la
    financiación), con las velas M30 del mismo mercado."""
    o, ao, ts = m.barra.o, m.barra.ao, m.barra.ts
    hhmm = hhmm_ny(ts)
    if regla == "ccg-noche":
        ini = np.flatnonzero(hhmm == "09:30")
        fin_esperado = "16:00"
        k = 13
    else:
        ini = np.arange(len(ts))
        fin_esperado = None
        k = barras
    out = []
    for i in ini:
        j = i + k
        if j >= len(ts):
            break
        # misma duración real (nada de huecos) y, para las horas, sin cruzar la pausa de las 17:00
        if ts[j] - ts[i] != k * 30 * 60 * 10**9:
            continue
        if fin_esperado and hhmm[j] != fin_esperado:
            continue
        if regla != "ccg-noche" and hhmm[i] == REGLAS[regla][0]:
            continue  # la propia regla
        bruto = (o[j] - ao[i]) / ao[i]  # compra al ask, vende al bid
        out.append(bruto - ficha.comision / 100.0)
    return np.array(out)


def main() -> int:
    almacen = Almacen(raiz_almacen())
    filas = []
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        for s in ("ES", "NQ"):
            ficha = fichas_ejemplo()[s]
            ds = elegir_dataset(almacen, s, None)
            t = almacen.leer(ds.dataset_id, s, "M1")
            ts = t.column("ts").to_numpy()
            t = t.filter(ts < HASTA)
            m = construir(t, "M1", "M30", ficha, divisa_cuenta=ficha.divisa_beneficio)
            desde = ts_a_iso(int(m.barra.ts[0]))
            for regla, (h_e, h_s, barras) in REGLAS.items():
                g = cargar_fichero(GRAFOS / f"{regla}.json")
                res = {}
                for sin_costes in (True, False):
                    cfg = Config(sin_costes=sin_costes)
                    op = ejecutar(g, m, cfg).operaciones
                    col = {c: op.column(c).to_numpy() for c in op.column_names}
                    ok = (hhmm_ny(col["entrada_ts"]) == h_e) & (hhmm_ny(col["salida_ts"]) == h_s)
                    pe, ps = col["precio_entrada"], col["precio_salida"]
                    bruto = (ps - pe) / pe
                    coste = (col["comision"] - col["swap"]) / (pe * col["lotes"] * ficha.contrato)
                    swap = -col["swap"] / (pe * col["lotes"] * ficha.contrato)
                    neto = (bruto - (0.0 if sin_costes else coste))[ok]
                    res[sin_costes] = (neto, ok, swap[ok], op.num_rows, col["entrada_ts"])
                neto_b = res[True][0]
                neto, ok, swap, n_tot, _ = res[False]
                ref = referencia(m, ficha, regla, barras)
                p = float(stats.ttest_ind(neto, ref, equal_var=False, alternative="greater").pvalue)
                anual = 252 * float(neto.mean())
                fila = {"simbolo": s, "regla": regla, "desde": desde, "hasta": ts_a_iso(int(HASTA)),
                        "operaciones": int(ok.sum()), "operaciones_fuera_de_hora": int(n_tot - ok.sum()),
                        "media_sin_costes_pct": 100 * float(neto_b.mean()),
                        "media_con_costes_pct": 100 * float(neto.mean()),
                        "financiacion_media_pct": 100 * float(swap.mean()),
                        "acierto_con_costes": float((neto > 0).mean()),
                        "sharpe_anual_con_costes": float(np.sqrt(252) * neto.mean() / neto.std(ddof=1)),
                        "sharpe_anual_sin_costes": float(np.sqrt(252) * neto_b.mean() / neto_b.std(ddof=1)),
                        "anual_simple_con_costes_pct": 100 * anual,
                        "referencia_media_pct": 100 * float(ref.mean()), "referencia_n": len(ref),
                        "p_regla_frente_a_referencia": p,
                        "acumulado_con_costes_pct": 100 * float(np.prod(1 + neto) - 1)}  # fmt: skip
                fila["anos"] = dict(
                    sorted(
                        Counter(
                            ts_a_iso(int(x))[:4]
                            for x, k in zip(res[False][4], ok, strict=True)
                            if k
                        ).items()
                    )
                )
                filas.append(fila)
                print(
                    {k: (round(v, 4) if isinstance(v, float) else v) for k, v in fila.items()},
                    flush=True,
                )
                for sin_costes in (True, False):
                    reg.registrar(Prueba(
                        hash_logica=hash_logica(g), hash_familia=hash_familia(g), dataset_id=ds.dataset_id,
                        simbolo=s, timeframe="M30", tramo="is", desde=desde, hasta=ts_a_iso(int(HASTA)),
                        tipo="backtest", cuenta_seleccion=False,
                        params=params_de(g) | {"redes21.sin_costes": sin_costes},
                        costes_hash=costes_de(ficha, Config(sin_costes=sin_costes)).hash, semilla=0,
                        metricas={k: v for k, v in fila.items() if isinstance(v, int | float)},
                        manifiesto_ruta="docs/redes21/noche.json",
                    ))  # fmt: skip
    (RAIZ / "docs" / "redes21" / "noche.json").write_text(
        json.dumps(filas, indent=1), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
