"""Representación intermedia del generador MQL (§11, plan de la fase 3 §1).

Del grafo validado sale una descripción sin nada de MQL ni de hora ni de orden de fichero:
- las series en orden topológico, con desempate por id, y cada salida con su array;
- las órdenes ordenadas por id, con su riesgo y sus salidas;
- un `input` por cada parámetro de cada nodo;
- la profundidad: cuántas barras cerradas hacen falta en cada array.

Si un nodo no es exportable, la exportación falla con la lista de nodos.
"""

from dataclasses import dataclass, field
from typing import Any

from core.engine.compilar import orden_topologico
from core.graph.catalogo import CATALOGO, Catalogo
from core.graph.esquema import Grafo, Nodo, ParamNumerico, ParamOpcion
from core.graph.validar import partir_referencia

TIMEFRAMES = {
    "M1": "PERIOD_M1",
    "M5": "PERIOD_M5",
    "M15": "PERIOD_M15",
    "M30": "PERIOD_M30",
    "H1": "PERIOD_H1",
    "H4": "PERIOD_H4",
    "D1": "PERIOD_D1",
}
# Barras de más que necesita un nodo de sus entradas, además de las que le piden a él.
EXTRA = {"logica.cruza_arriba": 1, "logica.cruza_abajo": 1}
# Indicadores de MT5 que reciben el precio aplicado en su handle: no necesitan el array.
NATIVOS = frozenset({"indicador.ema"})
MAX_IDENTIFICADOR = 63  # el límite de MQL


class ErrorExportacion(ValueError):
    pass


@dataclass(frozen=True)
class ParametroIR:
    nombre: str  # el del input: nodo_param
    clave: str  # nodo.param
    tipo: str  # int, double o string
    literal: str  # el valor por defecto, escrito en MQL
    comentario: str  # el rango o las opciones


@dataclass
class NodoIR:
    id: str
    tipo: str
    p: dict[str, str]  # parámetro -> nombre del input
    e: dict[str, str]  # entrada -> array del que lee
    refs: dict[str, tuple[str, str]]  # entrada -> (nodo o fuente, puerto)
    salidas: dict[str, str]  # puerto -> array donde escribe
    extra: dict[str, Any] = field(default_factory=dict)  # lo que añade cada plantilla


@dataclass
class OrdenIR:
    nodo: NodoIR
    indice: int  # el número mágico de la orden es el del EA más este índice
    riesgo: NodoIR
    stop: NodoIR | None = None
    objetivo: NodoIR | None = None


@dataclass
class EaIR:
    id: str
    timeframe: str  # PERIOD_H1
    parametros: list[ParametroIR]
    fuentes: dict[str, str]  # array -> puerto de la fuente de precio
    series: list[NodoIR]
    ordenes: list[OrdenIR]
    profundidad: int
    magico: int


def _array(nodo: str, puerto: str) -> str:
    return f"s_{nodo}_{puerto}"


def _parametro(n: Nodo, nombre: str, catalogo: Catalogo) -> ParametroIR:
    p = n.params[nombre]
    espec = catalogo.obtener(n.tipo).params[nombre]
    ident = f"{n.id}_{nombre}"
    if len(ident) > MAX_IDENTIFICADOR or not ident.isidentifier():
        raise ErrorExportacion(f"{n.id}.{nombre}: «{ident}» no sirve como nombre en MQL")
    if isinstance(p, ParamOpcion):
        opciones = p.candidatos if p.optimizable and p.candidatos else espec.opciones
        comentario = "|".join(opciones or ())
        return ParametroIR(ident, f"{n.id}.{nombre}", "string", f'"{p.valor}"', comentario)
    assert isinstance(p, ParamNumerico)
    rango = f"{p.min}..{p.max} paso {p.paso}" if p.optimizable else "fijo"
    if espec.tipo == "int":
        return ParametroIR(ident, f"{n.id}.{nombre}", "int", repr(int(p.valor)), rango)
    return ParametroIR(ident, f"{n.id}.{nombre}", "double", repr(float(p.valor)), rango)


def construir(grafo: Grafo, catalogo: Catalogo = CATALOGO) -> EaIR:
    no_exportables = sorted(
        {n.tipo for n in grafo.nodos if not catalogo.obtener(n.tipo).exportable}
    )
    if no_exportables:
        raise ErrorExportacion(f"nodos sin plantilla MQL: {', '.join(no_exportables)}")

    fuentes: dict[str, str] = {}
    nodos: dict[str, NodoIR] = {}
    for n in orden_topologico(grafo):
        tipo = catalogo.obtener(n.tipo)
        e: dict[str, str] = {}
        refs: dict[str, tuple[str, str]] = {}
        for entrada, ref in n.entradas.items():
            partes = partir_referencia(ref)
            assert partes is not None and partes[1] is not None
            nombre, puerto = partes[0], partes[1]
            refs[entrada] = (nombre, puerto)
            if tipo.entradas.get(entrada) is not None and entrada != "orden":
                e[entrada] = _array(nombre, puerto)
                if catalogo.fuente(nombre) is not None:
                    if nombre != "precio":
                        raise ErrorExportacion(f"la fuente {nombre} aún no tiene plantilla")
                    if n.tipo not in NATIVOS:  # el indicador nativo lee el precio él mismo
                        fuentes[e[entrada]] = puerto
        nodos[n.id] = NodoIR(
            id=n.id,
            tipo=n.tipo,
            p={k: f"{n.id}_{k}" for k in n.params},
            e=e,
            refs=refs,
            salidas={p: _array(n.id, p) for p in tipo.salidas if tipo.categoria != "orden"},
        )

    # Las barras que hacen falta: de las órdenes hacia atrás. Una orden lee la última cerrada.
    pide: dict[str, int] = {n.id: 1 for n in grafo.nodos}
    for n in reversed(orden_topologico(grafo)):
        for ref in n.entradas.values():
            partes = partir_referencia(ref)
            assert partes is not None
            if partes[0] in pide:
                pide[partes[0]] = max(pide[partes[0]], pide[n.id] + EXTRA.get(n.tipo, 0))
    profundidad = max(
        [pide[n.id] + EXTRA.get(n.tipo, 0) for n in grafo.nodos] + list(pide.values())
    )

    ordenes: list[OrdenIR] = []
    por_id = sorted(grafo.nodos, key=lambda x: x.id)
    for n in por_id:
        if catalogo.obtener(n.tipo).categoria != "orden":
            continue
        enganchados = [
            m
            for m in por_id
            if (partir_referencia(m.entradas.get("orden", "")) or ("",))[0] == n.id
        ]
        riesgo = next(m for m in enganchados if m.tipo.startswith("riesgo."))
        stops = [m for m in enganchados if catalogo.obtener(m.tipo).es_stop]
        objetivos = [m for m in enganchados if m.tipo.startswith("salida.objetivo")]
        ordenes.append(
            OrdenIR(
                nodo=nodos[n.id],
                indice=len(ordenes),
                riesgo=nodos[riesgo.id],
                stop=nodos[stops[0].id] if stops else None,
                objetivo=nodos[objetivos[0].id] if objetivos else None,
            )
        )

    series = [
        nodos[n.id]
        for n in orden_topologico(grafo)
        if catalogo.obtener(n.tipo).categoria not in ("orden", "salida", "riesgo")
    ]
    parametros = [_parametro(n, k, catalogo) for n in por_id for k in sorted(n.params)]
    return EaIR(
        id=grafo.id,
        timeframe=TIMEFRAMES[grafo.timeframe],
        parametros=parametros,
        fuentes=dict(sorted(fuentes.items())),
        series=series,
        ordenes=ordenes,
        profundidad=profundidad,
        magico=0,
    )
