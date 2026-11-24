# ruff: noqa: E501
"""Calibración de la rotación del papel cripto (docs/plan-papel-cripto.md, «El veredicto»).

- **Nulo (sin ventaja):** rendimientos sin memoria en el signo, con lo que hace difícil al cripto:
  deriva constante en cada semilla (entre −100 % y +100 % anual), colas gordas (t de Student con 3
  grados), volatilidad en racimos (GARCH(1,1), media del 4 % diario) y correlación de 0,8 entre
  monedas. La regla K1 no puede acertar el signo; solo puede «ganar» por la deriva, que es lo que
  la rotación tiene que descontar. Criterio: ≤ 1 % de rechazos a 0,01 y ≤ 5 % a 0,05.
- **Con tendencia (potencia, descriptivo):** la deriva por regímenes de 100 a 250 barras (±100 %
  anual). Un régimen que dura es una tendencia de verdad (el pasado predice el signo), así que aquí
  rechazar es acertar: da la potencia frente a una ventaja de ese tamaño.

Para cada semilla, el p-valor de la rotación a las 52 y a las 104 semanas, con la configuración
del papel. Determinista (semillas 0..N-1).

Uso: uv run python docs/papel-cripto/calibracion.py [--semillas 200]
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pyarrow as pa

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from core.flujos.papel_cartera import (  # noqa: E402
    DIA_NS,
    ConfigPapel,
    panel,
    pesos,
    rotacion,
    semanas,
)

CALENT = 100
SEMANAS = 104


def universo(semilla: int, cfg: ConfigPapel, tendencia: bool = False) -> dict[str, pa.Table]:
    rng = np.random.default_rng(semilla)
    n = CALENT + SEMANAS * 5 + 10
    lunes0 = np.datetime64("2018-01-01", "D").astype(np.int64)  # días laborables desde un lunes
    dias = lunes0 + np.array([i // 5 * 7 + i % 5 for i in range(n)])
    ts = dias * DIA_NS
    deriva = np.empty(n)
    if tendencia:  # regímenes de 100 a 250 barras, ±100 % anual
        i = 0
        while i < n:
            largo = int(rng.integers(100, 251))
            deriva[i : i + largo] = rng.choice([-1.0, 1.0]) / 252
            i += largo
    else:  # deriva constante, sin memoria en el signo
        deriva[:] = rng.uniform(-1.0, 1.0) / 252

    def t3(k: int) -> np.ndarray:
        x: np.ndarray = rng.standard_t(3, size=k) / np.sqrt(3.0)  # varianza 1
        return x

    # Volatilidad en racimos común (GARCH(1,1)) con media del 4 % diario.
    omega, alfa, beta = 0.04**2 * 0.05, 0.10, 0.85
    var = np.empty(n)
    var[0] = 0.04**2
    choque = t3(n)
    for k in range(1, n):
        var[k] = omega + alfa * var[k - 1] * choque[k - 1] ** 2 + beta * var[k - 1]
    sigma = np.sqrt(var)
    out = {}
    for s in cfg.simbolos:
        r = deriva + sigma * (np.sqrt(0.8) * choque + np.sqrt(0.2) * t3(n))
        r = np.clip(r, -0.6, 0.6)
        c = 100.0 * np.exp(np.cumsum(r))
        o = np.r_[100.0, c[:-1]]
        h, lo = np.maximum(o, c) * 1.001, np.minimum(o, c) * 0.999
        sp = 0.0005 * c
        out[s] = pa.table({"ts": ts, "open": o, "high": h, "low": lo, "close": c,
                           "ask_open": o + sp, "ask_high": h + sp, "ask_low": lo + sp,
                           "ask_close": c + sp, "tick_volume": np.ones(n)})  # fmt: skip
    return out


def una(arg: tuple[int, bool]) -> dict:
    semilla, tendencia = arg
    cfg = ConfigPapel()
    p = panel(universo(semilla, cfg, tendencia), cfg)
    w = pesos(p, cfg)
    i0 = int(np.flatnonzero(p.lunes & (np.arange(len(p.ts)) >= CALENT))[0])
    sem = semanas(p, i0)
    out: dict = {"semilla": semilla, "tendencia": tendencia}
    for mir in (52, SEMANAS):
        pv, n_rot = rotacion(p, w, cfg, i0, sem[:mir])
        out[f"p{mir}"], out[f"rot{mir}"] = pv, n_rot
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--semillas", type=int, default=200)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    with ProcessPoolExecutor(a.workers) as ex:
        filas = list(ex.map(una, [(s, False) for s in range(a.semillas)]))
        tend = list(ex.map(una, [(s, True) for s in range(a.semillas // 4)]))
    res: dict = {"nulo": {}, "con_tendencia": {}}
    for mir in (52, SEMANAS):
        p = np.array([f[f"p{mir}"] for f in filas])
        res["nulo"][str(mir)] = {"rechazo_001": float((p < 0.01).mean()),
                                 "rechazo_005": float((p < 0.05).mean()),
                                 "pasa": bool((p < 0.01).mean() <= 0.01 and (p < 0.05).mean() <= 0.05)}  # fmt: skip
        q = np.array([f[f"p{mir}"] for f in tend])
        res["con_tendencia"][str(mir)] = {"potencia_001": float((q < 0.01).mean()),
                                          "potencia_005": float((q < 0.05).mean())}  # fmt: skip
    datos = {"semillas": a.semillas, "resultado": res, "filas": filas, "filas_tendencia": tend}
    (RAIZ / "docs" / "papel-cripto" / "calibracion.json").write_text(json.dumps(datos, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
