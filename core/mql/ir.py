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

from core.data.remuestreo import TF_NS
from core.data.tiempo import DIA_NS
from core.engine.compilar import orden_topologico
from core.graph.catalogo import CATALOGO, Catalogo
from core.graph.esquema import Grafo, Nodo, ParamNumerico, ParamOpcion
from core.graph.validar import partir_referencia
from core.ia import ENTRENADOS
from core.indicators.catalogo import HA_MEMORIA
from core.regime.clasificador import ConfigRegimen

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
# Los que miran atrás dentro del día del bróker: necesitan un día entero de barras.
MIRAN_EL_DIA = frozenset(
    {
        "logica.primera_vez_dia",
        "nivel.dia",
        "nivel.rango_dias",
        "nivel.rango_sesion",
        "indicador.vwap_sesion",
    }
)
# Los que miran atrás un número de barras que es un input: la profundidad se calcula al iniciar.
_CALENTAMIENTO_REGIMEN = ConfigRegimen().calentamiento()
VENTANA = {
    "logica.hace_n": "{id}_barras",
    "nivel.maximo_n": "{id}_barras",
    "nivel.minimo_n": "{id}_barras",
    "matematica.pendiente": "{id}_barras",
    "logica.barras_desde": "{id}_maximo",
    "logica.retener": "{id}_barras",
    "indicador.roc": "{id}_periodo",
    "indicador.aroon": "({id}_periodo + 1)",
    "indicador.obv": "({id}_barras + 1)",
    "estructura.fractales": "({id}_ventana + 5)",
    "indicador.hma": "({id}_periodo + (int)MathSqrt({id}_periodo))",
    "indicador.stoch_rsi": "({id}_estocastico + {id}_k + {id}_d)",
    "indicador.donchian": "{id}_periodo",
    "indicador.percentil_atr": "{id}_ventana",
    "indicador.heikin_ashi": str(HA_MEMORIA + 1),
    "estructura.swings": "({id}_ventana + {id}_izquierda + {id}_derecha + 1)",
    "estructura.rupturas": "(2 * {id}_ventana + {id}_izquierda + {id}_derecha + 2)",
    "estructura.fvg": "({id}_ventana + 3)",
    "estructura.order_blocks": "(2 * {id}_ventana + {id}_izquierda + {id}_derecha + 3)",
    "estructura.liquidez": "({id}_ventana + {id}_izquierda + {id}_derecha + 2)",
    "indicador.wavetrend": "(10 * ({id}_canal + {id}_media) + 4)",
    "indicador.tdi": "({id}_base + {id}_linea + {id}_senal)",
    "indicador.ttm_squeeze": "(2 * {id}_periodo)",
    # La ventana del Supertrend (ADR-0038): `ventana_supertrend` de core/indicators/tendencia.py.
    "indicador.supertrend": "(int)MathMax(50, 10 * {id}_periodo)",
    # Las ventanas del clasificador de régimen, fijas (core/regime/clasificador.py).
    "filtro.regimen": str(_CALENTAMIENTO_REGIMEN),
    "guardian.pausa_regimen": str(_CALENTAMIENTO_REGIMEN),
    "riesgo.kelly_regimen": str(_CALENTAMIENTO_REGIMEN),
    "ia.smart_router": str(_CALENTAMIENTO_REGIMEN),
    "ia.qlearning": "({id}_memoria + 1)",
    "ia.lstm": "{id}_secuencia",
    # El HMM (plan de la fase 7): la memoria del filtrado más la ventana de la volatilidad.
    "filtro.regimen_hmm": "({id}_memoria + {id}_ventana + 1)",
    "guardian.anomalias": "(int)MathMax({id}_barras + 2, 16)",
    # Pattern Scalp (fase 8): la memoria, el patrón y el desenlace, y unas barras de margen para
    # que las primeras salidas anteriores a la de ahora también salgan al arrancar.
    "ia.pattern_scalp": "({id}_memoria + {id}_patron + {id}_horizonte + 10)",
}
# Los del Guardian y del riesgo que el EA calcula como una serie más: el régimen, con la plantilla
# del filtro (la pausa por régimen y el Kelly con su tope por régimen).
GUARDIAN_SERIE = {
    "guardian.pausa_regimen": {"senal": "senal", "estado": "estado"},
    "riesgo.kelly_regimen": {"senal": "senal", "estado": "estado"},
}
# Indicadores de MT5 que reciben el precio aplicado en su handle: no necesitan el array.
NATIVOS = frozenset(
    {
        "indicador.sma",
        "indicador.ema",
        "indicador.smma",
        "indicador.lwma",
        "indicador.dema",
        "indicador.tema",
        "indicador.rsi",
        "indicador.macd",
        "indicador.bollinger",
        "indicador.desviacion",
        "indicador.kama",
        "indicador.momentum",
        "indicador.stoch_rsi",
        "indicador.tdi",
    }
)
# Los precios que un nodo lee por su cuenta, sin tenerlos como entrada.
PRECIOS_PROPIOS = {
    "nivel.dia": ("high", "low"),
    "nivel.rango_dias": ("high", "low"),
    "nivel.rango_sesion": ("high", "low"),
    "nivel.maximo_n": ("high",),
    "nivel.minimo_n": ("low",),
    "indicador.supertrend": ("high", "low", "close"),
    "filtro.regimen": ("high", "low", "close"),
    "indicador.aroon": ("high", "low"),
    "indicador.obv": ("close",),
    "estructura.fractales": ("high", "low"),
    "indicador.donchian": ("high", "low"),
    "indicador.vwap_sesion": ("high", "low", "close"),
    "indicador.heikin_ashi": ("open", "high", "low", "close"),
    "estructura.swings": ("high", "low"),
    "estructura.rupturas": ("high", "low", "close"),
    "estructura.fvg": ("high", "low"),
    "estructura.order_blocks": ("open", "high", "low", "close"),
    "estructura.liquidez": ("high", "low", "close"),
    "indicador.wavetrend": ("high", "low", "close"),
    "indicador.ttm_squeeze": ("high", "low", "close"),
    "guardian.pausa_regimen": ("high", "low", "close"),
    "riesgo.kelly_regimen": ("high", "low", "close"),
    "ia.smart_router": ("high", "low", "close"),
    "filtro.regimen_hmm": ("close",),
    "guardian.anomalias": ("high", "low", "close"),
    "salida.trailing_atr": ("close",),
    "salida.trailing_pct": ("close",),  # ADR-0072
    "salida.senal_con_beneficio": ("close",),
    "gestion.trailing": ("close",),
}
AUXILIARES = frozenset(
    {"salida.stop_atr", "salida.objetivo_atr", "salida.trailing_atr", "gestion.trailing"}
)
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
    stop: NodoIR | None = None  # el stop inicial; sin él, el trailing hace de stop inicial
    objetivo: NodoIR | None = None
    trailing: NodoIR | None = None
    breakeven: NodoIR | None = None
    parcial: NodoIR | None = None
    tiempo: NodoIR | None = None
    viernes: NodoIR | None = None
    contraria: NodoIR | None = None
    perdidas: NodoIR | None = None  # Guardian: pausa tras pérdidas seguidas
    drawdown: NodoIR | None = None  # Guardian: pausa por drawdown del balance
    regimen: NodoIR | None = None  # Guardian: pausa por régimen desfavorable
    spread: NodoIR | None = None  # Guardian: pausa por spread anómalo
    anomalias: NodoIR | None = None  # Guardian: anomalías (ADR-0018)
    noticias: NodoIR | None = None  # Guardian: pausa por noticias (ADR-0053)
    sanador: NodoIR | None = None  # Guardian: Self-Healer (ADR-0044)
    prop: NodoIR | None = None  # Guardian: límites de prop firm (de toda la estrategia)
    ks: NodoIR | None = None  # Guardian: kill switch en escalones (de toda la cuenta)
    rr: NodoIR | None = None  # beneficio/riesgo mínimo al llenar (ADR-0070); no es una pausa

    @property
    def guardian(self) -> bool:
        return any(
            (
                self.perdidas,
                self.drawdown,
                self.regimen,
                self.spread,
                self.anomalias,
                self.noticias,
                self.sanador,
                self.prop,
                self.ks,
            )
        )

    @property
    def clase(self) -> str:
        return self.nodo.tipo.split(".")[1]  # mercado, stop o limite


@dataclass
class EaIR:
    id: str
    timeframe: str  # PERIOD_H1
    parametros: list[ParametroIR]
    fuentes: dict[str, str]  # array -> puerto de la fuente de precio
    series: list[NodoIR]
    auxiliares: list[NodoIR]  # las salidas que necesitan su propio indicador
    ordenes: list[OrdenIR]
    profundidad: int
    ventanas: list[str]  # inputs que se suman a la profundidad al iniciar
    magico: int
    gestion: list[NodoIR] = field(default_factory=list)  # si no está vacío, el EA es un gestor

    @property
    def usa_roi(self) -> bool:
        """Alguna orden con salida.roi (ADR-0072)."""
        return any(o.objetivo is not None and o.objetivo.tipo == "salida.roi" for o in self.ordenes)

    @property
    def usa_trailing_pct(self) -> bool:
        """Alguna orden con salida.trailing_pct (ADR-0072)."""
        return any(
            o.trailing is not None and o.trailing.tipo == "salida.trailing_pct"
            for o in self.ordenes
        )

    @property
    def usa_beneficio(self) -> bool:
        """Alguna orden con salida.senal_con_beneficio (ADR-0072)."""
        return any(
            o.contraria is not None and o.contraria.tipo == "salida.senal_con_beneficio"
            for o in self.ordenes
        )

    @property
    def usa_niveles(self) -> bool:
        """Alguna orden con el stop o el objetivo en un nivel (ADR-0070): solo entonces el EA
        lleva sus funciones, y los EA de antes no cambian."""
        return any(
            (o.stop is not None and o.stop.tipo == "salida.stop_nivel")
            or (o.objetivo is not None and o.objetivo.tipo == "salida.objetivo_nivel")
            for o in self.ordenes
        )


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


def _comprobar_sin_equivalente(n: Nodo) -> None:
    """Lo que el motor calcula y MT5 no puede reproducir exacto: mejor no exportar que divergir."""
    precio = n.params.get("precio")
    if isinstance(precio, ParamOpcion) and "medio" in {precio.valor, *(precio.candidatos or ())}:
        raise ErrorExportacion(f"{n.id}: el precio medio no tiene equivalente en las barras de MT5")
    reloj = n.params.get("reloj")
    if isinstance(reloj, ParamOpcion) and {reloj.valor, *(reloj.candidatos or ())} != {"broker"}:
        raise ErrorExportacion(f"{n.id}: en MQL el filtro horario solo va en la hora del bróker")


def _barras_por_dia(timeframe: str) -> int:
    return DIA_NS // TF_NS[timeframe] + 1


def construir(grafo: Grafo, catalogo: Catalogo = CATALOGO) -> EaIR:
    no_exportables = sorted(
        {n.tipo for n in grafo.nodos if not catalogo.obtener(n.tipo).exportable}
    )
    if no_exportables:
        raise ErrorExportacion(f"nodos sin plantilla MQL: {', '.join(no_exportables)}")

    fuentes: dict[str, str] = {}
    nodos: dict[str, NodoIR] = {}
    # Los puertos que alguien lee: «medio» de nivel.dia (ADR-0070) solo existe si se usa, para que
    # los EA de antes no cambien.
    leidos = {partes for m in grafo.nodos for ref in m.entradas.values()
              if (partes := partir_referencia(ref)) is not None}  # fmt: skip
    for n in orden_topologico(grafo):
        _comprobar_sin_equivalente(n)
        tipo = catalogo.obtener(n.tipo)
        e: dict[str, str] = {}
        refs: dict[str, tuple[str, str]] = {}
        for entrada, ref in n.entradas.items():
            partes = partir_referencia(ref)
            assert partes is not None and partes[1] is not None
            nombre, puerto = partes[0], partes[1]
            refs[entrada] = (nombre, puerto)
            if entrada != "orden" and tipo.todas_las_entradas.get(entrada) is not None:
                e[entrada] = _array(nombre, puerto)
                if catalogo.fuente(nombre) is not None:
                    if nombre != "precio":
                        raise ErrorExportacion(f"la fuente {nombre} aún no tiene plantilla")
                    if n.tipo not in NATIVOS:  # el indicador nativo lee el precio él mismo
                        fuentes[e[entrada]] = puerto
        for puerto in PRECIOS_PROPIOS.get(n.tipo, ()):
            fuentes[_array("precio", puerto)] = puerto
        salidas = {p: _array(n.id, p) for p in tipo.salidas if tipo.categoria != "orden"}
        if n.tipo in AUXILIARES:
            salidas = {"atr": _array(n.id, "atr")}
        if n.tipo in GUARDIAN_SERIE:
            salidas = {p: _array(n.id, p) for p in GUARDIAN_SERIE[n.tipo]}
        if n.tipo == "nivel.dia" and (n.id, "medio") not in leidos:
            salidas.pop("medio", None)
        nodos[n.id] = NodoIR(
            id=n.id,
            tipo=n.tipo,
            p={k: f"{n.id}_{k}" for k in n.params},
            e=e,
            refs=refs,
            salidas=salidas,
        )
        if n.tipo in ENTRENADOS:
            if n.modelo is None:
                raise ErrorExportacion(
                    f"{n.id}: el modelo no está congelado; congélalo (forja congelar) antes de "
                    "exportar: el EA no aprende (ADR-0017)"
                )
            nodos[n.id].extra["modelo"] = n.modelo

    def extra(tipo_nodo: str) -> int:
        if tipo_nodo in MIRAN_EL_DIA:
            return _barras_por_dia(grafo.timeframe)
        return EXTRA.get(tipo_nodo, 0)

    # Las barras que hacen falta: de las órdenes hacia atrás. Una orden lee la última cerrada.
    pide: dict[str, int] = {n.id: 1 for n in grafo.nodos}
    for n in reversed(orden_topologico(grafo)):
        for ref in n.entradas.values():
            partes = partir_referencia(ref)
            assert partes is not None
            if partes[0] in pide:
                pide[partes[0]] = max(pide[partes[0]], pide[n.id] + extra(n.tipo))
    profundidad = max([pide[n.id] + extra(n.tipo) for n in grafo.nodos] + list(pide.values()))
    for n in grafo.nodos:
        nodos[n.id].extra["pide"] = pide[n.id]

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

        def uno(*tipos: str) -> NodoIR | None:
            cuales = [m for m in enganchados if m.tipo in tipos]  # noqa: B023
            return nodos[cuales[0].id] if cuales else None

        riesgo = next(m for m in enganchados if m.tipo.startswith("riesgo."))
        nodos[riesgo.id].extra["orden"] = len(ordenes)  # el Kelly lee los cierres de su orden
        ordenes.append(
            OrdenIR(
                nodo=nodos[n.id],
                indice=len(ordenes),
                riesgo=nodos[riesgo.id],
                stop=uno(
                    "salida.stop_fijo", "salida.stop_atr", "salida.stop_pct", "salida.stop_nivel"
                ),
                objetivo=uno(
                    "salida.objetivo_fijo",
                    "salida.objetivo_atr",
                    "salida.objetivo_r",
                    "salida.objetivo_nivel",
                    "salida.roi",
                ),
                trailing=uno("salida.trailing_atr", "salida.trailing_pct"),
                breakeven=uno("salida.breakeven"),
                parcial=uno("salida.parcial"),
                tiempo=uno("salida.tiempo"),
                viernes=uno("salida.cierre_viernes"),
                contraria=uno("salida.senal_contraria", "salida.senal_con_beneficio"),
                perdidas=uno("guardian.pausa_perdidas"),
                drawdown=uno("guardian.pausa_drawdown"),
                regimen=uno("guardian.pausa_regimen"),
                spread=uno("guardian.pausa_spread"),
                anomalias=uno("guardian.anomalias"),
                noticias=uno("guardian.pausa_noticias"),
                sanador=uno("guardian.self_healer"),
                prop=uno("guardian.prop_firm"),
                ks=uno("guardian.kill_switch"),
                rr=uno("guardian.rr_minimo"),
            )
        )
        for m in enganchados:  # el nivel de su dirección (ADR-0070)
            if m.tipo in ("salida.stop_nivel", "salida.objetivo_nivel", "salida.roi"):
                nodos[m.id].extra["direccion"] = nodos[n.id].p["direccion"]

    series = [
        nodos[n.id]
        for n in orden_topologico(grafo)
        if catalogo.obtener(n.tipo).categoria
        not in ("orden", "salida", "riesgo", "gestion", "guardian")
        or n.tipo in GUARDIAN_SERIE
    ]
    parametros = [_parametro(n, k, catalogo) for n in por_id for k in sorted(n.params)]
    return EaIR(
        id=grafo.id,
        timeframe=TIMEFRAMES[grafo.timeframe],
        parametros=parametros,
        fuentes=dict(sorted(fuentes.items())),
        series=series,
        auxiliares=[nodos[n.id] for n in por_id if n.tipo in AUXILIARES],
        ordenes=ordenes,
        profundidad=profundidad,
        ventanas=[VENTANA[n.tipo].format(id=n.id) for n in por_id if n.tipo in VENTANA],
        magico=0,
        gestion=[nodos[n.id] for n in por_id if catalogo.obtener(n.tipo).categoria == "gestion"],
    )
