# ruff: noqa: E501
"""Fase 22: la medida de la CRT del oro en D1 (A y B), con el registro previo
(`docs/fase22/registro-previo.md`). Descriptiva, para la tabla de la fase 21.

- XAUUSD de Dukascopy de 2004-01-01 a 2018-01-01, base M1, D1 cortado a las 17:00 de Nueva York.
- Lotes exactos (ADR-0060), riesgo del 1 %; con costes y sin costes.
- Por lectura y por lado: operaciones, factor de beneficio, media en R, acierto, beneficio/riesgo
  medio, años positivos, peor drawdown, racha de pérdidas, descartes y días que tocan los dos niveles.
- Gemelos (ADR-0005): entradas al azar del mismo trimestre y día de la semana, a la apertura del día,
  con los mismos stops, objetivos, duración y lado; pagan el coste medio en R de la regla.

Uso: uv run python docs/fase22/medir_crt.py [--sorteos 2000]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from cli.config import raiz_almacen  # noqa: E402
from core.banco.medida_spot import estratos_d1  # noqa: E402
from core.data.almacen import Almacen  # noqa: E402
from core.data.ficha import fichas_ejemplo  # noqa: E402
from core.data.formato import ts_a_iso  # noqa: E402
from core.engine.mercado import construir  # noqa: E402
from core.engine.motor import Config, ejecutar  # noqa: E402
from core.flujos.backtest import costes_de, elegir_dataset, params_de  # noqa: E402
from core.graph.hash import hash_familia, hash_logica  # noqa: E402
from core.graph.migrar import cargar_fichero  # noqa: E402
from core.trials.registro import Prueba, Registro  # noqa: E402
from core.validate.significacion import GEMELOS_POR_LOTE, estratificador, gemelos, posiciones  # noqa: E402

DESDE = np.datetime64("2004-01-01T00:00", "ns").astype(np.int64)
HASTA = np.datetime64("2018-01-01T00:00", "ns").astype(np.int64)
GRAFOS = RAIZ / "docs" / "redes21" / "grafos"
SEMILLA = 20261125


def factor(x: np.ndarray) -> float:
    g, p = x[x > 0].sum(), -x[x < 0].sum()
    return float(g / p) if p > 0 else float("inf")


def racha(x: np.ndarray) -> int:
    mejor = actual = 0
    for v in x:
        actual = actual + 1 if v <= 0 else 0
        mejor = max(mejor, actual)
    return mejor


def tocan_los_dos(m, op) -> int:
    """Operaciones con algún día (barra D1, bid) cuyo rango tocó a la vez el stop y el objetivo."""
    h, lo, ts = m.barra.h, m.barra.lo, m.barra.ts
    e, s = op.column("entrada_ts").to_numpy(), op.column("salida_ts").to_numpy()
    d = op.column("direccion").to_numpy()
    pe = op.column("precio_entrada").to_numpy()
    ds, do = op.column("dist_stop").to_numpy(), op.column("dist_objetivo").to_numpy()
    n = 0
    for k in range(len(e)):
        sl, tp = pe[k] - d[k] * ds[k], pe[k] + d[k] * do[k]
        j = (ts >= e[k]) & (ts < s[k])
        ambos = (lo[j] <= sl) & (h[j] >= tp) if d[k] > 0 else (h[j] >= sl) & (lo[j] <= tp)
        n += int(ambos.any())
    return n


def resumen(m, r, mascara: np.ndarray) -> dict:
    op = r.operaciones
    neto = op.column("neto").to_numpy()[mascara]
    rr = op.column("r").to_numpy()[mascara]
    e = op.column("entrada_ts").to_numpy()[mascara]
    gan, per = rr[rr > 0], rr[rr <= 0]
    anos = defaultdict(float)
    for t, v in zip(e, neto, strict=True):
        anos[ts_a_iso(int(t))[:4]] += float(v)
    return {"operaciones": int(mascara.sum()), "factor_beneficio": factor(neto),
            "media_r": float(rr.mean()) if len(rr) else float("nan"),
            "acierto": float((neto > 0).mean()) if len(neto) else float("nan"),
            "beneficio_riesgo_medio": float(gan.mean() / -per.mean()) if len(gan) and len(per) and per.mean() < 0 else float("nan"),
            "anos_positivos": f"{sum(v > 0 for v in anos.values())} de {len(anos)}",
            "racha_perdidas": racha(neto)}  # fmt: skip


def drawdown(r) -> float:
    eq = np.asarray(r.equity, dtype=float)
    pico = np.maximum.accumulate(eq)
    return float(((pico - eq) / pico).max()) if len(eq) else 0.0


def gemelos_de(m, r, cfg, sorteos: int, semilla: int) -> dict:
    pos = posiciones(m, r)
    op = r.operaciones
    coste_r = 0.0 if cfg.sin_costes else float(np.mean(
        (op.column("comision").to_numpy() - op.column("swap").to_numpy()) / op.column("riesgo").to_numpy()))  # fmt: skip
    sortear = estratificador(m, pos, True, estratos_d1(m))
    rng = np.random.default_rng([semilla, 22])
    n = len(pos)
    filas = max(1, GEMELOS_POR_LOTE // max(n, 1))
    medias = {lado: [] for lado in ("todo", "largo", "corto")}
    factores = []
    for f0 in range(0, sorteos, filas):
        f = min(filas, sorteos - f0)
        kk = sortear(rng, f)
        res = gemelos(m, r, cfg, kk.ravel(), np.tile(pos.d, f), np.tile(pos.dist_stop, f),
                      np.tile(pos.dist_obj, f), np.tile(pos.orden, f), np.tile(pos.duracion, f))  # fmt: skip
        res = res.reshape(f, n) - coste_r
        medias["todo"].extend(res.mean(axis=1).tolist())
        for lado, s in (("largo", 1), ("corto", -1)):
            sel = pos.d == s
            if sel.any():
                medias[lado].extend(res[:, sel].mean(axis=1).tolist())
        factores.extend(factor(fila) for fila in res)
    real = {
        "todo": pos.resultado,
        "largo": pos.resultado[pos.d > 0],
        "corto": pos.resultado[pos.d < 0],
    }
    out = {"sorteos": sorteos, "semilla": [semilla, 22], "coste_r": coste_r,
           "factor_medio_gemelos": float(np.mean(factores)), "factor_p95_gemelos": float(np.percentile(factores, 95))}  # fmt: skip
    for lado, v in medias.items():
        if not v:
            continue
        v = np.array(v)
        mr = float(real[lado].mean())
        out[lado] = {"media_r_regla": mr, "media_r_gemelos": float(v.mean()),
                     "p95_gemelos": float(np.percentile(v, 95)),
                     "percentil_regla": float((v < mr).mean() * 100),
                     "p": float((1 + np.sum(v >= mr)) / (len(v) + 1))}  # fmt: skip
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sorteos", type=int, default=2000)
    a = ap.parse_args()
    almacen = Almacen(raiz_almacen())
    ficha = fichas_ejemplo()["XAUUSD"]
    ds = elegir_dataset(almacen, "XAUUSD", None)
    t = almacen.leer(ds.dataset_id, "XAUUSD", "M1")
    ts = t.column("ts").to_numpy()
    t = t.filter((ts >= DESDE) & (ts < HASTA))
    m = construir(t, "M1", "D1", ficha, divisa_cuenta="USD")
    principal = json.loads((RAIZ / "docs" / "fase22" / "principal.json").read_text("utf-8"))[
        "principal"
    ]
    salida = {"desde": "2004-01-01", "hasta": "2018-01-01", "principal": principal, "lecturas": {}}
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        for lectura in ("a", "b"):
            g = cargar_fichero(GRAFOS / f"crt-oro-d1-{lectura}.json")
            fila = {}
            for sin_costes in (False, True):
                cfg = Config(lotes="exactos", sin_costes=sin_costes)
                r = ejecutar(g, m, cfg)
                op = r.operaciones
                d = op.column("direccion").to_numpy()
                med = {"todo": resumen(m, r, np.ones(op.num_rows, bool)),
                       "largo": resumen(m, r, d > 0), "corto": resumen(m, r, d < 0),
                       "peor_drawdown_1pc": drawdown(r), "descartes": r.descartes,
                       "operaciones_que_tocan_los_dos_niveles_un_dia": tocan_los_dos(m, op),
                       "gemelos": gemelos_de(m, r, cfg, a.sorteos, SEMILLA)}  # fmt: skip
                clave = "sin_costes" if sin_costes else "con_costes"
                fila[clave] = med
                print(lectura, clave, json.dumps(med["todo"], ensure_ascii=False), flush=True)
                plano = {f"{lado}.{k}": v for lado in ("todo", "largo", "corto") for k, v in med[lado].items()
                         if isinstance(v, int | float)}  # fmt: skip
                plano |= {"gemelos.p_todo": med["gemelos"]["todo"]["p"],
                          "gemelos.percentil_todo": med["gemelos"]["todo"]["percentil_regla"]}  # fmt: skip
                reg.registrar(Prueba(
                    hash_logica=hash_logica(g), hash_familia=hash_familia(g), dataset_id=ds.dataset_id,
                    simbolo="XAUUSD", timeframe="D1", tramo="is", desde=ts_a_iso(int(DESDE)),
                    hasta=ts_a_iso(int(HASTA)), tipo="backtest", cuenta_seleccion=False,
                    params=params_de(g) | {"fase22.sin_costes": sin_costes, "fase22.lotes": "exactos"},
                    costes_hash=costes_de(ficha, cfg).hash, semilla=SEMILLA,
                    metricas=plano, manifiesto_ruta="docs/fase22/crt.json",
                ))  # fmt: skip
            salida["lecturas"][lectura] = fila
    (RAIZ / "docs" / "fase22" / "crt.json").write_text(
        json.dumps(salida, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
