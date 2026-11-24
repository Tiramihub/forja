# ruff: noqa
"""Alternativa a la rotación: alfa (Newey-West, 4 retardos) de K1 frente a comprar y mantener con el
mismo riesgo, sobre los universos de calibracion.py (200 nulos, 50 con tendencia)."""
import sys, json
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy import stats
from pathlib import Path
RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ)); sys.path.insert(0, str(RAIZ / "docs" / "papel-cripto"))
import calibracion as cal
from core.flujos.papel_cartera import ConfigPapel, panel, pesos, neto, semanas, por_semana

def nw_alfa(y, x, lags=4):
    X = np.column_stack([np.ones(len(x)), x]); b = np.linalg.lstsq(X, y, rcond=None)[0]
    e = y - X @ b; n = len(y); XtX = np.linalg.inv(X.T @ X)
    S = (X * e[:, None]).T @ (X * e[:, None])
    for l in range(1, lags + 1):
        w = 1 - l / (lags + 1); G = (X[l:] * e[l:, None]).T @ (X[:-l] * e[:-l, None]); S += w * (G + G.T)
    V = XtX @ S @ XtX; t = b[0] / np.sqrt(V[0, 0])
    return float(1 - stats.t.cdf(t, n - 2))

def una(arg):
    s, tend = arg
    cfg = ConfigPapel(); p = panel(cal.universo(s, cfg, tend), cfg); w = pesos(p, cfg)
    i0 = int(np.flatnonzero(p.lunes & (np.arange(len(p.ts)) >= cal.CALENT))[0]); sem = semanas(p, i0)
    # Comprar y mantener con el mismo riesgo: los mismos pesos en valor absoluto, todos largos.
    k1 = por_semana(neto(p, w, cfg), sem); bh = por_semana(neto(p, np.abs(w), cfg), sem)
    return {m: nw_alfa(k1[:m], bh[:m]) for m in (52, 104)}

if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex:
        nul = list(ex.map(una, [(s, False) for s in range(200)])); ten = list(ex.map(una, [(s, True) for s in range(50)]))
    for nombre, f in (("nulo", nul), ("tendencia", ten)):
        for m in (52, 104):
            p = np.array([x[m] for x in f]); print(nombre, m, "a 0,01:", (p < 0.01).mean(), "a 0,05:", (p < 0.05).mean())
