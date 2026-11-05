"""Vista previa de señales, Flow Heatmap y diagnóstico de estrategia (§6, ADR-0019; plan de la
Fase 4, §5).

- Usan las series que evalúa `compilar.evaluar_series`, las mismas del motor: no recalculan nada.
- **Solo enseñan señales, nunca resultados** (ADR-0036): ni operaciones, ni beneficio, ni
  métricas. Por eso no son pruebas y no se registran.
- El mercado que reciben ya está cortado en el holdout (`core/flujos/vista.py`, ADR-0037).
- La señal de la barra j se decide en su cierre y la entrada se dibuja en la apertura de la
  barra j + 1, como la ejecuta el motor.
"""

from dataclasses import dataclass

import numpy as np

from core.engine.compilar import Evaluacion, evaluar_series
from core.engine.mercado import Mercado
from core.graph.catalogo import CATALOGO, Catalogo
from core.graph.esquema import Grafo
from core.graph.tipos import TipoPuerto
from core.graph.validar import partir_referencia

BOOLEANOS = (TipoPuerto.SENAL, TipoPuerto.EVENTO)


@dataclass(frozen=True)
class VistaPrevia:
    ts: np.ndarray  # apertura de cada barra de la estrategia de la ventana
    o: np.ndarray
    h: np.ndarray
    lo: np.ndarray
    c: np.ndarray
    senales: dict[str, list[int]]  # orden -> barras (de la ventana) con la señal al cierre
    entradas: dict[str, list[int]]  # orden -> barra de la entrada (j + 1; -1 si no existe aún)


@dataclass(frozen=True)
class Cable:
    origen: str  # "nodo.puerto"
    destino: str  # "nodo.entrada"
    pct: float  # % de las barras con datos en que la señal llega encendida
    barras: int


@dataclass(frozen=True)
class DiagnosticoY:
    nodo: str
    entradas: dict[str, str]  # entrada -> origen
    apaga_sola: dict[str, float]  # entrada -> % de barras en que solo ella apaga el `y`
    bloquea: str  # la entrada que más veces lo apaga sola


@dataclass(frozen=True)
class Orden:
    orden: str
    senales: int
    pct: float


@dataclass(frozen=True)
class Flujo:
    cables: list[Cable]
    diagnostico: list[DiagnosticoY]
    ordenes: list[Orden]


def _booleano(v: np.ndarray) -> np.ndarray:
    b: np.ndarray = np.nan_to_num(np.asarray(v, np.float64), nan=0.0) != 0.0
    return b


def _ref(ref: str, catalogo: Catalogo, grafo: Grafo) -> tuple[str, str]:
    partes = partir_referencia(ref)
    assert partes is not None and partes[1] is not None, ref  # el grafo viene de cargar()
    return partes[0], partes[1]


def _tipo_salida(nodo: str, puerto: str, grafo: Grafo, catalogo: Catalogo) -> TipoPuerto | None:
    n = next((x for x in grafo.nodos if x.id == nodo), None)
    tipo = catalogo.obtener(n.tipo) if n is not None else catalogo.fuente(nodo)
    if tipo is None:
        return None
    t: TipoPuerto | None = tipo.salidas.get(puerto)
    return t


def _ordenes(grafo: Grafo, catalogo: Catalogo) -> list[str]:
    return [n.id for n in grafo.nodos if catalogo.obtener(n.tipo).categoria == "orden"]


def _senal_de(orden: str, grafo: Grafo, ev: Evaluacion) -> np.ndarray:
    n = next(x for x in grafo.nodos if x.id == orden)
    return _booleano(ev.resolver(n.entradas["senal"]))


def vista_previa(
    grafo: Grafo, m: Mercado, *, ventana: int = 500, catalogo: Catalogo = CATALOGO
) -> VistaPrevia:
    """Las últimas `ventana` barras de la estrategia, con las señales de cada orden."""
    ev = evaluar_series(grafo, m, catalogo)
    nj = m.barra.n
    desde = max(0, nj - ventana)
    b = m.barra
    senales: dict[str, list[int]] = {}
    entradas: dict[str, list[int]] = {}
    for orden in _ordenes(grafo, catalogo):
        idx = np.flatnonzero(_senal_de(orden, grafo, ev)[desde:])
        senales[orden] = idx.tolist()
        # La entrada va en la apertura de la barra siguiente; la última aún no la tiene.
        entradas[orden] = [int(j + 1) if desde + j + 1 < nj else -1 for j in idx]
    return VistaPrevia(
        b.ts[desde:], b.o[desde:], b.h[desde:], b.lo[desde:], b.c[desde:], senales, entradas
    )


def flujo(grafo: Grafo, m: Mercado, catalogo: Catalogo = CATALOGO) -> Flujo:
    """Cuánto pasa la señal por cada cable booleano, qué entrada apaga cada `y` y cuántas
    señales llegan a cada orden, sobre todas las barras del mercado recibido."""
    ev = evaluar_series(grafo, m, catalogo)
    cables: list[Cable] = []
    diagnostico: list[DiagnosticoY] = []
    for n in grafo.nodos:
        for entrada, ref in n.entradas.items():
            origen = _ref(ref, catalogo, grafo)
            if _tipo_salida(*origen, grafo, catalogo) not in BOOLEANOS:
                continue
            v = _booleano(ev.resolver(ref))
            cables.append(Cable(f"{origen[0]}.{origen[1]}", f"{n.id}.{entrada}",
                                100.0 * float(v.mean()) if len(v) else 0.0, len(v)))  # fmt: skip
        if n.tipo == "logica.y":
            vals = {k: _booleano(ev.resolver(r)) for k, r in n.entradas.items()}
            total = len(next(iter(vals.values())))
            apaga = {}
            for k, v in vals.items():
                otras = np.ones(total, bool)
                for k2, v2 in vals.items():
                    if k2 != k:
                        otras &= v2
                apaga[k] = 100.0 * float((~v & otras).mean()) if total else 0.0
            # Si ninguna la apaga sola, la que más veces está apagada.
            apagadas = {k: float((~v).mean()) for k, v in vals.items()}
            bloquea = max(vals, key=lambda k: (apaga[k], apagadas[k]))
            origenes = {k: ".".join(_ref(r, catalogo, grafo)) for k, r in n.entradas.items()}
            diagnostico.append(DiagnosticoY(n.id, origenes, apaga, bloquea))
    ordenes = []
    for orden in _ordenes(grafo, catalogo):
        s = _senal_de(orden, grafo, ev)
        ordenes.append(Orden(orden, int(s.sum()), 100.0 * float(s.mean()) if len(s) else 0.0))
    return Flujo(cables, diagnostico, ordenes)
