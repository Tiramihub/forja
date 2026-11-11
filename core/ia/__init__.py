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
- **enjambre:** «modelos» modelos que votan (ADR-0045), alternando un perceptrón y un árbol, cada
  uno con su muestra bootstrap y su semilla (semilla + i). Cada modelo vota subida si su
  probabilidad pasa de 0,5; la probabilidad del enjambre es la media de las suyas.
"""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import numpy as np

# Los nodos de IA que se entrenan (y se congelan); los demás son lógica sobre sus entradas.
ENTRENADOS = (
    "ia.perceptron", "ia.bosque", "ia.enjambre", "ia.qlearning", "ia.lstm", "filtro.regimen_hmm",
)  # fmt: skip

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


def dentro_de_muestra(ts: np.ndarray, p: dict[str, Any]) -> np.ndarray:
    """Las barras con que se entrenó el modelo congelado (antes de su «hasta»): ahí sus resultados
    son dentro de muestra y el nodo se evalúa en walk-forward (ADR-0043). Ninguna si se pide el
    congelado en todas (la paridad y el golden, como el EA). Sin «hasta», todas."""
    if "modelo" not in p or p.get("congelado_siempre"):
        return np.zeros(len(ts), bool)
    hasta = p["modelo"].get("hasta")
    if hasta is None:
        return np.ones(len(ts), bool)
    momento = datetime.fromisoformat(str(hasta))
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=UTC)
    out: np.ndarray = ts < int(momento.timestamp() * 10**9)
    return out


def mezclar(
    congelado: np.ndarray, dentro: np.ndarray, walk: Callable[[int], np.ndarray]
) -> np.ndarray:
    """El congelado, con el walk-forward (sobre las primeras k barras) donde el modelo ya vio los
    datos. `dentro` es un prefijo: las barras van en orden."""
    if not dentro.any():
        return congelado
    k = int(np.flatnonzero(dentro)[-1]) + 1
    out = np.array(congelado, copy=True)
    out[:k] = walk(k)
    return out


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


# --- enjambre --------------------------------------------------------------------------------


def entrenar_enjambre(
    x: np.ndarray, y: np.ndarray, semilla: int, modelos: int, profundidad: int
) -> dict[str, Any]:
    lista = []
    for i in range(modelos):
        if i % 2 == 0:
            rng = np.random.default_rng(semilla + i)
            muestra = rng.integers(0, len(y), len(y))
            xs, ys = x[muestra], y[muestra]
            if 0 < ys.mean() < 1:
                lista.append(entrenar_perceptron(xs, ys, semilla + i))
                continue
        lista.append(entrenar_bosque(x, y, semilla + i, 1, profundidad))
    return {"tipo": "enjambre", "modelos": lista}


def votos_enjambre(m: dict[str, Any], x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Los votos de subida y la probabilidad media, modelo a modelo en orden, como el EA."""
    votos = np.zeros(len(x))
    suma = np.zeros(len(x))
    for sub in m["modelos"]:
        p = predecir(sub, x)
        votos = votos + (np.nan_to_num(p, nan=0.0) > 0.5)
        suma = suma + p
    prob: np.ndarray = suma / len(m["modelos"])
    malo = ~np.isfinite(x).all(axis=1)
    votos[malo] = np.nan
    prob[malo] = np.nan
    return votos, prob


# --- walk-forward y congelado ---------------------------------------------------------------


def entrenar(tipo: str, x: np.ndarray, y: np.ndarray, p: dict[str, Any]) -> dict[str, Any]:
    if tipo == "ia.perceptron":
        return entrenar_perceptron(x, y, int(p["semilla"]))
    if tipo == "ia.enjambre":
        return entrenar_enjambre(x, y, int(p["semilla"]), int(p["modelos"]), int(p["profundidad"]))
    return entrenar_bosque(x, y, int(p["semilla"]), int(p["arboles"]), int(p["profundidad"]))


def predecir(m: dict[str, Any], x: np.ndarray) -> np.ndarray:
    if m["tipo"] == "perceptron":
        return predecir_perceptron(m, x)
    if m["tipo"] == "enjambre":
        return votos_enjambre(m, x)[1]
    return predecir_bosque(m, x)


def muestras(x: np.ndarray, y: np.ndarray, desde: int, hasta: int) -> tuple[np.ndarray, np.ndarray]:
    sel = np.arange(max(0, desde), max(0, hasta))
    ok = np.isfinite(x[sel]).all(axis=1) & np.isfinite(y[sel])
    return x[sel[ok]], y[sel[ok]]


def walk_forward(tipo: str, x: np.ndarray, c: np.ndarray, p: dict[str, Any]) -> np.ndarray:
    """La probabilidad de subida en cada barra, sin mirar el futuro."""
    return walk_forward_modelos(tipo, x, c, p, lambda m, xs: predecir(m, xs))


def walk_forward_modelos(
    tipo: str,
    x: np.ndarray,
    c: np.ndarray,
    p: dict[str, Any],
    usar: Any,
) -> np.ndarray:
    """Lo que `usar(modelo, x)` da en cada barra con el modelo de su tramo, sin mirar el futuro."""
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
            prob[t:fin] = usar(entrenar(tipo, xs, ys, p), x[t:fin])
        t = fin
    return prob


def congelar(tipo: str, x: np.ndarray, c: np.ndarray, p: dict[str, Any]) -> dict[str, Any]:
    """El modelo con todas las barras cuya etiqueta se conoce: el que se exporta."""
    if tipo == "ia.qlearning":
        from core.ia import qlearning

        return qlearning.congelar(x, c, p)
    if tipo == "ia.lstm":
        from core.ia import lstm

        return lstm.congelar(x, c, p)
    if tipo == "filtro.regimen_hmm":
        from core.regime import hmm

        return hmm.entrenar(hmm.rasgos(c, int(p["ventana"])), int(p["estados"]))
    y = etiquetas(c, int(p["horizonte"]))
    xs, ys = muestras(x, y, 0, len(c))
    if len(ys) < 50 or not 0 < ys.mean() < 1:
        raise ValueError("no hay muestras suficientes para entrenar el modelo")
    m = entrenar(tipo, xs, ys, p)
    m["muestras"] = len(ys)
    m["rasgos"] = int(x.shape[1])
    return m
