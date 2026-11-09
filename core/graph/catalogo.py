"""Catálogo de tipos de nodo.

En la Fase 0 solo existe el modelo y los nodos de ejemplo del grafo de §5, más las fuentes
implícitas de sistema (`precio`, `tiempo`, `mercado`). Las fórmulas llegan en la fase 1.
"""

import copy
import re
from collections.abc import Iterable
from typing import Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictFloat,
    StrictInt,
    StrictStr,
    model_validator,
)

from core.graph.tipos import TipoPuerto

CATEGORIA_FUENTE = "fuente"
# Categorías cuyos nodos son destino final del grafo (regla G07).
CATEGORIAS_SUMIDERO = frozenset({"orden", "visual", "gestion"})
CATEGORIA_ORDEN = "orden"
CATEGORIA_SALIDA = "salida"
CATEGORIA_RIESGO = "riesgo"
CATEGORIA_GESTION = "gestion"

_PATRON_TIPO = re.compile(r"^([a-z][a-z0-9_]*)\.([a-z][a-z0-9_]*)$")


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)


class EspecParam(_Modelo):
    """Lo que el catálogo permite para un parámetro de un tipo de nodo."""

    tipo: Literal["int", "float", "opcion"]
    min: StrictInt | StrictFloat | None = None
    max: StrictInt | StrictFloat | None = None
    opciones: tuple[str, ...] | None = None
    por_defecto: StrictInt | StrictFloat | StrictStr | None = None
    descripcion: str = ""

    @model_validator(mode="after")
    def _coherente(self) -> Self:
        if self.tipo == "opcion":
            if not self.opciones:
                raise ValueError("un parámetro de tipo opción necesita sus opciones")
            if self.min is not None or self.max is not None:
                raise ValueError("un parámetro de tipo opción no lleva rango")
            if self.por_defecto is not None and self.por_defecto not in self.opciones:
                raise ValueError(f"por_defecto {self.por_defecto!r} no está entre las opciones")
            return self
        if self.opciones is not None:
            raise ValueError("un parámetro numérico no lleva opciones")
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError(f"min ({self.min}) mayor que max ({self.max})")
        d = self.por_defecto
        if d is not None:
            if isinstance(d, str) or (self.tipo == "int" and not isinstance(d, int)):
                raise ValueError(f"por_defecto {d!r} no es de tipo {self.tipo}")
            if (self.min is not None and d < self.min) or (self.max is not None and d > self.max):
                raise ValueError(f"por_defecto {d} fuera del rango del catálogo")
        return self


class TipoNodo(_Modelo):
    tipo: str  # "indicador.ema"
    categoria: str
    entradas: dict[str, TipoPuerto] = Field(default_factory=dict)  # obligatorias
    entradas_opcionales: dict[str, TipoPuerto] = Field(default_factory=dict)
    salidas: dict[str, TipoPuerto] = Field(default_factory=dict)  # la primera, por defecto
    params: dict[str, EspecParam] = Field(default_factory=dict)
    repinta: bool = False  # si True, solo puede usarse su variante confirmada (G11)
    variante_confirmada: str | None = None
    es_stop: bool = False  # salida que cuenta como stop de pérdida (G09)
    # riesgo que necesita un stop para calcular el tamaño: la excepción no lo exime (G09)
    requiere_stop: bool = False
    # Tiene plantilla MQL. Si no, el motor lo ejecuta, pero el generador no puede exportarlo.
    exportable: bool = False
    descripcion: str

    @model_validator(mode="after")
    def _coherente(self) -> Self:
        m = _PATRON_TIPO.match(self.tipo)
        if m is None or m.group(1) != self.categoria:
            raise ValueError(f"el tipo {self.tipo!r} debe ser '{self.categoria}.<nombre>'")
        if self.repinta and not self.variante_confirmada:
            raise ValueError(f"{self.tipo} repinta y no declara su variante confirmada")
        if self.es_stop and self.categoria != CATEGORIA_SALIDA:
            raise ValueError("solo un nodo de la categoría 'salida' puede ser stop")
        if self.requiere_stop and self.categoria != CATEGORIA_RIESGO:
            raise ValueError("solo un nodo de la categoría 'riesgo' puede requerir stop")
        if set(self.entradas) & set(self.entradas_opcionales):
            raise ValueError(f"{self.tipo}: una entrada no puede ser obligatoria y opcional")
        if self.categoria == CATEGORIA_FUENTE and (self.entradas or self.params):
            raise ValueError("una fuente de sistema no tiene entradas ni parámetros")
        return self

    @property
    def nombre(self) -> str:
        return self.tipo.split(".", 1)[1]

    @property
    def es_fuente(self) -> bool:
        return self.categoria == CATEGORIA_FUENTE

    @property
    def todas_las_entradas(self) -> dict[str, TipoPuerto]:
        return {**self.entradas, **self.entradas_opcionales}

    @property
    def salida_por_defecto(self) -> str | None:
        return next(iter(self.salidas), None)


class Catalogo:
    """Registro de tipos de nodo. Las fuentes se referencian por su nombre (`precio`)."""

    def __init__(self) -> None:
        self._tipos: dict[str, TipoNodo] = {}

    def registrar(self, tipo_nodo: TipoNodo) -> None:
        if tipo_nodo.tipo in self._tipos:
            raise ValueError(f"tipo de nodo {tipo_nodo.tipo} ya registrado")
        v = tipo_nodo.variante_confirmada
        if v is not None:
            confirmada = self._tipos.get(v)
            if confirmada is None or confirmada.repinta:
                raise ValueError(
                    f"la variante confirmada {v} de {tipo_nodo.tipo} debe estar registrada "
                    "antes y no repintar"
                )
        self._tipos[tipo_nodo.tipo] = tipo_nodo

    def marcar_exportables(self, tipos: Iterable[str]) -> None:
        for t in tipos:
            self._tipos[t] = self._tipos[t].model_copy(update={"exportable": True})

    def obtener(self, tipo: str) -> TipoNodo:
        return self._tipos[tipo]

    def buscar(self, tipo: str) -> TipoNodo | None:
        return self._tipos.get(tipo)

    def fuente(self, nombre: str) -> TipoNodo | None:
        t = self._tipos.get(f"{CATEGORIA_FUENTE}.{nombre}")
        return t if t is not None and t.es_fuente else None

    def nombres_de_fuente(self) -> frozenset[str]:
        return frozenset(t.nombre for t in self._tipos.values() if t.es_fuente)

    def tipos(self) -> list[str]:
        return sorted(self._tipos)

    def copia(self) -> Catalogo:
        nuevo = Catalogo()
        nuevo._tipos = copy.copy(self._tipos)  # los TipoNodo son inmutables
        return nuevo


def _catalogo_de_ejemplo() -> Catalogo:
    P = TipoPuerto
    c = Catalogo()
    c.registrar(
        TipoNodo(
            tipo="fuente.precio",
            categoria=CATEGORIA_FUENTE,
            # close va primero: "precio" a secas es el cierre.
            salidas={n: P.PRECIO for n in ("close", "open", "high", "low", "tipico", "mediano")},
            descripcion="Precio bid de la barra; tipico = (H+L+C)/3, mediano = (H+L)/2.",
        )
    )
    c.registrar(
        TipoNodo(
            tipo="fuente.tiempo",
            categoria=CATEGORIA_FUENTE,
            salidas={"hora": P.ENTERO, "dia_semana": P.ENTERO},
            descripcion="Hora (0-23) y día de la semana (0 = lunes) de apertura, en UTC.",
        )
    )
    c.registrar(
        TipoNodo(
            tipo="fuente.mercado",
            categoria=CATEGORIA_FUENTE,
            salidas={"spread": P.SERIE, "volumen_ticks": P.SERIE},
            descripcion="Spread de la barra en puntos y volumen de ticks.",
        )
    )
    c.registrar(
        TipoNodo(
            tipo="indicador.ema",
            categoria="indicador",
            entradas={"serie": P.SERIE},
            salidas={"valor": P.SERIE},
            params={"periodo": EspecParam(tipo="int", min=1, max=10_000, descripcion="Barras")},
            descripcion="Media móvil exponencial con la inicialización de MetaTrader.",
        )
    )
    c.registrar(
        TipoNodo(
            tipo="logica.cruza_arriba",
            categoria="logica",
            entradas={"a": P.SERIE, "b": P.SERIE},
            salidas={"evento": P.EVENTO},
            descripcion="Evento en la barra en que a pasa de estar por debajo de b a encima.",
        )
    )
    c.registrar(
        TipoNodo(
            tipo="orden.mercado",
            categoria=CATEGORIA_ORDEN,
            entradas={"senal": P.SENAL},
            salidas={"orden": P.ORDEN},
            params={
                # Sin «ambos»: es un OCO y solo existe en las pendientes (stop y límite).
                # G10 lo rechaza aquí; el motor lo ejecutaría como corto.
                "direccion": EspecParam(
                    tipo="opcion", opciones=("largo", "corto"), por_defecto="largo"
                )
            },
            descripcion="Orden a mercado en la apertura de la barra siguiente a la señal.",
        )
    )
    c.registrar(
        TipoNodo(
            tipo="salida.stop_atr",
            categoria=CATEGORIA_SALIDA,
            entradas={"orden": P.ORDEN},
            params={
                "multiplo": EspecParam(tipo="float", min=0.1, max=50, descripcion="× ATR"),
                "periodo_atr": EspecParam(tipo="int", min=1, max=1_000, por_defecto=14),
            },
            es_stop=True,
            descripcion="Stop de pérdida a un múltiplo del ATR desde el precio de entrada.",
        )
    )
    c.registrar(
        TipoNodo(
            tipo="riesgo.porcentaje",
            categoria=CATEGORIA_RIESGO,
            entradas={"orden": P.ORDEN},
            params={
                "riesgo_pct": EspecParam(
                    tipo="float", min=0.01, max=100, descripcion="% del capital por operación"
                )
            },
            requiere_stop=True,
            descripcion="Tamaño tal que el stop cueste ese % del capital.",
        )
    )
    from core.graph import nodos_catalogo, nodos_fase1, nodos_gestion  # import local: usan este

    nodos_fase1.registrar(c)
    nodos_gestion.registrar(c)
    nodos_catalogo.registrar(c)
    return c


CATALOGO = _catalogo_de_ejemplo()
