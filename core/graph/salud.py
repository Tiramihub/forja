"""Salud, riesgo y estilo del grafo: la barra superior del lienzo (§6, ADR-0019; plan de la Fase 4,
§5).

- **Salud:** el % de comprobaciones que pasa el grafo. Son las reglas G01-G12 y las de la
  auditoría fija de §6 que no necesitan IA: sin stop, riesgo por operación mayor del 2 %,
  condiciones contradictorias, parámetros en el borde de su rango y, con un backtest, demasiados
  parámetros para las operaciones. La auditoría de la fase 6b añade: comparaciones opuestas unidas
  por un Y, una orden sin stop (con su excepción justificada) y la IA congelada sobre otro activo o
  antes del corte actual de su activo.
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


# Pares de operadores que nunca se cumplen a la vez sobre las mismas dos series.
_OPUESTOS = {
    frozenset({">", "<"}), frozenset({">", "<="}), frozenset({">=", "<"}),
    frozenset({"==", "!="}), frozenset({">", "=="}), frozenset({"<", "=="}),
}  # fmt: skip
_GIRO = {">": "<", "<": ">", ">=": "<=", "<=": ">=", "==": "==", "!=": "!="}


def _comparacion(grafo: Grafo, id_: str | None) -> tuple[str, str, str] | None:
    """(a, operador, b) de un logica.comparar, con a <= b (girando el operador)."""
    n = next((x for x in grafo.nodos if x.id == id_), None)
    if n is None or n.tipo != "logica.comparar":
        return None
    a, b = n.entradas.get("a"), n.entradas.get("b")
    op = n.params.get("operador")
    if a is None or b is None or op is None:
        return None
    o = str(op.valor)
    return (a, o, b) if a <= b else (b, _GIRO.get(o, o), a)


def _contradicciones(grafo: Grafo) -> list[Fallo]:
    """Un `y` de una señal y su negación, o de dos comparaciones opuestas de las mismas series
    (`a > b` y `a < b`), nunca se cumple."""
    niega = {n.id: n.entradas.get("a") for n in grafo.nodos if n.tipo == "logica.no"}
    fallos = []
    for n in grafo.nodos:
        if n.tipo != "logica.y":
            continue
        refs = {_orden_de(r) for r in n.entradas.values()}
        motivo = None
        for r in n.entradas.values():
            nodo = _orden_de(r)
            if nodo in niega and _orden_de(niega[nodo]) in refs:
                motivo = "combina una señal con su negación: nunca se cumple"
                break
        comps = [c for c in (_comparacion(grafo, x) for x in refs) if c is not None]
        for i, (a1, o1, b1) in enumerate(comps):
            for a2, o2, b2 in comps[i + 1 :]:
                if (a1, b1) == (a2, b2) and frozenset({o1, o2}) in _OPUESTOS:
                    motivo = f"combina {a1} {o1} {b1} con {a1} {o2} {b1}: nunca se cumplen a la vez"
        if motivo:
            fallos.append(Fallo("contradiccion", n.id, motivo))
    return fallos


def _sin_stop(grafo: Grafo) -> list[Fallo]:
    """Una excepción justificada deja pasar G09, pero la auditoría la sigue señalando."""
    if not (grafo.excepcion_sin_stop or "").strip():
        return []
    return [Fallo("sin_stop", None, f"opera sin stop de pérdida por la excepción: "
                  f"«{grafo.excepcion_sin_stop.strip()}»")]  # type: ignore[union-attr]  # fmt: skip


def _ia(grafo: Grafo, simbolo: str | None, corte: str | None) -> list[Fallo]:
    """La IA congelada aprende un activo hasta el corte de su holdout (ADR-0043): sobre otro
    activo, o congelada antes del corte actual, no es lo que se validó."""
    fallos = []
    for n in grafo.nodos:
        m = n.modelo
        if not m:
            continue
        suyo = str(m.get("simbolo") or "").upper()
        if simbolo and suyo and suyo != simbolo.upper():
            msg = f"su modelo aprendió {suyo} y se usa en {simbolo.upper()}: vuelve a congelarlo"
            fallos.append(Fallo("ia_otro_activo", n.id, msg))
        hasta = str(m.get("hasta") or "")
        if corte and hasta and hasta[:10] < corte[:10]:
            msg = (
                f"su modelo llega hasta {hasta[:10]} y el corte del activo es {corte[:10]}: "
                "vuelve a congelarlo"
            )
            fallos.append(Fallo("ia_desfasada", n.id, msg))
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
    catalogo: Catalogo = CATALOGO, simbolo: str | None = None, corte: str | None = None,
) -> Salud:  # fmt: skip
    """`operaciones`: las de un backtest de este grafo, si lo hay. `simbolo` y `corte`: el activo
    en que se usa y el corte de su holdout, para la IA congelada."""
    fallos = [Fallo(e.codigo, e.nodo, e.mensaje) for e in validar(grafo, catalogo)]
    comprobaciones = 12  # G01-G12
    r = riesgo(grafo, capital=capital, catalogo=catalogo)
    comprobaciones += 1
    for orden, v in r.por_orden.items():
        if v is not None and v > RIESGO_MAX_PCT:
            fallos.append(Fallo("riesgo_alto", orden, f"arriesga un {v:g} % por operación, más "
                                f"del {RIESGO_MAX_PCT:g} %"))  # fmt: skip
    comprobaciones += 3
    fallos += _contradicciones(grafo) + _bordes(grafo) + _sin_stop(grafo)
    if any(n.modelo for n in grafo.nodos):
        comprobaciones += 2
        fallos += _ia(grafo, simbolo, corte)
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
