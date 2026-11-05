"""Salud, riesgo y estilo del grafo: la barra superior del lienzo (§6, ADR-0019; plan de la Fase 4,
§5).

- **Salud:** el % de comprobaciones que pasa el grafo. Son las reglas G01-G12 y las de la
  auditoría fija de §6 que no necesitan IA: sin stop, riesgo por operación mayor del 2 %,
  condiciones contradictorias, parámetros en el borde de su rango y, con un backtest, demasiados
  parámetros para las operaciones.
- **Riesgo:** el % del capital en riesgo por operación, por el máximo de posiciones a la vez. Con
  lote fijo depende del precio y del stop, así que no se da.
- **Estilo:** scalping, intradía o swing, por el timeframe y la salida por tiempo; con un backtest,
  por la duración mediana real.
"""

from dataclasses import dataclass
from typing import Literal

from core.graph.catalogo import CATALOGO, Catalogo
from core.graph.esquema import Grafo, ParamNumerico
from core.graph.validar import partir_referencia, validar

RIESGO_MAX_PCT = 2.0
# Operaciones por parámetro optimizable por debajo de las cuales el grafo tiene demasiados nodos
# para lo que opera.
OPERACIONES_POR_PARAMETRO = 30
MINUTOS = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D1": 1440}

Estilo = Literal["scalping", "intradia", "swing"]


@dataclass(frozen=True)
class Fallo:
    codigo: str
    nodo: str | None
    mensaje: str


@dataclass(frozen=True)
class Salud:
    pct: float
    comprobaciones: int
    fallos: list[Fallo]


@dataclass(frozen=True)
class Riesgo:
    pct: float | None  # None: depende del precio (lote fijo)
    por_orden: dict[str, float | None]


def _orden_de(nodo_ref: str | None) -> str | None:
    if nodo_ref is None:
        return None
    partes = partir_referencia(nodo_ref)
    return partes[0] if partes else None


def _max_posiciones(grafo: Grafo, orden: str) -> int:
    n = next(x for x in grafo.nodos if x.id == orden)
    p = n.params.get("max_posiciones")
    return int(p.valor) if isinstance(p, ParamNumerico) else 1


def riesgo(grafo: Grafo, *, capital: float = 10_000.0, catalogo: Catalogo = CATALOGO) -> Riesgo:
    por_orden: dict[str, float | None] = {}
    for n in grafo.nodos:
        if catalogo.obtener(n.tipo).categoria != "riesgo":
            continue
        orden = _orden_de(n.entradas.get("orden"))
        if orden is None:
            continue
        valor: float | None = None
        if n.tipo == "riesgo.porcentaje":
            valor = float(n.params["riesgo_pct"].valor)
        elif n.tipo == "riesgo.dinero":
            valor = 100.0 * float(n.params["importe"].valor) / capital
        por_orden[orden] = None if valor is None else valor * _max_posiciones(grafo, orden)
    conocidos = [v for v in por_orden.values() if v is not None]
    pct = max(conocidos) if conocidos and len(conocidos) == len(por_orden) else None
    return Riesgo(pct, por_orden)


def _contradicciones(grafo: Grafo) -> list[Fallo]:
    """Un `y` de una señal y su negación nunca se cumple."""
    niega = {n.id: n.entradas.get("a") for n in grafo.nodos if n.tipo == "logica.no"}
    fallos = []
    for n in grafo.nodos:
        if n.tipo != "logica.y":
            continue
        refs = {_orden_de(r) for r in n.entradas.values()}
        for r in n.entradas.values():
            nodo = _orden_de(r)
            if nodo in niega and _orden_de(niega[nodo]) in refs:
                fallos.append(Fallo("contradiccion", n.id, "combina una señal con su negación: "
                                    "nunca se cumple"))  # fmt: skip
                break
    return fallos


def _bordes(grafo: Grafo) -> list[Fallo]:
    fallos = []
    for n in grafo.nodos:
        for nombre, p in n.params.items():
            if not isinstance(p, ParamNumerico) or not p.optimizable or p.min is None:
                continue
            if p.valor in (p.min, p.max):
                fallos.append(Fallo("borde_de_rango", n.id, f"{nombre} = {p.valor:g} está en el "
                                    "borde de su rango: el óptimo puede estar fuera"))  # fmt: skip
    return fallos


def _optimizables(grafo: Grafo) -> int:
    return sum(1 for n in grafo.nodos for p in n.params.values() if p.optimizable)


def salud(
    grafo: Grafo, *, operaciones: int | None = None, capital: float = 10_000.0,
    catalogo: Catalogo = CATALOGO,
) -> Salud:  # fmt: skip
    """`operaciones`: las de un backtest de este grafo, si lo hay."""
    fallos = [Fallo(e.codigo, e.nodo, e.mensaje) for e in validar(grafo, catalogo)]
    comprobaciones = 12  # G01-G12
    r = riesgo(grafo, capital=capital, catalogo=catalogo)
    comprobaciones += 1
    for orden, v in r.por_orden.items():
        if v is not None and v > RIESGO_MAX_PCT:
            fallos.append(Fallo("riesgo_alto", orden, f"arriesga un {v:g} % por operación, más "
                                f"del {RIESGO_MAX_PCT:g} %"))  # fmt: skip
    comprobaciones += 2
    fallos += _contradicciones(grafo) + _bordes(grafo)
    if operaciones is not None:
        comprobaciones += 1
        k = _optimizables(grafo)
        if k and operaciones < OPERACIONES_POR_PARAMETRO * k:
            mensaje = (
                f"{operaciones} operaciones para {k} parámetros: menos de "
                f"{OPERACIONES_POR_PARAMETRO} por parámetro"
            )
            fallos.append(Fallo("pocas_operaciones", None, mensaje))
    malas = len({f.codigo for f in fallos})
    pct = 100.0 * max(0, comprobaciones - malas) / comprobaciones
    return Salud(round(pct, 1), comprobaciones, fallos)


def estilo(grafo: Grafo, *, duracion_mediana_min: float | None = None) -> Estilo:
    """Por la duración mediana real si la hay; si no, por el timeframe y la salida por tiempo."""
    if duracion_mediana_min is not None:
        if duracion_mediana_min < 60:
            return "scalping"
        return "intradia" if duracion_mediana_min < 1440 else "swing"
    tf = MINUTOS[grafo.timeframe]
    for n in grafo.nodos:
        if n.tipo != "salida.tiempo":
            continue
        modo = n.params["modo"].valor
        if modo == "fin_dia":
            return "scalping" if tf <= 5 else "intradia"
        dur = tf * float(n.params["barras"].valor)
        return estilo(grafo, duracion_mediana_min=dur)
    if tf <= 5:
        return "scalping"
    return "intradia" if tf <= 60 else "swing"
