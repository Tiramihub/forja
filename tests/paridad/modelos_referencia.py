"""Los modelos de referencia del golden de modelos congelados (plan de la fase 3 §8): pequeños y
entrenados aquí, deterministas, con NumPy. No predicen nada: solo comprueban que Python y MT5
evalúan igual."""

import base64
from itertools import product

import numpy as np

from core.mql.modelos import Arbol, Bosque, Modelo, Onnx, Pesos, TablaQ

RASGOS = 3
SEMILLA = 20261104


def rejilla() -> list[tuple[float, ...]]:
    """Las entradas donde se compara: también justo en los umbrales."""
    valores = (-2.0, -1.0, -0.25, 0.0, 0.125, 0.5, 1.0, 2.0)
    return [tuple(v) for v in product(valores, repeat=RASGOS)]


def _muestra() -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.Generator(np.random.PCG64(SEMILLA))
    x = rng.normal(size=(400, RASGOS))
    y = ((x[:, 0] + 0.5 * x[:, 1] - 0.25 * x[:, 2] + rng.normal(0, 0.3, 400)) > 0) * 1.0
    return x, y


def _tocon(x: np.ndarray, y: np.ndarray, rasgo: int) -> Arbol:
    """Un árbol de dos niveles: en cada rama, el corte de menor error cuadrático."""

    def corte(sel: np.ndarray, r: int) -> float:
        candidatos = np.quantile(x[sel, r], [0.25, 0.5, 0.75])
        errores = [
            np.var(y[sel & (x[:, r] <= c)]) * (sel & (x[:, r] <= c)).sum()
            + np.var(y[sel & (x[:, r] > c)]) * (sel & (x[:, r] > c)).sum()
            for c in candidatos
        ]
        return float(np.round(candidatos[int(np.argmin(errores))], 6))

    todo = np.ones(len(y), bool)
    c0 = corte(todo, rasgo)
    izq = x[:, rasgo] <= c0
    otro = (rasgo + 1) % RASGOS
    c1, c2 = corte(izq, otro), corte(~izq, otro)

    def media(sel: np.ndarray) -> float:
        return float(np.round(y[sel].mean(), 6))

    return Arbol(
        rasgo=(rasgo, otro, -1, -1, otro, -1, -1),
        umbral=(c0, c1, 0.0, 0.0, c2, 0.0, 0.0),
        izq=(1, 2, -1, -1, 5, -1, -1),
        der=(4, 3, -1, -1, 6, -1, -1),
        valor=(
            0.0,
            0.0,
            media(izq & (x[:, otro] <= c1)),
            media(izq & (x[:, otro] > c1)),
            0.0,
            media(~izq & (x[:, otro] <= c2)),
            media(~izq & (x[:, otro] > c2)),
        ),
    )


def bosque() -> Bosque:
    x, y = _muestra()
    return Bosque(tuple(_tocon(x, y, r) for r in range(RASGOS)))


def _perceptron() -> tuple[tuple[float, ...], float]:
    x, y = _muestra()
    w = np.zeros(RASGOS)
    b = 0.0
    for _ in range(20):
        for xi, yi in zip(x, y, strict=True):
            error = yi - (1.0 if w @ xi + b > 0 else 0.0)
            w = w + 0.1 * error * xi
            b += 0.1 * error
    return tuple(float(np.round(v, 6)) for v in w), float(np.round(b, 6))


def perceptron() -> Pesos:
    w, b = _perceptron()
    return Pesos(w, b, "escalon")


def logistica() -> Pesos:
    w, b = _perceptron()
    return Pesos(w, b, "sigmoide")


def tabla_q() -> TablaQ:
    """Valores de una tabla sembrada: la prueba es el estado y la acción, no el aprendizaje."""
    rng = np.random.Generator(np.random.PCG64(SEMILLA))
    cortes = ((-0.5, 0.5), (0.0,), (-1.0, 0.0, 1.0))
    estados = 3 * 2 * 4
    q = np.round(rng.normal(size=(estados, 4)), 6)
    return TablaQ(cortes, tuple(tuple(float(v) for v in fila) for fila in q))


def _varint(n: int) -> bytes:
    salida = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            salida.append(b | 0x80)
        else:
            salida.append(b)
            return bytes(salida)


def _campo(numero: int, datos: bytes) -> bytes:
    return _varint(numero << 3 | 2) + _varint(len(datos)) + datos


def _entero(numero: int, valor: int) -> bytes:
    return _varint(numero << 3) + _varint(valor)


def _tensor_info(nombre: str, dims: tuple[int, ...]) -> bytes:
    forma = b"".join(_campo(1, _entero(1, d)) for d in dims)
    tensor = _entero(1, 1) + _campo(2, forma)  # elem_type 1 = float
    return _campo(1, nombre.encode()) + _campo(2, _campo(1, tensor))


def _inicial(nombre: str, dims: tuple[int, ...], valores: tuple[float, ...]) -> bytes:
    crudo = np.asarray(valores, "<f4").tobytes()
    return (
        b"".join(_entero(1, d) for d in dims)
        + _entero(2, 1)
        + _campo(8, nombre.encode())
        + _campo(9, crudo)
    )


def _nodo(tipo: str, entradas: tuple[str, ...], salida: str) -> bytes:
    return (
        b"".join(_campo(1, e.encode()) for e in entradas)
        + _campo(2, salida.encode())
        + _campo(4, tipo.encode())
    )


def onnx_lineal() -> Onnx:
    """Un modelo ONNX mínimo, escrito a mano para no añadir dependencias: w·x + b."""
    w, b = _perceptron()
    grafo = (
        _campo(1, _nodo("MatMul", ("x", "w"), "z"))
        + _campo(1, _nodo("Add", ("z", "b"), "y"))
        + _campo(2, b"forja")
        + _campo(5, _inicial("w", (RASGOS, 1), w))
        + _campo(5, _inicial("b", (1,), (b,)))
        + _campo(11, _tensor_info("x", (1, RASGOS)))
        + _campo(12, _tensor_info("y", (1, 1)))
    )
    modelo = _entero(1, 7) + _campo(7, grafo) + _campo(8, _entero(2, 13))

    return Onnx(base64.b64encode(modelo).decode("ascii"), RASGOS)


def referencia_onnx(x: tuple[float, ...]) -> float:
    """Lo que debe dar en float: MT5 calcula en 32 bits."""
    w, b = _perceptron()
    z = np.float32(0.0)
    for p, v in zip(w, x, strict=True):
        z = np.float32(z + np.float32(p) * np.float32(v))
    return float(np.float32(z + np.float32(b)))


MODELOS: dict[str, Modelo] = {}


def todos() -> dict[str, Modelo]:
    if not MODELOS:
        MODELOS.update(
            {
                "bosque": bosque(),
                "perceptron": perceptron(),
                "logistica": logistica(),
                "tabla_q": tabla_q(),
                "onnx": onnx_lineal(),
            }
        )
    return MODELOS
