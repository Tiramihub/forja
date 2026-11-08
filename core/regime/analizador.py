"""Analizador de regímenes (§10, ADR-0019; plan de la Fase 5, §1): cómo se reparte el tiempo entre
los 7 estados, cómo es cada uno y cómo se pasa de uno a otro.

Solo describe el pasado que recibe (quien llama corta en el holdout, ADR-0037). No da ninguna
señal ni ningún resultado de estrategia: no suma a la N.

- **Reparto:** % de barras con datos en cada estado.
- **Por estado:** Hurst medio (el del clasificador), entropía de los retornos (normalizada, de 0
  a 1, sobre 5 quintiles de todos los retornos: 1 es imprevisible), duración media y mediana de sus
  rachas, retorno medio por barra y su volatilidad.
- **Fatiga:** la racha actual frente a las anteriores del mismo estado: el % de rachas pasadas
  más cortas que la actual. Cerca de 1, el estado ya dura más de lo habitual.
- **Matriz de transición:** P(estado en t+1 | estado en t) barra a barra, y la de cambios (de
  una racha a la siguiente, sin quedarse).
- **Probabilidad de cambio** a 1, 5 y 10 barras desde cada estado.
"""

import itertools
import math
from typing import Any

import numpy as np

from core.regime.clasificador import ESTADOS, Componentes

HORIZONTES = (1, 5, 10)


def _rachas(estado: np.ndarray) -> list[tuple[int, int, int]]:
    """(estado, inicio, longitud) de cada racha con datos."""
    salida = []
    i, n = 0, len(estado)
    while i < n:
        j = i
        while j + 1 < n and estado[j + 1] == estado[i]:
            j += 1
        if estado[i] >= 0:
            salida.append((int(estado[i]), i, j - i + 1))
        i = j + 1
    return salida


def _entropia(r: np.ndarray, bordes: np.ndarray) -> float | None:
    if len(r) < 20:
        return None
    k = len(bordes) + 1
    cuenta = np.bincount(np.searchsorted(bordes, r), minlength=k).astype(float)
    p = cuenta[cuenta > 0] / cuenta.sum()
    return float(-(p * np.log(p)).sum() / math.log(k))


def analizar(c: np.ndarray, comp: Componentes) -> dict[str, Any]:
    estado = np.asarray(comp.estado)
    c = np.asarray(c, np.float64)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.r_[np.nan, np.diff(np.log(np.where(c > 0, c, np.nan)))]
    con = estado >= 0
    total = int(con.sum())
    rfin = r[np.isfinite(r) & con]
    bordes = np.quantile(rfin, [0.2, 0.4, 0.6, 0.8]) if len(rfin) >= 20 else np.array([])
    rachas = _rachas(estado)

    por_estado = []
    for k, nombre in enumerate(ESTADOS):
        m = estado == k
        n = int(m.sum())
        largos = [lg for s, _, lg in rachas if s == k]
        rk = r[m & np.isfinite(r)]
        hk = comp.hurst[m & np.isfinite(comp.hurst)]
        por_estado.append(
            {
                "estado": nombre,
                "barras": n,
                "pct": round(100.0 * n / total, 2) if total else 0.0,
                "rachas": len(largos),
                "duracion_media": round(float(np.mean(largos)), 2) if largos else None,
                "duracion_mediana": float(np.median(largos)) if largos else None,
                "hurst_medio": round(float(hk.mean()), 3) if len(hk) else None,
                "entropia": None if not len(bordes) else _entropia(rk, bordes),
                "retorno_medio": float(rk.mean()) if len(rk) else None,
                "volatilidad": float(rk.std()) if len(rk) > 1 else None,
            }
        )

    # Transiciones barra a barra (con quedarse) y de racha a racha (solo cambios).
    t1 = np.zeros((7, 7))
    a, b = estado[:-1], estado[1:]
    ok = (a >= 0) & (b >= 0)
    np.add.at(t1, (a[ok], b[ok]), 1)
    tc = np.zeros((7, 7))
    for (s1, i1, l1), (s2, i2, _) in itertools.pairwise(rachas):
        if i1 + l1 == i2:  # seguidas, sin un hueco sin datos
            tc[s1, s2] += 1

    def normalizar(m: np.ndarray) -> list[list[float | None]]:
        filas = m.sum(axis=1, keepdims=True)
        with np.errstate(invalid="ignore", divide="ignore"):
            p = np.where(filas > 0, m / filas, np.nan)
        return [[None if not math.isfinite(x) else round(float(x), 4) for x in fila] for fila in p]

    cambio: dict[str, list[float | None]] = {}
    for h in HORIZONTES:
        fila: list[float | None] = []
        for k in range(7):
            if len(estado) <= h:
                fila.append(None)
                continue
            ini = np.flatnonzero((estado[:-h] == k) & (estado[h:] >= 0))
            cambia = estado[ini + h] != k
            fila.append(round(float(np.mean(cambia)), 4) if len(ini) else None)
        cambio[str(h)] = fila

    actual = None
    if rachas and rachas[-1][1] + rachas[-1][2] == len(estado):
        s, _, lg = rachas[-1]
        previas = [l2 for s2, _, l2 in rachas[:-1] if s2 == s]
        actual = {
            "estado": ESTADOS[s],
            "barras": lg,
            "fatiga": round(float(np.mean(np.asarray(previas) < lg)), 3) if previas else None,
        }
    return {
        "estados": list(ESTADOS),
        "barras_con_datos": total,
        "por_estado": por_estado,
        "transicion": normalizar(t1),
        "transicion_cambios": normalizar(tc),
        "prob_cambio": cambio,
        "actual": actual,
        "aviso": "Describe el pasado hasta el corte del holdout: no es una predicción ni promete "
        "rentabilidad.",
    }
