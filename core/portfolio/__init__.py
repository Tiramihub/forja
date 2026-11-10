"""Portafolio y Correlation Lab (spec §12, plan de la fase 6, §2).

Todo sobre una matriz de retornos diarios R [días, estrategias], en fracción del capital de cada
una, en el periodo común de todas (antes del corte del holdout de cada activo):

- correlación de Pearson y de Spearman (y su diferencia), también rodante;
- drawdowns: coincidencia entre pares, cuántas a la vez y los peores episodios conjuntos;
- contribución de cada una al riesgo del conjunto;
- pesos iguales, de paridad de riesgo y de mínima varianza, y el walk-forward de los optimizados
  frente al 1/N (sin mirar el futuro: cada tramo usa solo los días anteriores);
- Monte Carlo conjunto por bloques de días, que conserva la correlación entre estrategias;
- redundancia y leave-one-out.
"""

from dataclasses import dataclass, field
from typing import Literal

import numpy as np
from scipy import optimize, stats

MetodoPesos = Literal["iguales", "paridad_riesgo", "minima_varianza"]
DIAS_ANIO = 252
UMBRAL_REDUNDANCIA = 0.8


def _corr(x: np.ndarray) -> np.ndarray:
    """La matriz de correlación; una serie constante (una estrategia que no opera) no se mueve
    con nada: 0 con las demás y 1 consigo misma."""
    with np.errstate(invalid="ignore", divide="ignore"):
        c = np.atleast_2d(np.corrcoef(x, rowvar=False))
    out: np.ndarray = np.nan_to_num(c, nan=0.0)
    np.fill_diagonal(out, 1.0)
    return out


def correlaciones(r: np.ndarray) -> dict[str, np.ndarray]:
    pearson = _corr(r)
    spearman = _corr(stats.rankdata(r, axis=0))
    return {"pearson": pearson, "spearman": spearman, "diferencia": spearman - pearson}


def correlacion_rodante(r: np.ndarray, ventana: int = 63) -> np.ndarray:
    """La correlación media entre pares en cada ventana de días (NaN antes de la primera)."""
    n, k = r.shape
    out = np.full(n, np.nan)
    if k < 2:
        return out
    iu = np.triu_indices(k, 1)
    for t in range(ventana - 1, n):
        out[t] = float(_corr(r[t - ventana + 1 : t + 1])[iu].mean())
    return out


def equity(r: np.ndarray) -> np.ndarray:
    """La curva de cada una (o del conjunto), con los retornos diarios compuestos (cada uno es
    sobre la equity al empezar el día; el conjunto se reequilibra a sus pesos cada día)."""
    out: np.ndarray = np.cumprod(1.0 + r, axis=0)
    return out


def drawdown(eq: np.ndarray) -> np.ndarray:
    """Desde el máximo, que empieza en el capital inicial (1): perder el primer día ya cuenta."""
    pico = np.maximum.accumulate(np.maximum(eq, 1.0), axis=0)
    out: np.ndarray = (eq - pico) / pico
    return out


def coincidencia_drawdowns(r: np.ndarray, umbral: float = 0.02) -> np.ndarray:
    """Para cada par: los días en que las dos están en drawdown (más de `umbral`) entre los días en
    que alguna lo está (Jaccard)."""
    en = drawdown(equity(r)) < -umbral
    k = r.shape[1]
    out = np.eye(k)
    for i in range(k):
        for j in range(i + 1, k):
            alguna = (en[:, i] | en[:, j]).sum()
            out[i, j] = out[j, i] = float((en[:, i] & en[:, j]).sum() / alguna) if alguna else 0.0
    return out


@dataclass
class Episodio:
    inicio: int
    valle: int
    fin: int | None  # None: aún no recuperado
    profundidad: float  # fracción, negativa
    aportes: list[float]  # lo que perdió cada estrategia entre el inicio y el valle


def peores_episodios(r: np.ndarray, w: np.ndarray, n: int = 3) -> list[Episodio]:
    """Los `n` drawdowns más profundos del conjunto con pesos `w`, y qué aportó cada una."""
    rp = r @ w
    eq = equity(rp)
    dd = drawdown(eq)
    episodios: list[Episodio] = []
    t = 0
    while t < len(dd):
        if dd[t] >= 0:
            t += 1
            continue
        inicio = t - 1 if t > 0 else 0
        fin = t
        while fin < len(dd) and dd[fin] < 0:
            fin += 1
        valle = inicio + int(np.argmin(dd[inicio:fin]))
        aportes = (
            (r[inicio + 1 : valle + 1] * w).sum(axis=0) if valle > inicio else np.zeros(len(w))
        )
        episodios.append(
            Episodio(
                inicio,
                valle,
                fin if fin < len(dd) else None,
                float(dd[valle]),
                [float(x) for x in aportes],
            )
        )
        t = fin
    return sorted(episodios, key=lambda e: e.profundidad)[:n]


def contribucion_riesgo(r: np.ndarray, w: np.ndarray) -> dict[str, np.ndarray | float]:
    """Volatilidad del conjunto, contribución marginal y total de cada una, y su parte en %."""
    cov = np.cov(r, rowvar=False)
    cov = np.atleast_2d(cov)
    sigma = float(np.sqrt(w @ cov @ w))
    marginal = cov @ w / sigma if sigma > 0 else np.zeros(len(w))
    total = w * marginal
    parte = total / sigma if sigma > 0 else np.zeros(len(w))
    return {"sigma": sigma, "marginal": marginal, "total": total, "parte": parte}


def activas_de(r: np.ndarray) -> np.ndarray:
    """Las columnas con varianza: las de varianza casi nula (frente a la media) no cuentan."""
    var = np.var(r, axis=0)
    media = float(var.mean())
    out: np.ndarray = var > max(media * 1e-6, 1e-18)
    return out


def pesos(r: np.ndarray, metodo: MetodoPesos) -> np.ndarray:
    """Solo largos y que suman 1. Paridad de riesgo: la misma contribución al riesgo cada una.
    Mínima varianza: la menor volatilidad del conjunto."""
    k = r.shape[1]
    iguales = np.full(k, 1.0 / k)
    if metodo == "iguales" or k == 1:
        return iguales
    activas = activas_de(r)
    if activas.sum() < k:
        # Una serie casi constante (no opera) no tiene riesgo: la mínima varianza se iría toda a
        # ella. Fuera del optimizador, con peso 0 (el estudio avisa).
        out = np.zeros(k)
        if activas.any():
            out[activas] = pesos(r[:, activas], metodo)
        return out if activas.any() else iguales
    cov = np.atleast_2d(np.cov(r, rowvar=False))
    # Escalada a varianza media 1: con varianzas diarias de 1e-6 el optimizador se pararía en el
    # punto de partida por la tolerancia (los pesos no cambian al escalar).
    escala = float(np.mean(np.diag(cov)))
    cov = cov / escala + np.eye(k) * 1e-9 if escala > 0 else np.eye(k)
    limites = [(0.0, 1.0)] * k
    suma = {"type": "eq", "fun": lambda x: x.sum() - 1.0}
    if metodo == "minima_varianza":
        res = optimize.minimize(
            lambda x: x @ cov @ x,
            iguales,
            method="SLSQP",
            bounds=limites,
            constraints=[suma],
            options={"ftol": 1e-14, "maxiter": 500},
        )
    else:

        def objetivo(x: np.ndarray) -> float:
            rc = x * (cov @ x)
            return float(((rc[:, None] - rc[None, :]) ** 2).sum())

        res = optimize.minimize(
            objetivo,
            iguales,
            method="SLSQP",
            bounds=[(1e-6, 1.0)] * k,
            constraints=[suma],
            options={"ftol": 1e-15, "maxiter": 1000},
        )
    x = np.clip(np.asarray(res.x, np.float64), 0.0, None)
    return x / x.sum() if x.sum() > 0 else iguales


def metricas(rp: np.ndarray) -> dict[str, float]:
    """Retorno total y anual, volatilidad anual, Sharpe y drawdown máximo de una serie diaria."""
    if len(rp) == 0:
        return {
            "retorno": 0.0,
            "retorno_anual": 0.0,
            "volatilidad": 0.0,
            "sharpe": 0.0,
            "max_dd": 0.0,
        }
    vol = float(rp.std(ddof=1) * np.sqrt(DIAS_ANIO)) if len(rp) > 1 else 0.0
    anual = float(rp.mean() * DIAS_ANIO)
    return {
        "retorno": float(np.prod(1.0 + rp) - 1.0),
        "retorno_anual": anual,
        "volatilidad": vol,
        "sharpe": anual / vol if vol > 0 else 0.0,
        "max_dd": float(drawdown(equity(rp)).min()),
    }


@dataclass
class TramoWF:
    desde: int
    hasta: int
    pesos: list[float]
    optimizado: dict[str, float]
    iguales: dict[str, float]


@dataclass
class ResultadoWF:
    metodo: str
    tramos: list[TramoWF] = field(default_factory=list)
    optimizado: dict[str, float] = field(default_factory=dict)  # fuera de muestra, encadenado
    iguales: dict[str, float] = field(default_factory=dict)
    gana_optimizado: bool = False


def walk_forward_pesos(
    r: np.ndarray, metodo: MetodoPesos, entrenamiento: int = DIAS_ANIO, prueba: int = 63
) -> ResultadoWF:
    """Pesos con los `entrenamiento` días anteriores, aplicados a los `prueba` siguientes; todo
    fuera de muestra encadenado frente al 1/N en los mismos días. Gana si su Sharpe es mayor.
    Con menos de `entrenamiento` + 2·`prueba` días no hay walk-forward (sin tramos)."""
    n, k = r.shape
    res = ResultadoWF(metodo)
    if n < entrenamiento + 2 * prueba:
        return res
    fuera_opt: list[np.ndarray] = []
    fuera_igual: list[np.ndarray] = []
    t = entrenamiento
    while t < n:
        fin = min(n, t + prueba)
        w = pesos(r[t - entrenamiento : t], metodo)
        ro = r[t:fin] @ w
        ri = r[t:fin] @ np.full(k, 1.0 / k)
        fuera_opt.append(ro)
        fuera_igual.append(ri)
        res.tramos.append(TramoWF(t, fin, [float(x) for x in w], metricas(ro), metricas(ri)))
        t = fin
    if fuera_opt:
        res.optimizado = metricas(np.concatenate(fuera_opt))
        res.iguales = metricas(np.concatenate(fuera_igual))
        res.gana_optimizado = res.optimizado["sharpe"] > res.iguales["sharpe"]
    return res


@dataclass
class ResultadoMC:
    simulaciones: int
    retorno: dict[str, float]  # percentiles 5, 50 y 95
    max_dd: dict[str, float]
    p_perdida: float


def montecarlo(
    r: np.ndarray, w: np.ndarray, simulaciones: int = 2000, bloque: int = 10, semilla: int = 0
) -> ResultadoMC:
    """Bootstrap por bloques de días enteros (todas las estrategias del mismo día juntas)."""
    n = len(r)
    rng = np.random.default_rng(semilla)
    rp = r @ w
    bloques = -(-n // bloque)
    inicio = rng.integers(0, max(n - bloque + 1, 1), (simulaciones, bloques))
    idx = (inicio[:, :, None] + np.arange(bloque)).reshape(simulaciones, -1)[:, :n]
    sims = rp[np.minimum(idx, n - 1)]
    eq = np.cumprod(1.0 + sims, axis=1)
    total = eq[:, -1] - 1.0
    pico = np.maximum.accumulate(np.maximum(eq, 1.0), axis=1)
    dd = ((eq - pico) / pico).min(axis=1)

    def pct(x: np.ndarray) -> dict[str, float]:
        return {f"p{q}": float(np.percentile(x, q)) for q in (5, 50, 95)}

    return ResultadoMC(simulaciones, pct(total), pct(dd), float((total < 0).mean()))


def redundantes(
    pearson: np.ndarray, umbral: float = UMBRAL_REDUNDANCIA
) -> list[tuple[int, int, float]]:
    k = pearson.shape[0]
    return [
        (i, j, float(pearson[i, j]))
        for i in range(k)
        for j in range(i + 1, k)
        if pearson[i, j] >= umbral
    ]


def deja_uno_fuera(r: np.ndarray, metodo: MetodoPesos) -> list[dict[str, float]]:
    """Las métricas del conjunto sin cada estrategia (con sus pesos recalculados)."""
    k = r.shape[1]
    out = []
    for i in range(k):
        resto = np.delete(r, i, axis=1)
        out.append(
            metricas(resto @ pesos(resto, metodo)) if resto.shape[1] else metricas(np.zeros(0))
        )
    return out


def repartir_riesgo(total_pct: float, w: np.ndarray) -> list[float]:
    """El límite de riesgo del portafolio (por operación, en %) repartido según los pesos."""
    return [float(total_pct * x) for x in w]
