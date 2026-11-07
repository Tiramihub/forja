"""Exponente de Hurst por análisis R/S (rango reescalado) de los retornos (plan de la Fase 4, §6).

Lo usa la huella del bot para decir si un activo tiende a seguir su movimiento (H > 0,5) o a
revertirlo (H < 0,5). No es un nodo del grafo: no entra en ninguna señal ni en el EA.

- Retornos logarítmicos del cierre. Para cada tamaño de bloque n (escala geométrica entre
  `minimo` y la cuarta parte de la serie), la serie se parte en bloques de n sin solaparse; en
  cada bloque, R = rango de las desviaciones acumuladas respecto a su media y S = su desviación
  típica poblacional. R/S(n) es la media de R/S en los bloques con S > 0.
- H sin corregir es la pendiente de log R/S(n) frente a log n (mínimos cuadrados). En muestras
  cortas sobrestima: en ruido blanco da ≈ 0,55-0,6.
- **H corregido (el que se usa):** 0,5 + la pendiente de log(R/S(n) / E[R/S(n)]), con E[R/S] el
  valor esperado en ruido blanco de Anis y Lloyd, con la corrección de Peters. En ruido blanco da
  ≈ 0,5 a cualquier tamaño.
- La huella habla de «tendencia» o «reversión» solo fuera de una zona neutra (`perfil_hurst`).
"""

import math
from dataclasses import dataclass

import numpy as np

MINIMO_BLOQUE = 8
MINIMO_DATOS = 4 * 4 * MINIMO_BLOQUE  # cuatro tamaños de bloque, de al menos cuatro bloques
# Margen alrededor de 0,5 en que la serie se trata como un paseo aleatorio (sesgo de R/S y ruido).
ZONA_NEUTRA = 0.05


@dataclass(frozen=True)
class Hurst:
    h: float  # corregido (Anis-Lloyd-Peters)
    h_sin_corregir: float
    tamanos: list[int]
    rs: list[float]
    datos: int


def rs_esperado(n: int) -> float:
    """E[R/S] de un bloque de n datos de ruido blanco (Anis y Lloyd, 1976, con la corrección
    (n - 0,5)/n de Peters, 1994). Para n > 340, la aproximación de Stirling del cociente."""
    suma = sum(math.sqrt((n - i) / i) for i in range(1, n))
    if n <= 340:
        factor = math.exp(math.lgamma((n - 1) / 2) - math.lgamma(n / 2)) / math.sqrt(math.pi)
    else:
        factor = 1 / math.sqrt(n * math.pi / 2)
    return (n - 0.5) / n * factor * suma


def _rs(x: np.ndarray, n: int) -> float:
    k = len(x) // n
    bloques = x[: k * n].reshape(k, n)
    dev = bloques - bloques.mean(axis=1, keepdims=True)
    acum = np.cumsum(dev, axis=1)
    r = acum.max(axis=1) - acum.min(axis=1)
    s = bloques.std(axis=1)
    ok = s > 0
    return float(np.mean(r[ok] / s[ok])) if ok.any() else float("nan")


def tamanos_bloque(datos: int, minimo: int = MINIMO_BLOQUE, cuantos: int = 12) -> list[int]:
    """Tamaños de bloque en escala geométrica, de `minimo` a la cuarta parte de los datos."""
    maximo = datos // 4
    if maximo < minimo:
        return []
    t = np.unique(np.geomspace(minimo, maximo, cuantos).astype(int))
    return [int(v) for v in t]


def hurst_rs(retornos: np.ndarray, minimo: int = MINIMO_BLOQUE) -> Hurst:
    """H por R/S de una serie de retornos. ValueError si no hay datos para cuatro tamaños."""
    x = np.asarray(retornos, np.float64)
    x = x[np.isfinite(x)]
    if len(x) < MINIMO_DATOS:
        raise ValueError(f"hacen falta al menos {MINIMO_DATOS} retornos para el Hurst")
    tamanos = tamanos_bloque(len(x), minimo)
    rs = [_rs(x, n) for n in tamanos]
    ok = [(n, v) for n, v in zip(tamanos, rs, strict=True) if np.isfinite(v) and v > 0]
    if len(ok) < 4:
        raise ValueError("la serie no tiene variación suficiente para el Hurst")
    ln = np.log([n for n, _ in ok])
    lr = np.log([v for _, v in ok])
    le = np.log([rs_esperado(n) for n, _ in ok])
    crudo = float(np.polyfit(ln, lr, 1)[0])
    corregido = 0.5 + float(np.polyfit(ln, lr - le, 1)[0])
    return Hurst(
        h=corregido,
        h_sin_corregir=crudo,
        tamanos=[n for n, _ in ok],
        rs=[v for _, v in ok],
        datos=len(x),
    )


def hurst_de_cierres(cierres: np.ndarray) -> Hurst:
    """H de los retornos logarítmicos de una serie de cierres."""
    c = np.asarray(cierres, np.float64)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.diff(np.log(np.where(c > 0, c, np.nan)))
    return hurst_rs(r)


def perfil_hurst(h: float) -> str:
    """'tendencia', 'reversion' o 'aleatorio' (dentro de la zona neutra alrededor de 0,5)."""
    if h > 0.5 + ZONA_NEUTRA:
        return "tendencia"
    if h < 0.5 - ZONA_NEUTRA:
        return "reversion"
    return "aleatorio"
