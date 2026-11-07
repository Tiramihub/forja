"""Blueprint: diseño por formulario que termina en un grafo (ADR-0019; plan de la Fase 4, §6).

- **Guiado, 6 pasos:** identidad, entrada, lados, salidas, tamaño y test final. La misma entrada
  sirve a los dos lados.
- **Avanzado, 9 pasos:** identidad, frontera operativa (horario y días), entrada larga, entrada
  corta (independientes), exclusiones en 4 familias (calendario, horario, volatilidad y
  tendencia), salidas, salida por tiempo, tamaño y test final.
- **Solo usa nodos que ya existen** (respuesta 10 del plan): ni Kelly ni Ryan Jones. El grafo que
  sale es el mismo que se haría en el lienzo: pasa por `cargar` (G01-G12) y se guarda igual.
- **El test final** (respuesta 11) es una lista de control: las comprobaciones de salud de la
  barra superior y los peldaños de la escalera del principio 10, que un diseño nuevo aún no ha
  subido.
- Las plantillas base de la biblioteca son Blueprints (`core/blueprint/plantillas.py`): cada
  grafo sale de un solo sitio.
"""

from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from core.data.formato import Timeframe
from core.graph.esquema import Grafo
from core.graph.migrar import cargar
from core.graph.salud import RIESGO_MAX_PCT, salud

Familia = Literal[
    "cruce_medias", "ruptura_donchian", "reversion_rsi_bollinger", "supertrend", "ruptura_sesion"
]
Dia = Literal["lunes", "martes", "miercoles", "jueves", "viernes"]
Lados = Literal["largo", "corto", "ambos"]

PASOS_GUIADO = ("identidad", "entrada", "lados", "salidas", "tamano", "test")
PASOS_AVANZADO = (
    "identidad", "frontera", "largo", "corto", "exclusiones", "salidas", "tiempo", "tamano", "test",
)  # fmt: skip

NOMBRE_FAMILIA: dict[str, str] = {
    "cruce_medias": "Cruce de medias",
    "ruptura_donchian": "Ruptura de Donchian",
    "reversion_rsi_bollinger": "Reversión con RSI y Bollinger",
    "supertrend": "Tendencia con Supertrend",
    "ruptura_sesion": "Ruptura del rango de la sesión",
}


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class Entrada(_Modelo):
    """La señal de un lado. Solo cuentan los campos de su familia."""

    familia: Familia = "cruce_medias"
    media: Literal["sma", "ema", "smma", "lwma"] = "ema"
    rapida: int = Field(default=10, ge=1, le=1000)
    lenta: int = Field(default=30, ge=2, le=1000)
    barras: int = Field(default=20, ge=2, le=1000)  # Donchian
    rsi: int = Field(default=14, ge=2, le=1000)
    extremo: float = Field(default=30.0, gt=0, lt=50)  # sobreventa; la sobrecompra es 100 − extremo
    bandas: int = Field(default=20, ge=2, le=1000)
    desviaciones: float = Field(default=2.0, ge=0.1, le=10)
    st_periodo: int = Field(default=10, ge=1, le=200)
    st_multiplicador: float = Field(default=3.0, ge=0.1, le=20)

    @model_validator(mode="after")
    def _medias(self) -> Entrada:
        if self.familia == "cruce_medias" and self.rapida >= self.lenta:
            raise ValueError("la media rápida debe tener un periodo menor que la lenta")
        return self


class Exclusiones(_Modelo):
    """Las 4 familias de exclusión. Todo lo que se excluye se puede optimizar después: cuenta en
    el registro como cualquier otra prueba."""

    dias: list[Dia] = Field(default_factory=list)  # calendario
    desde_hora: int = Field(default=0, ge=0, le=23)  # horario del bróker
    hasta_hora: int = Field(default=24, ge=1, le=24)
    volatilidad: Literal["todas", "solo_alta", "solo_baja"] = "todas"  # ATR frente a su media
    adx_minimo: float | None = Field(default=None, gt=0, lt=100)  # tendencia

    @model_validator(mode="after")
    def _horas(self) -> Exclusiones:
        if self.desde_hora >= self.hasta_hora:
            raise ValueError("el horario debe empezar antes de terminar")
        if len(self.dias) == 5:
            raise ValueError("excluir los cinco días deja la estrategia sin operar")
        return self


class Blueprint(_Modelo):
    modo: Literal["guiado", "avanzado"] = "guiado"
    nombre: str = Field(min_length=1, max_length=200)
    simbolo: str = Field(default="XAUUSD", pattern=r"^[A-Z0-9][A-Z0-9._]{0,31}$")
    timeframe: Timeframe = "H1"
    lados: Lados = "ambos"
    entrada: Entrada = Entrada()  # guiado: la de los dos lados
    corto: Entrada | None = None  # avanzado: la del lado corto, si es otra
    exclusiones: Exclusiones = Exclusiones()
    stop_atr: float = Field(default=2.0, ge=0.1, le=20)
    objetivo_r: float | None = Field(default=2.0, ge=0.1, le=20)
    trailing_atr: float | None = Field(default=None, ge=0.1, le=20)
    breakeven_r: float | None = Field(default=None, ge=0.1, le=20)
    tiempo: Literal["no", "barras", "fin_dia"] = "no"
    tiempo_barras: int = Field(default=24, ge=1, le=10_000)
    cierre_viernes: bool = False
    riesgo: Literal["porcentaje", "lote_fijo", "dinero"] = "porcentaje"
    riesgo_valor: float = Field(default=1.0, gt=0, le=1_000_000)

    @model_validator(mode="after")
    def _coherente(self) -> Blueprint:
        if self.modo == "guiado" and (self.corto is not None or self.exclusiones != Exclusiones()):
            raise ValueError("el modo guiado no tiene entrada corta propia ni exclusiones")
        if self.riesgo == "porcentaje" and self.riesgo_valor > 10:
            raise ValueError("el riesgo por operación no puede pasar del 10 %")
        return self


# --- del formulario al grafo ------------------------------------------------------------


class _Constructor:
    def __init__(self) -> None:
        self.nodos: list[dict[str, Any]] = []
        self._usados: set[str] = set()

    def nodo(self, id_: str, tipo: str, entradas: dict[str, str] | None = None,
             **params: Any) -> str:  # fmt: skip
        base, k = id_, 2
        while id_ in self._usados:
            id_, k = f"{base}_{k}", k + 1
        self._usados.add(id_)
        n: dict[str, Any] = {"id": id_, "tipo": tipo}
        if entradas:
            n["entradas"] = entradas
        if params:
            n["params"] = {k: {"valor": v} for k, v in params.items()}
        self.nodos.append(n)
        return id_

    def y(self, *senales: str | None) -> str | None:
        hay = [s for s in senales if s]
        if not hay:
            return None
        actual = hay[0]
        for s in hay[1:]:
            actual = self.nodo("y", "logica.y", {"a": actual, "b": s})
        return actual


def _senal(c: _Constructor, e: Entrada, lado: str) -> str | None:
    """La señal de entrada de un lado. None en la ruptura de sesión, que entra con orden stop."""
    largo = lado == "largo"
    if e.familia == "cruce_medias":
        r = c.nodo(f"{e.media}_rapida", f"indicador.{e.media}", {"serie": "precio.close"},
                   periodo=e.rapida)  # fmt: skip
        lenta = c.nodo(f"{e.media}_lenta", f"indicador.{e.media}", {"serie": "precio.close"},
                       periodo=e.lenta)  # fmt: skip
        tipo = "logica.cruza_arriba" if largo else "logica.cruza_abajo"
        return c.nodo(f"cruce_{lado}", tipo, {"a": r, "b": lenta})
    if e.familia == "ruptura_donchian":
        if largo:
            nivel = c.nodo("maximo_n", "nivel.maximo_n", barras=e.barras, incluir_actual="no")
            return c.nodo("rompe_arriba", "logica.cruza_arriba", {"a": "precio.close", "b": nivel})
        nivel = c.nodo("minimo_n", "nivel.minimo_n", barras=e.barras, incluir_actual="no")
        return c.nodo("rompe_abajo", "logica.cruza_abajo", {"a": "precio.close", "b": nivel})
    if e.familia == "reversion_rsi_bollinger":
        rsi = c.nodo("rsi", "indicador.rsi", {"serie": "precio.close"}, periodo=e.rsi)
        nivel = c.nodo(f"nivel_rsi_{lado}", "matematica.constante",
                       valor=e.extremo if largo else 100.0 - e.extremo)  # fmt: skip
        extremo = c.nodo(f"rsi_{lado}", "logica.comparar", {"a": rsi, "b": nivel},
                         operador="<" if largo else ">")  # fmt: skip
        bb = c.nodo("bollinger", "indicador.bollinger", {"serie": "precio.close"},
                    periodo=e.bandas, desviaciones=e.desviaciones)  # fmt: skip
        banda = f"{bb}.inferior" if largo else f"{bb}.superior"
        fuera = c.nodo(f"fuera_{lado}", "logica.comparar", {"a": "precio.close", "b": banda},
                       operador="<" if largo else ">")  # fmt: skip
        return c.y(extremo, fuera)
    if e.familia == "supertrend":
        st = c.nodo("supertrend", "indicador.supertrend", periodo=e.st_periodo,
                    multiplicador=e.st_multiplicador)  # fmt: skip
        if largo:
            gira = c.nodo("gira_arriba", "logica.cruza_arriba",
                          {"a": "precio.close", "b": f"{st}.linea"})  # fmt: skip
            return c.y(gira, f"{st}.alcista")
        baja = c.nodo("supertrend_bajista", "logica.no", {"a": f"{st}.alcista"})
        gira = c.nodo("gira_abajo", "logica.cruza_abajo", {"a": "precio.close", "b": f"{st}.linea"})
        return c.y(gira, baja)
    return None  # ruptura_sesion


def _filtros(c: _Constructor, ex: Exclusiones) -> str | None:
    filtros: list[str | None] = []
    if ex.desde_hora != 0 or ex.hasta_hora != 24:
        filtros.append(c.nodo("horario", "filtro.horario", desde_hora=ex.desde_hora,
                              hasta_hora=ex.hasta_hora))  # fmt: skip
    if ex.dias:
        excluir: dict[str, Any] = {d: "excluir" for d in ex.dias}
        filtros.append(c.nodo("dias", "filtro.dia_semana", None, **excluir))
    if ex.volatilidad != "todas":
        atr = c.nodo("atr", "indicador.atr", periodo=14)
        media = c.nodo("atr_medio", "indicador.sma", {"serie": atr}, periodo=100)
        op = ">" if ex.volatilidad == "solo_alta" else "<"
        filtros.append(c.nodo("volatilidad", "logica.comparar", {"a": atr, "b": media},
                              operador=op))  # fmt: skip
    if ex.adx_minimo is not None:
        adx = c.nodo("adx", "indicador.adx", periodo=14)
        umbral = c.nodo("adx_minimo", "matematica.constante", valor=ex.adx_minimo)
        filtros.append(c.nodo("tendencia", "logica.comparar", {"a": f"{adx}.adx", "b": umbral},
                              operador=">"))  # fmt: skip
    return c.y(*filtros)


def _salidas(c: _Constructor, bp: Blueprint, orden: str, lado: str) -> None:
    o = {"orden": orden}
    c.nodo(f"stop_{lado}", "salida.stop_atr", o, multiplo=bp.stop_atr, periodo_atr=14)
    if bp.objetivo_r is not None:
        c.nodo(f"objetivo_{lado}", "salida.objetivo_r", o, multiplo=bp.objetivo_r)
    if bp.trailing_atr is not None:
        c.nodo(f"trailing_{lado}", "salida.trailing_atr", o, multiplo=bp.trailing_atr,
               periodo_atr=14)  # fmt: skip
    if bp.breakeven_r is not None:
        c.nodo(f"breakeven_{lado}", "salida.breakeven", o, activar_r=bp.breakeven_r)
    if bp.tiempo == "barras":
        c.nodo(f"tiempo_{lado}", "salida.tiempo", o, modo="barras", barras=bp.tiempo_barras)
    elif bp.tiempo == "fin_dia":
        c.nodo(f"tiempo_{lado}", "salida.tiempo", o, modo="fin_dia")
    if bp.cierre_viernes:
        c.nodo(f"viernes_{lado}", "salida.cierre_viernes", o)
    if bp.riesgo == "porcentaje":
        c.nodo(f"riesgo_{lado}", "riesgo.porcentaje", o, riesgo_pct=bp.riesgo_valor)
    elif bp.riesgo == "lote_fijo":
        c.nodo(f"riesgo_{lado}", "riesgo.lote_fijo", o, lotes=bp.riesgo_valor)
    else:
        c.nodo(f"riesgo_{lado}", "riesgo.dinero", o, importe=bp.riesgo_valor)


def _id(nombre: str) -> str:
    import re
    import unicodedata

    limpio = unicodedata.normalize("NFD", nombre).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", limpio.lower()).strip("-") or "blueprint"


def a_grafo(bp: Blueprint) -> Grafo:
    """El grafo del formulario, ya validado (G01-G12). GrafoInvalido si no lo es."""
    c = _Constructor()
    filtro = _filtros(c, bp.exclusiones)
    lados = ("largo", "corto") if bp.lados == "ambos" else (bp.lados,)
    for lado in lados:
        e = bp.corto if (lado == "corto" and bp.corto is not None) else bp.entrada
        if e.familia == "ruptura_sesion":
            ayer = c.nodo("ayer", "nivel.dia", cual="anterior")
            senal = filtro or c.nodo("siempre", "filtro.horario", desde_hora=0, hasta_hora=24)
            nivel = {"nivel_largo": f"{ayer}.maximo"} if lado == "largo" else {
                "nivel_corto": f"{ayer}.minimo"}  # fmt: skip
            orden = c.nodo(f"ruptura_{lado}", "orden.stop", {"senal": senal, **nivel},
                           direccion=lado, cancelar="fin_dia", colocacion="inicio_dia")  # fmt: skip
        else:
            combinada = c.y(_senal(c, e, lado), filtro)
            assert combinada is not None
            orden = c.nodo(f"entrada_{lado}", "orden.mercado", {"senal": combinada},
                           direccion=lado)  # fmt: skip
        _salidas(c, bp, orden, lado)
    return cargar(
        {
            "schema_version": "1.1",
            "id": _id(bp.nombre),
            "nombre": bp.nombre,
            "simbolo_por_defecto": bp.simbolo,
            "timeframe": bp.timeframe,
            "nodos": c.nodos,
        }
    )


# --- test final ----------------------------------------------------------------------


@dataclass(frozen=True)
class Pregunta:
    texto: str
    estado: Literal["si", "no", "pendiente"]
    detalle: str = ""


ESCALERA = (
    ("backtest", "¿Tiene un backtest con costes?"),
    ("validacion", "¿Ha pasado la suite de validación?"),
    ("holdout", "¿Ha pasado el examen final en el holdout?"),
    ("paridad", "¿Coincide con el Strategy Tester de MT5?"),
    ("demo", "¿Lleva 3 meses o 50 operaciones en demo?"),
)


def lista_de_control(grafo: Grafo, *, capital: float = 10_000.0) -> list[Pregunta]:
    """La lista de control del último paso: las comprobaciones de salud y la escalera del
    principio 10. Un diseño recién salido del formulario tiene la escalera entera pendiente."""
    s = salud(grafo, capital=capital)
    codigos = {f.codigo: f for f in s.fallos}
    g = [f for f in s.fallos if f.codigo.startswith("G")]
    preguntas = [
        Pregunta(
            "¿El grafo es válido (G01-G12)?",
            "no" if g else "si",
            "; ".join(f.mensaje for f in g),
        ),
        Pregunta(
            f"¿Arriesga como mucho un {RIESGO_MAX_PCT:g} % por operación?",
            "no" if "riesgo_alto" in codigos else "si",
            codigos["riesgo_alto"].mensaje if "riesgo_alto" in codigos else "",
        ),
        Pregunta(
            "¿Ninguna condición se contradice?",
            "no" if "contradiccion" in codigos else "si",
            codigos["contradiccion"].mensaje if "contradiccion" in codigos else "",
        ),
        Pregunta(
            "¿Ningún parámetro está en el borde de su rango?",
            "no" if "borde_de_rango" in codigos else "si",
            codigos["borde_de_rango"].mensaje if "borde_de_rango" in codigos else "",
        ),
        Pregunta(
            "¿Tiene stop en todas sus órdenes?",
            "no" if any(f.codigo == "G09" for f in g) else "si",
        ),
    ]
    preguntas += [Pregunta(t, "pendiente") for _, t in ESCALERA]
    return preguntas
