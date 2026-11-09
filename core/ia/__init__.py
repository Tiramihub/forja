"""Nodos de IA (ADR-0017, ADR-0043): se entrenan solo en walk-forward y se congelan al exportar.

La etiqueta de la barra s es si el cierre de s + h supera al de s (h, el horizonte). Sin modelo
congelado, el nodo se evalúa en walk-forward: cada `reentreno` barras se entrena con las `ventana`
barras anteriores cuya etiqueta ya se conoce (s + h ≤ t) y se predice hasta el siguiente reentreno.
Nada mira el futuro: el modelo que predice la barra t solo vio cierres hasta t.

Con el modelo congelado en el grafo (`Nodo.modelo`), el motor y el EA evalúan ese mismo modelo en
todas las barras: es lo que se exporta y lo que se compara en la paridad.

Modelos, todos en numpy y deterministas por semilla:
- **perceptron:** regresión logística (un perceptrón con salida sigmoide) sobre los rasgos
  estandarizados, por descenso de gradiente con L2.
- **bosque:** bosque aleatorio de árboles CART (Gini), con muestras bootstrap y raíz de los rasgos
  en cada corte; la probabilidad es la media de las hojas.
"""

from typing import Any

import numpy as np

ITERACIONES = 300
APRENDIZAJE = 0.5
L2 = 1e-3


def etiquetas(c: np.ndarray, h: int) -> np.ndarray:
    """1 si el cierre de s + h supera al de s; NaN donde aún no se sabe."""
    y = np.full(len(c), np.nan)
    if len(c) > h:
        y[:-h] = (c[h:] > c[:-h]).astype(float)
    return y


def _estandarizar(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    media = x.mean(axis=0)
    desv = x.std(axis=0)
    desv[desv == 0] = 1.0
    return media, desv


# --- perceptrón (regresión logística) -------------------------------------------------------------


def entrenar_perceptron(x: np.ndarray, y: np.ndarray, semilla: int) -> dict[str, Any]:
    media, desv = _estandarizar(x)
    z = (x - media) / desv
    rng = np.random.default_rng(semilla)
    w = rng.normal(0.0, 0.01, z.shape[1])
    b = 0.0
    n = len(y)
    for _ in range(ITERACIONES):
        p = 1.0 / (1.0 + np.exp(-np.clip(z @ w + b, -30.0, 30.0)))
        g = p - y
        w -= APRENDIZAJE * (z.T @ g / n + L2 * w)
        b -= APRENDIZAJE * float(g.mean())
    return {
        "tipo": "perceptron",
        "media": media.tolist(),
        "desv": desv.tolist(),
        "pesos": w.tolist(),
        "sesgo": float(b),
    }


def predecir_perceptron(m: dict[str, Any], x: np.ndarray) -> np.ndarray:
    """La probabilidad de subida. La suma va rasgo a rasgo y después el sesgo, como el EA."""
    media, desv, w = (np.asarray(m[k], np.float64) for k in ("media", "desv", "pesos"))
    zs = (x - media) / desv
    s = np.zeros(len(x))
    for k in range(len(w)):
        s = s + w[k] * zs[:, k]
    s = s + float(m["sesgo"])
    out: np.ndarray = 1.0 / (1.0 + np.exp(-np.clip(s, -30.0, 30.0)))
    out[~np.isfinite(x).all(axis=1)] = np.nan
    return out


# --- bosque aleatorio (CART) ----------------------------------------------------------------


def _arbol(
    x: np.ndarray, y: np.ndarray, profundidad: int, rng: np.random.Generator, min_hoja: int = 5
) -> dict[str, list[Any]]:
    rasgo: list[int] = []
    umbral: list[float] = []
    izq: list[int] = []
    der: list[int] = []
    valor: list[float] = []
    k = x.shape[1]
    m = max(1, int(np.sqrt(k)))

    def nodo(idx: np.ndarray, nivel: int) -> int:
        i = len(rasgo)
        rasgo.append(-1)
        umbral.append(0.0)
        izq.append(-1)
        der.append(-1)
        valor.append(float(y[idx].mean()) if len(idx) else 0.5)
        if nivel >= profundidad or len(idx) < 2 * min_hoja or y[idx].min() == y[idx].max():
            return i
        mejor = (np.inf, -1, 0.0)
        for f in sorted(rng.choice(k, m, replace=False).tolist()):
            v = x[idx, f]
            cortes = np.unique(np.quantile(v, np.linspace(0.1, 0.9, 9)))
            for u in cortes:
                a = idx[v <= u]
                bb = idx[v > u]
                if len(a) < min_hoja or len(bb) < min_hoja:
                    continue
                pa, pb = y[a].mean(), y[bb].mean()
                gini = len(a) * pa * (1 - pa) + len(bb) * pb * (1 - pb)
                if gini < mejor[0] - 1e-12:
                    mejor = (gini, f, float(u))
        if mejor[1] < 0:
            return i
        f, u = mejor[1], mejor[2]
        rasgo[i] = f
        umbral[i] = u
        izq[i] = nodo(idx[x[idx, f] <= u], nivel + 1)
        der[i] = nodo(idx[x[idx, f] > u], nivel + 1)
        return i

    nodo(np.arange(len(y)), 0)
    return {"rasgo": rasgo, "umbral": umbral, "izq": izq, "der": der, "valor": valor}


def entrenar_bosque(
    x: np.ndarray, y: np.ndarray, semilla: int, arboles: int, profundidad: int
) -> dict[str, Any]:
    rng = np.random.default_rng(semilla)
    lista = []
    for _ in range(arboles):
        muestra = rng.integers(0, len(y), len(y))
        lista.append(_arbol(x[muestra], y[muestra], profundidad, rng))
    return {"tipo": "bosque", "arboles": lista}


def predecir_bosque(m: dict[str, Any], x: np.ndarray) -> np.ndarray:
    """La media de las hojas, árbol a árbol en orden, como el EA."""
    n = len(x)
    suma = np.zeros(n)
    for a in m["arboles"]:
        rasgo, umbral = a["rasgo"], a["umbral"]
        izq, der, valor = a["izq"], a["der"], a["valor"]
        hoja = np.empty(n)
        for t in range(n):
            i = 0
            while rasgo[i] >= 0:
                i = izq[i] if x[t, rasgo[i]] <= umbral[i] else der[i]
            hoja[t] = valor[i]
        suma = suma + hoja
    out: np.ndarray = suma / len(m["arboles"])
    out[~np.isfinite(x).all(axis=1)] = np.nan
    return out


# --- walk-forward y congelado ---------------------------------------------------------------


def entrenar(tipo: str, x: np.ndarray, y: np.ndarray, p: dict[str, Any]) -> dict[str, Any]:
    if tipo == "ia.perceptron":
        return entrenar_perceptron(x, y, int(p["semilla"]))
    return entrenar_bosque(x, y, int(p["semilla"]), int(p["arboles"]), int(p["profundidad"]))


def predecir(m: dict[str, Any], x: np.ndarray) -> np.ndarray:
    if m["tipo"] == "perceptron":
        return predecir_perceptron(m, x)
    return predecir_bosque(m, x)


def muestras(x: np.ndarray, y: np.ndarray, desde: int, hasta: int) -> tuple[np.ndarray, np.ndarray]:
    sel = np.arange(max(0, desde), max(0, hasta))
    ok = np.isfinite(x[sel]).all(axis=1) & np.isfinite(y[sel])
    return x[sel[ok]], y[sel[ok]]


def walk_forward(tipo: str, x: np.ndarray, c: np.ndarray, p: dict[str, Any]) -> np.ndarray:
    """La probabilidad de subida en cada barra, sin mirar el futuro."""
    n = len(c)
    h, ventana, cada = int(p["horizonte"]), int(p["ventana"]), int(p["reentreno"])
    y = etiquetas(c, h)
    prob = np.full(n, np.nan)
    t = ventana + h
    while t < n:
        # En la barra t se conocen las etiquetas de s ≤ t − h.
        xs, ys = muestras(x, y, t - h - ventana + 1, t - h + 1)
        fin = min(n, t + cada)
        if len(ys) >= 50 and 0 < ys.mean() < 1:
            prob[t:fin] = predecir(entrenar(tipo, xs, ys, p), x[t:fin])
        t = fin
    return prob


def congelar(tipo: str, x: np.ndarray, c: np.ndarray, p: dict[str, Any]) -> dict[str, Any]:
    """El modelo con todas las barras cuya etiqueta se conoce: el que se exporta."""
    y = etiquetas(c, int(p["horizonte"]))
    xs, ys = muestras(x, y, 0, len(c))
    if len(ys) < 50 or not 0 < ys.mean() < 1:
        raise ValueError("no hay muestras suficientes para entrenar el modelo")
    m = entrenar(tipo, xs, ys, p)
    m["muestras"] = len(ys)
    return m
