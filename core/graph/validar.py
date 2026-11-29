"""Reglas de validación del grafo que no caben en Pydantic (códigos G00-G18).

| Código | Regla |
|---|---|
| G00 | estructura JSON inválida (esquema Pydantic, versión, JSON roto) |
| G01 | ids únicos, con formato válido y distintos de los nombres de fuente |
| G02 | `tipo` existe en el catálogo y no es una fuente de sistema |
| G03 | cada entrada del tipo está conectada; no hay entradas desconocidas |
| G04 | cada referencia apunta a un nodo y puerto existentes |
| G05 | tipos de puerto compatibles (`tipos.compatible`) |
| G06 | sin ciclos; el ciclo se informa con su recorrido |
| G07 | sin nodos sueltos: todo nodo llega a una orden o salida visual |
| G08 | cada orden tiene exactamente un nodo de riesgo |
| G09 | cada orden tiene al menos un stop, o `excepcion_sin_stop` no vacío |
| G10 | parámetros dentro del rango del catálogo y del propio parámetro |
| G11 | ningún nodo que repinta; se usa su variante confirmada |
| G12 | un gestor (nodos `gestion.*`) no lleva órdenes: gestiona, no abre |
| G13 | una orden, un nodo de cada tipo del Guardian como mucho; el grafo, uno de prop firm |
| G14 | la coma en papel del Self-Healer solo va en órdenes a mercado con stop y objetivo |
| G15 | un modelo congelado es de su tipo de nodo y tiene tantos rasgos como entradas conectadas |
| G16 | los escalones del kill switch con umbral van de menor a mayor y tienen acción |
| G17 | niveles y beneficio/riesgo mínimo solo con orden.mercado y su dirección (ADR-0070) |
| G18 | salida.roi: minutos crecientes entre los escalones encendidos; apagados (0, 0) (ADR-0072) |

Cada error lleva su código, el id del nodo y un mensaje en español. Las reglas intentan no
encadenarse: un nodo con tipo desconocido no genera además errores de puertos.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from core.graph.catalogo import (
    CATALOGO,
    CATEGORIA_GESTION,
    CATEGORIA_ORDEN,
    CATEGORIA_RIESGO,
    CATEGORIAS_SUMIDERO,
    Catalogo,
    EspecParam,
    TipoNodo,
)
from core.graph.esquema import Grafo, Nodo, ParamNumerico, ParamOpcion
from core.graph.tipos import TipoPuerto, compatible

PATRON_ID = re.compile(r"^[a-z][a-z0-9_]{0,40}$")


@dataclass(frozen=True, order=True)
class ErrorGrafo:
    codigo: str
    nodo: str | None
    mensaje: str

    def __str__(self) -> str:
        donde = f" [{self.nodo}]" if self.nodo is not None else ""
        return f"{self.codigo}{donde} {self.mensaje}"


@dataclass(frozen=True)
class _Destino:
    """A qué apunta una referencia ya resuelta."""

    nodo: str  # id del nodo del grafo o nombre de la fuente
    puerto: str
    tipo: TipoPuerto
    es_fuente: bool


def partir_referencia(ref: str) -> tuple[str, str | None] | None:
    """`"nodo"` -> (nodo, None); `"nodo.puerto"` -> (nodo, puerto); otra cosa -> None."""
    partes = ref.split(".")
    if len(partes) == 1:
        return partes[0], None
    if len(partes) == 2:
        return partes[0], partes[1]
    return None


class _Contexto:
    def __init__(self, grafo: Grafo, catalogo: Catalogo) -> None:
        self.grafo = grafo
        self.catalogo = catalogo
        self.errores: list[tuple[int, ErrorGrafo]] = []
        # Primera aparición de cada id; los duplicados solo dan G01.
        self.nodos: dict[str, Nodo] = {}
        self.orden: dict[str, int] = {}
        self.duplicados: set[int] = set()
        for i, n in enumerate(grafo.nodos):
            if n.id in self.nodos:
                self.duplicados.add(i)
            else:
                self.nodos[n.id] = n
                self.orden[n.id] = i
        self.tipos: dict[str, TipoNodo] = {}
        for id_, n in self.nodos.items():
            t = catalogo.buscar(n.tipo)
            if t is not None and not t.es_fuente:
                self.tipos[id_] = t

    def error(self, codigo: str, nodo: str | None, mensaje: str) -> None:
        indice = self.orden.get(nodo, len(self.grafo.nodos)) if nodo is not None else -1
        self.errores.append((indice, ErrorGrafo(codigo, nodo, mensaje)))

    def resolver(self, ref: str) -> tuple[_Destino | None, str | None]:
        """Devuelve el destino, o el motivo del fallo (None, None si no se puede saber)."""
        partes = partir_referencia(ref)
        if partes is None:
            return None, f"referencia {ref!r} mal formada: se esperaba 'nodo' o 'nodo.puerto'"
        nombre, puerto = partes
        # Un nombre de fuente siempre es la fuente: un nodo que se llame así ya tiene G01.
        fuente = self.catalogo.fuente(nombre)
        if fuente is not None:
            tipo, es_fuente = fuente, True
        elif nombre in self.nodos:
            es_fuente = False
            encontrado = self.tipos.get(nombre)
            if encontrado is None:  # tipo desconocido: ya hay un G02, no se encadena
                return None, None
            tipo = encontrado
        else:
            return None, f"la referencia {ref!r} apunta a un nodo que no existe"
        if puerto is None:
            puerto = tipo.salida_por_defecto
            if puerto is None:
                return None, f"el nodo {nombre!r} no tiene salidas que conectar"
        if puerto not in tipo.salidas:
            disponibles = ", ".join(tipo.salidas) or "ninguna"
            return None, f"{nombre!r} no tiene la salida {puerto!r} (tiene: {disponibles})"
        return _Destino(nombre, puerto, tipo.salidas[puerto], es_fuente), None

    def origen_en_grafo(self, ref: str) -> str | None:
        """Id del nodo del grafo del que sale la referencia, si existe."""
        partes = partir_referencia(ref)
        if partes is None or partes[0] not in self.nodos:
            return None
        if self.catalogo.fuente(partes[0]) is not None:
            return None
        return partes[0]

    def aristas(self) -> dict[str, list[str]]:
        """origen -> destinos entre nodos del grafo, en orden estable.

        Solo cuentan las entradas que declara el catálogo y cuya referencia se resuelve;
        las de un nodo de tipo desconocido cuentan todas (no se puede saber más).
        """
        salientes: dict[str, list[str]] = {id_: [] for id_ in self.nodos}
        for id_, n in self.nodos.items():
            tipo = self.tipos.get(id_)
            for nombre, ref in n.entradas.items():
                origen = self.origen_en_grafo(ref)
                if origen is None:
                    continue
                if tipo is not None and (
                    nombre not in tipo.todas_las_entradas or self.resolver(ref)[1] is not None
                ):
                    continue
                if id_ not in salientes[origen]:
                    salientes[origen].append(id_)
        return salientes


def validar(grafo: Grafo, catalogo: Catalogo = CATALOGO) -> list[ErrorGrafo]:
    """Aplica las reglas G01-G17 a un grafo que ya pasó el esquema Pydantic."""
    ctx = _Contexto(grafo, catalogo)
    _g01_ids(ctx)
    _g02_tipos(ctx)
    _g03_g04_g05_entradas(ctx)
    _g06_ciclos(ctx)
    _g07_sueltos(ctx)
    _g08_g09_ordenes(ctx)
    _g10_params(ctx)
    _g11_repintado(ctx)
    _g12_gestor(ctx)
    _g13_guardian(ctx)
    _g14_coma(ctx)
    _g15_modelo(ctx)
    _g16_kill_switch(ctx)
    _g17_niveles(ctx)
    _g18_roi(ctx)
    return [e for _, e in sorted(ctx.errores, key=lambda x: (x[1].codigo, x[0], x[1].mensaje))]


def validar_datos(datos: Any, catalogo: Catalogo = CATALOGO) -> list[ErrorGrafo]:
    """Valida un grafo en bruto (dict leído del JSON): primero el esquema, luego las reglas.
    Un grafo de una versión anterior se migra antes (sin tocar la entrada)."""
    from core.graph.migrar import GrafoInvalido, migrar  # migrar importa este módulo

    if not isinstance(datos, Mapping):
        return [ErrorGrafo("G00", None, "el grafo debe ser un objeto JSON")]
    try:
        datos = migrar(datos)
    except GrafoInvalido as e:
        return e.errores
    try:
        grafo = Grafo.model_validate(datos)
    except ValidationError as e:
        return [error_de_esquema(e)]
    except RecursionError:
        return [ErrorGrafo("G00", None, "estructura inválida: anidamiento excesivo")]
    return validar(grafo, catalogo)


def error_de_esquema(e: ValidationError) -> ErrorGrafo:
    partes = []
    for err in e.errors():
        lugar = ".".join(str(x) for x in err["loc"]) or "(raíz)"
        partes.append(f"{lugar}: {err['msg']}")
    return ErrorGrafo("G00", None, "estructura inválida: " + "; ".join(partes))


def _g01_ids(ctx: _Contexto) -> None:
    fuentes = ctx.catalogo.nombres_de_fuente()
    vistos: set[str] = set()
    for i, n in enumerate(ctx.grafo.nodos):
        if i in ctx.duplicados:
            if n.id not in vistos:
                ctx.error("G01", n.id, f"el id {n.id!r} está repetido")
                vistos.add(n.id)
            continue
        if not PATRON_ID.fullmatch(n.id):
            ctx.error(
                "G01",
                n.id,
                f"id {n.id!r} inválido: minúscula inicial, luego minúsculas, cifras o '_', "
                "hasta 41 caracteres",
            )
        elif n.id in fuentes:
            ctx.error("G01", n.id, f"el id {n.id!r} es el nombre de una fuente de sistema")


def _g02_tipos(ctx: _Contexto) -> None:
    for id_, n in ctx.nodos.items():
        t = ctx.catalogo.buscar(n.tipo)
        if t is None:
            ctx.error("G02", id_, f"el tipo {n.tipo!r} no existe en el catálogo")
        elif t.es_fuente:
            ctx.error(
                "G02",
                id_,
                f"{n.tipo!r} es una fuente de sistema: no se instancia, se referencia como "
                f"'{t.nombre}.<salida>'",
            )


def _g03_g04_g05_entradas(ctx: _Contexto) -> None:
    for id_, tipo in ctx.tipos.items():
        n = ctx.nodos[id_]
        faltan = [e for e in tipo.entradas if e not in n.entradas]
        sobran = [e for e in n.entradas if e not in tipo.todas_las_entradas]
        if faltan or sobran:
            partes = []
            if faltan:
                partes.append("faltan las entradas " + ", ".join(faltan))
            if sobran:
                partes.append(f"{tipo.tipo} no tiene las entradas " + ", ".join(sobran))
            ctx.error("G03", id_, "; ".join(partes))
        for nombre, ref in n.entradas.items():
            if nombre not in tipo.todas_las_entradas:
                continue
            destino, motivo = ctx.resolver(ref)
            if motivo is not None:
                ctx.error("G04", id_, f"entrada {nombre!r}: {motivo}")
            elif destino is not None:
                esperado = tipo.todas_las_entradas[nombre]
                if not compatible(salida=destino.tipo, entrada=esperado):
                    ctx.error(
                        "G05",
                        id_,
                        f"entrada {nombre!r} es {esperado} y recibe {destino.tipo} "
                        f"de {destino.nodo}.{destino.puerto}",
                    )


def _g06_ciclos(ctx: _Contexto) -> None:
    """DFS iterativo: un grafo largo no agota la pila de Python."""
    salientes = ctx.aristas()
    blanco, gris, negro = 0, 1, 2
    color = dict.fromkeys(ctx.nodos, blanco)
    for raiz in sorted(ctx.nodos):
        if color[raiz] != blanco:
            continue
        color[raiz] = gris
        camino = [raiz]
        pendientes = [iter(salientes[raiz])]
        while pendientes:
            v = next(pendientes[-1], None)
            if v is None:
                color[camino.pop()] = negro
                pendientes.pop()
            elif color[v] == gris:
                ciclo = [*camino[camino.index(v) :], v]
                ctx.error("G06", v, "ciclo: " + " -> ".join(ciclo))
            elif color[v] == blanco:
                color[v] = gris
                camino.append(v)
                pendientes.append(iter(salientes[v]))


def _g07_sueltos(ctx: _Contexto) -> None:
    salientes = ctx.aristas()
    entrantes: dict[str, list[str]] = {id_: [] for id_ in ctx.nodos}
    for origen, destinos in salientes.items():
        for d in destinos:
            entrantes[d].append(origen)
    utiles: set[str] = set()
    for id_, tipo in ctx.tipos.items():
        if tipo.categoria in CATEGORIAS_SUMIDERO:
            utiles.add(id_)
        # Una salida o un riesgo enganchado a una orden también es un destino final.
        for nombre, puerto in tipo.entradas.items():
            ref = ctx.nodos[id_].entradas.get(nombre)
            if puerto is TipoPuerto.ORDEN and ref is not None and ctx.origen_en_grafo(ref):
                utiles.add(id_)
    pendientes = list(utiles)
    while pendientes:
        for origen in entrantes[pendientes.pop()]:
            if origen not in utiles:
                utiles.add(origen)
                pendientes.append(origen)
    for id_ in ctx.tipos:
        if id_ not in utiles:
            ctx.error("G07", id_, "nodo suelto: no llega a ninguna orden ni salida visual")


def _g12_gestor(ctx: _Contexto) -> None:
    categorias: dict[str, list[str]] = {}
    for n in ctx.grafo.nodos:
        tipo = ctx.catalogo.buscar(n.tipo)
        if tipo is not None:
            categorias.setdefault(tipo.categoria, []).append(n.id)
    if CATEGORIA_GESTION in categorias and CATEGORIA_ORDEN in categorias:
        for id_ in sorted(categorias[CATEGORIA_GESTION]):
            ctx.error("G12", id_, "un gestor no lleva órdenes: separa los dos grafos")


def _g13_guardian(ctx: _Contexto) -> None:
    """Dos nodos del mismo tipo del Guardian en una orden no tienen una sola lectura: el motor y
    el EA podrían aplicar cosas distintas. Uno de cada tipo; los umbrales van en sus parámetros."""
    vistos: dict[tuple[str, str], str] = {}
    for n in sorted(ctx.grafo.nodos, key=lambda x: x.id):
        tipo = ctx.tipos.get(n.id)
        ref = n.entradas.get("orden")
        if tipo is None or tipo.categoria != "guardian" or ref is None:
            continue
        orden = ctx.origen_en_grafo(ref)
        if orden is None:
            continue
        if n.tipo in ("guardian.prop_firm", "guardian.kill_switch"):
            orden = "*"  # los límites de prop firm son de toda la estrategia: uno por grafo
        clave = (orden, n.tipo)
        if clave in vistos:
            ctx.error("G13", n.id, f"la orden {orden} ya tiene un {n.tipo} ({vistos[clave]}): "
                      "usa uno solo")  # fmt: skip
        else:
            vistos[clave] = n.id


# Lo que el EA sabe seguir en papel: el stop y el objetivo iniciales (ADR-0044).
_SALIDAS_EN_PAPEL = frozenset(
    {
        "salida.stop_fijo",
        "salida.stop_atr",
        "salida.stop_pct",
        "salida.objetivo_fijo",
        "salida.objetivo_atr",
        "salida.objetivo_r",
    }
)


def _g14_coma(ctx: _Contexto) -> None:
    """La coma en papel del Self-Healer sigue cada posición sin dinero: el EA solo sabe hacerlo
    con una orden a mercado cuyas salidas sean el stop y el objetivo (ADR-0044)."""
    for n in sorted(ctx.grafo.nodos, key=lambda x: x.id):
        ref = n.entradas.get("orden")
        coma = n.params.get("pf_coma")
        if n.tipo != "guardian.self_healer" or ref is None or coma is None:
            continue
        if not isinstance(coma, ParamNumerico) or float(coma.valor) <= 0.0:
            continue
        orden = ctx.origen_en_grafo(ref)
        if orden is None or orden not in ctx.nodos:
            continue
        if ctx.nodos[orden].tipo != "orden.mercado":
            ctx.error("G14", n.id, f"la coma en papel necesita una orden a mercado ({orden})")
        tiene = {
            m.tipo.split(".")[1].split("_")[0]
            for m in ctx.grafo.nodos
            if m.tipo in _SALIDAS_EN_PAPEL
            and "orden" in m.entradas
            and ctx.origen_en_grafo(m.entradas["orden"]) == orden
        }
        for falta in ("stop", "objetivo"):
            if falta not in tiene:
                ctx.error("G14", n.id, f"la coma en papel necesita un {falta} en {orden}: sin "
                          "él, lo que va en papel no cierra nunca")  # fmt: skip
        for m in sorted(ctx.grafo.nodos, key=lambda x: x.id):
            r = m.entradas.get("orden")
            tipo = ctx.tipos.get(m.id)
            if r is None or tipo is None or tipo.categoria != "salida":
                continue
            if ctx.origen_en_grafo(r) == orden and m.tipo not in _SALIDAS_EN_PAPEL:
                ctx.error("G14", n.id, f"la coma en papel solo admite stop y objetivo; {m.id} "
                          f"es {m.tipo}")  # fmt: skip


_TIPO_DE_MODELO = {
    "ia.perceptron": "perceptron",
    "ia.bosque": "bosque",
    "ia.enjambre": "enjambre",
    "ia.qlearning": "qlearning",
    "ia.lstm": "lstm",
    "filtro.regimen_hmm": "hmm",
}


def _g15_modelo(ctx: _Contexto) -> None:
    """Un modelo congelado que no encaja con su nodo daría en el EA un índice fuera del array y en
    el motor otro error, o ignoraría una entrada sin aviso (revisión del cierre de la 5b)."""
    for n in sorted(ctx.grafo.nodos, key=lambda x: x.id):
        if n.modelo is None:
            continue
        esperado = _TIPO_DE_MODELO.get(n.tipo)
        if esperado is None:
            ctx.error("G15", n.id, f"{n.tipo} no lleva modelo congelado")
            continue
        if n.modelo.get("tipo") != esperado:
            ctx.error("G15", n.id, f"el modelo es de tipo {n.modelo.get('tipo')!r}, no {esperado}")
            continue
        if esperado == "hmm":
            estados = n.params.get("estados")
            if estados is not None and n.modelo.get("estados") != estados.valor:
                ctx.error("G15", n.id, f"el modelo tiene {n.modelo.get('estados')} estados y el "
                          f"nodo pide {estados.valor}: vuelve a congelarlo")  # fmt: skip
            continue
        conectados = sum(1 for k in ("x1", "x2", "x3", "x4") if k in n.entradas)
        if n.modelo.get("rasgos") != conectados:
            ctx.error("G15", n.id, f"el modelo se congeló con {n.modelo.get('rasgos')} rasgos y "
                      f"hay {conectados} conectados: vuelve a congelarlo")  # fmt: skip


def _g16_kill_switch(ctx: _Contexto) -> None:
    """Los escalones valen acumulados de abajo arriba: desordenados, uno de más arriba se
    aplicaría antes (revisión del cierre de la fase 6a). Un umbral 0 es un escalón que no existe."""
    for n in sorted(ctx.grafo.nodos, key=lambda x: x.id):
        if n.tipo != "guardian.kill_switch":
            continue
        previo = 0.0
        for i in range(1, 5):
            u, a = n.params.get(f"umbral_{i}"), n.params.get(f"accion_{i}")
            umbral = float(u.valor) if isinstance(u, ParamNumerico) else 0.0
            if umbral <= 0.0:
                continue
            if umbral <= previo:
                ctx.error("G16", n.id, f"umbral_{i} ({umbral:g} %) no es mayor que el escalón "
                          f"de debajo ({previo:g} %): ordénalos de menor a mayor")  # fmt: skip
            if a is not None and getattr(a, "valor", None) == "ninguna":
                ctx.error("G16", n.id, f"el escalón {i} tiene umbral y ninguna acción")
            previo = max(previo, umbral)


def _g18_roi(ctx: _Contexto) -> None:
    """Fase 23, parte B (ADR-0072): los escalones encendidos de salida.roi con los minutos
    estrictamente crecientes, y los apagados exactamente (0, 0), para que dos grafos que hacen lo
    mismo tengan el mismo hash."""
    for n in ctx.grafo.nodos:
        if n.tipo != "salida.roi":
            continue
        previo = 0
        for i in range(1, 6):
            pm, pp = n.params.get(f"minutos_{i}"), n.params.get(f"pct_{i}")
            m = int(pm.valor) if pm is not None else 0
            v = float(pp.valor) if pp is not None else 0.0
            if m == 0:
                if v != 0.0:
                    ctx.error(
                        "G18", n.id, f"el escalón {i} está apagado (0 minutos) y su pct no es 0"
                    )
                continue
            if m <= previo:
                ctx.error("G18", n.id, f"los minutos del escalón {i} ({m}) no crecen")
            previo = m


_NIVELES = ("salida.stop_nivel", "salida.objetivo_nivel")
_OBJETIVOS = ("salida.objetivo_fijo", "salida.objetivo_atr", "salida.objetivo_r",
              "salida.objetivo_nivel")  # fmt: skip


def _g17_niveles(ctx: _Contexto) -> None:
    """Fase 22 (ADR-0070): el stop y el objetivo en un nivel y el beneficio/riesgo mínimo solo con
    orden.mercado (una pendiente se llena barras después y el EA no puede aplicar el mínimo antes);
    cada nivel con la entrada que pide la dirección de la orden; el mínimo, con stop y objetivo."""
    colgados: dict[str, list[Nodo]] = {}
    for n in ctx.grafo.nodos:
        ref = n.entradas.get("orden")
        origen = ctx.origen_en_grafo(ref) if ref is not None else None
        if origen is not None:
            colgados.setdefault(origen, []).append(n)
    for orden, nodos in sorted(colgados.items()):
        nuevos = [n for n in nodos if n.tipo in (*_NIVELES, "guardian.rr_minimo")]
        if not nuevos:
            continue
        o = ctx.nodos.get(orden)
        if o is None or o.tipo != "orden.mercado":
            for n in nuevos:
                ctx.error("G17", n.id, f"{n.tipo} solo vale con orden.mercado")
            continue
        p = o.params.get("direccion")
        direccion = str(p.valor) if p is not None else "largo"
        pide = {"largo": ("nivel_largo",), "corto": ("nivel_corto",),
                "ambos": ("nivel_largo", "nivel_corto")}.get(direccion, ())  # fmt: skip
        for n in nuevos:
            if n.tipo in _NIVELES:
                for e in pide:
                    if e not in n.entradas:
                        ctx.error("G17", n.id, f"la orden {orden} es {direccion}: falta {e}")
        if any(n.tipo == "guardian.rr_minimo" for n in nuevos):
            tiene_stop = any((t := ctx.tipos.get(n.id)) is not None and t.es_stop for n in nodos)
            tiene_objetivo = any(n.tipo in _OBJETIVOS for n in nodos)
            if not (tiene_stop and tiene_objetivo):
                rr = next(n for n in nuevos if n.tipo == "guardian.rr_minimo")
                ctx.error("G17", rr.id, f"guardian.rr_minimo pide un stop y un objetivo en la "
                          f"orden {orden}")  # fmt: skip


def _g08_g09_ordenes(ctx: _Contexto) -> None:
    ordenes = [i for i, t in ctx.tipos.items() if t.categoria == CATEGORIA_ORDEN]
    enganchados: dict[str, list[TipoNodo]] = {o: [] for o in ordenes}
    for id_, tipo in ctx.tipos.items():
        for nombre, puerto in tipo.entradas.items():
            ref = ctx.nodos[id_].entradas.get(nombre)
            if puerto is not TipoPuerto.ORDEN or ref is None:
                continue
            origen = ctx.origen_en_grafo(ref)
            if origen in enganchados:
                enganchados[origen].append(tipo)
    hay_excepcion = bool((ctx.grafo.excepcion_sin_stop or "").strip())
    for o in ordenes:
        riesgos = sum(1 for t in enganchados[o] if t.categoria == CATEGORIA_RIESGO)
        if riesgos != 1:
            ctx.error("G08", o, f"la orden tiene {riesgos} nodos de riesgo; debe tener uno")
        if any(t.es_stop for t in enganchados[o]):
            continue
        sin_tamano = [t.tipo for t in enganchados[o] if t.requiere_stop]
        if sin_tamano:
            ctx.error(
                "G09",
                o,
                f"{sin_tamano[0]} calcula el tamaño desde la distancia al stop y la orden no "
                "tiene stop; la excepción no lo exime",
            )
        elif not hay_excepcion:
            ctx.error(
                "G09",
                o,
                "la orden no tiene stop de pérdida; añade uno o justifica 'excepcion_sin_stop'",
            )


def _es_entero(x: float) -> bool:
    return isinstance(x, int) or x.is_integer()


def _problemas_param(nombre: str, p: ParamNumerico | ParamOpcion, e: EspecParam) -> list[str]:
    if e.tipo == "opcion":
        if not isinstance(p, ParamOpcion):
            return [f"{nombre} es una opción ({', '.join(e.opciones or ())}), no un número"]
        if e.opciones is not None and p.valor not in e.opciones:
            return [f"{nombre}={p.valor!r} no es una opción válida ({', '.join(e.opciones)})"]
        problemas = [f"{nombre}: {x}" for x in p.problemas()]
        if e.opciones is not None:
            ajenos = [c for c in p.candidatos or () if c not in e.opciones]
            if ajenos:
                problemas.append(
                    f"{nombre}: candidatos que no son opciones válidas: {', '.join(ajenos)}"
                )
        return problemas
    if not isinstance(p, ParamNumerico):
        return [f"{nombre} es numérico ({e.tipo}), no una opción"]
    problemas = [f"{nombre}: {x}" for x in p.problemas()]
    valores = {"valor": p.valor, "min": p.min, "max": p.max, "paso": p.paso}
    for campo, v in valores.items():
        if v is None:
            continue
        if e.tipo == "int" and not _es_entero(v):
            problemas.append(f"{nombre}.{campo}={v} debe ser entero")
        if campo == "paso":
            continue
        if (e.min is not None and v < e.min) or (e.max is not None and v > e.max):
            problemas.append(
                f"{nombre}.{campo}={v} fuera del rango del catálogo [{e.min}, {e.max}]"
            )
    return problemas


def _g10_params(ctx: _Contexto) -> None:
    for id_, tipo in ctx.tipos.items():
        n = ctx.nodos[id_]
        for nombre, p in n.params.items():
            espec = tipo.params.get(nombre)
            if espec is None:
                ctx.error("G10", id_, f"{tipo.tipo} no tiene el parámetro {nombre!r}")
                continue
            problemas = _problemas_param(nombre, p, espec)
            if problemas:
                ctx.error("G10", id_, "; ".join(problemas))
        for nombre, espec in tipo.params.items():
            if nombre not in n.params and espec.por_defecto is None:
                ctx.error(
                    "G10", id_, f"falta el parámetro {nombre!r}, que no tiene valor por defecto"
                )


def _g11_repintado(ctx: _Contexto) -> None:
    for id_, tipo in ctx.tipos.items():
        if tipo.repinta:
            ctx.error(
                "G11",
                id_,
                f"{tipo.tipo} repinta; usa su variante confirmada {tipo.variante_confirmada}",
            )


def normalizar(grafo: Grafo, catalogo: Catalogo = CATALOGO) -> Grafo:
    """Forma canónica de un grafo válido: parámetros por defecto explícitos y referencias
    con su puerto (`"ema"` -> `"ema.valor"`). Dos grafos que operan igual quedan iguales.
    """
    tipos = {n.id: catalogo.obtener(n.tipo) for n in grafo.nodos}
    nodos = []
    for n in grafo.nodos:
        tipo = tipos[n.id]
        params = dict(n.params)
        for nombre, espec in tipo.params.items():
            if nombre not in params and espec.por_defecto is not None:
                d = espec.por_defecto
                params[nombre] = (
                    ParamOpcion(valor=d) if isinstance(d, str) else ParamNumerico(valor=d)
                )
        entradas = {}
        for nombre, ref in n.entradas.items():
            partes = partir_referencia(ref)
            if partes is not None and partes[1] is None:
                origen = partes[0]
                t = tipos[origen] if origen in tipos else catalogo.fuente(origen)
                if t is not None and t.salida_por_defecto is not None:
                    ref = f"{origen}.{t.salida_por_defecto}"
            entradas[nombre] = ref
        nodos.append(n.model_copy(update={"params": params, "entradas": entradas}))
    excepcion = (grafo.excepcion_sin_stop or "").strip() or None
    return grafo.model_copy(update={"nodos": nodos, "excepcion_sin_stop": excepcion})
