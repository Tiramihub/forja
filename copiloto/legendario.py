"""El Bot Legendario (ADR-0022; plan de la fase 6, §6): cinco preguntas, una búsqueda en internet
con sus fuentes y una propuesta de grafo.

En dos pasos, como en StratOS: una llamada investiga (con WebSearch y WebFetch en Claude Code) y
devuelve un informe; luego el Copilot monta esa idea en un grafo vacío, con el bucle de
validación de siempre, sin volver a buscar en cada reintento. Lo que trae de internet es una
idea, no una prueba: el informe lo dice, y el grafo se prueba en Forja como cualquier otro.
"""

import re
import time
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from copiloto.copiloto import Propuesta, proponer
from copiloto.operaciones import grafo_vacio
from copiloto.proveedores import ConReserva, NoDisponible, Proveedor, Respuesta
from core.graph.catalogo import CATALOGO, Catalogo

Estilo = Literal["scalping", "intradia", "swing"]
Tipo = Literal["tendencia", "reversion", "ruptura", "momentum", "rango"]
Riesgo = Literal["conservador", "moderado", "agresivo"]
Timeframe = Literal["M1", "M5", "M15", "M30", "H1", "H4", "D1"]
RIESGO_PCT = {"conservador": 0.5, "moderado": 1.0, "agresivo": 2.0}
AVISO_IDEA = (
    "Lo que trae de internet es una idea, no una prueba: hay que validarla en Forja como "
    "cualquier otra estrategia, y cada prueba cuenta en el registro."
)


class Preguntas(BaseModel):
    """Las cinco decisiones."""

    model_config = ConfigDict(extra="forbid")
    estilo: Estilo
    mercado: str = Field(min_length=1, max_length=20, pattern=r"^[A-Za-z0-9._-]+$")
    tipo: Tipo
    timeframe: Timeframe
    riesgo: Riesgo


class Fuente(BaseModel):
    titulo: str
    url: str
    aporta: str = ""


class Informe(BaseModel):
    titulo: str = Field(min_length=1)
    idea: str = Field(min_length=1)
    reglas: list[str]
    por_que: str
    indicadores: list[str]
    riesgos: list[str]
    fuentes: list[Fuente]

    @field_validator("fuentes")
    @classmethod
    def _solo_web(cls, v: list[Fuente]) -> list[Fuente]:
        """Solo enlaces http(s): una página leída podría colar un `javascript:` (revisión del
        cierre de la 6b)."""
        return [f for f in v if f.url.strip().lower().startswith(("https://", "http://"))]


def esquema_informe() -> dict[str, Any]:
    texto = {"type": "string"}
    lista = {"type": "array", "items": texto}
    return {
        "type": "object",
        "properties": {
            "titulo": texto,
            "idea": texto,
            "reglas": lista,
            "por_que": texto,
            "indicadores": lista,
            "riesgos": lista,
            "fuentes": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"titulo": texto, "url": texto, "aporta": texto},
                    "required": ["titulo", "url", "aporta"],
                    "additionalProperties": False,
                },
            },
        },
        "required": ["titulo", "idea", "reglas", "por_que", "indicadores", "riesgos", "fuentes"],
        "additionalProperties": False,
    }


NOMBRES = {
    "scalping": "scalping (operaciones de minutos)",
    "intradia": "intradía (dentro del día)",
    "swing": "swing (varios días)",
    "tendencia": "seguimiento de tendencia",
    "reversion": "reversión a la media",
    "ruptura": "ruptura de rangos o niveles",
    "momentum": "momentum",
    "rango": "operar dentro de un rango",
}


def sistema_investigador(cat: Catalogo = CATALOGO, *, web: bool = True) -> str:
    bloques = ", ".join(t for t in cat.tipos() if not cat.obtener(t).es_fuente)
    como = (
        "Busca en internet (WebSearch) y lee las páginas que uses (WebFetch): artículos, blogs "
        "de traders, papers o foros serios. Cita solo fuentes que hayas leído, con su URL real."
        if web
        else "No puedes buscar en internet: usa lo que sabes, di que no hay fuentes consultadas y "
        "deja la lista de fuentes vacía. No inventes URL."
    )
    return f"""\
Eres el investigador del Bot Legendario de Forja, una plataforma que construye bots de trading
como un grafo de nodos. Hablas en español de España, directo y sin rodeos.

Tu trabajo: encontrar UNA estrategia concreta que encaje con lo que pide el usuario y describirla
con reglas objetivas (entrada, salida, stop, objetivo o salida por tiempo, filtros), que se puedan
montar con los bloques de Forja. {como}

- Elige la mejor idea que encuentres, no una lista. Si hay varias, quédate con la más concreta y
  mejor explicada.
- Las reglas, numéricas y sin ambigüedad: periodos, umbrales, horas (UTC), múltiplos de ATR.
- Lo que encuentres es una idea, no una prueba. Si una fuente da rentabilidades, dilas como "según
  la fuente", nunca como garantía. Forja la probará.
- En "riesgos", lo que puede fallar: regímenes en que no funciona, costes, sobreajuste de la fuente.
- La señal se calcula al cierre de la barra y se ejecuta en la apertura de la siguiente.

Los campos de la respuesta: "titulo" (un nombre corto), "idea" (de 3 a 6 frases), "reglas" (una
por elemento, con sus números), "por_que" (por qué podría tener ventaja, según las fuentes),
"indicadores" (solo los indicadores técnicos que usa, como «EMA 200» o «RSI 14»; nada de
métricas), "riesgos" (lo que puede fallar) y "fuentes".

Bloques que tiene Forja (tipos de nodo): {bloques}
"""


def mensaje_investigacion(p: Preguntas) -> str:
    return (
        f"Busco una estrategia de {NOMBRES[p.tipo]} para operar {p.mercado.upper()} en "
        f"{p.timeframe}, estilo {NOMBRES[p.estilo]}, con un riesgo {p.riesgo} "
        f"({RIESGO_PCT[p.riesgo]:g} % por operación). ¿Qué funciona ahora?"
    )


def mensaje_construccion(p: Preguntas, inf: Informe) -> str:
    reglas = "\n".join(f"- {r}" for r in inf.reglas)
    return (
        f"Monta en el grafo vacío esta estrategia del Bot Legendario, completa y válida.\n"
        f"Título: {inf.titulo}\nIdea: {inf.idea}\nReglas:\n{reglas}\n"
        f"Mercado {p.mercado.upper()}, timeframe {p.timeframe}. Riesgo del "
        f"{RIESGO_PCT[p.riesgo]:g} % por operación con riesgo.porcentaje en cada orden. "
        f"Empieza con cambiar_grafo: nombre = el título, timeframe = {p.timeframe} y "
        f"simbolo_por_defecto = {p.mercado.upper()}. Si una regla no se puede montar con los "
        "bloques, usa la más parecida y dilo en la explicación."
    )


def _id(titulo: str) -> str:
    s = unicodedata.normalize("NFD", titulo.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:48]
    return s or "legendario"


@dataclass
class ResultadoLegendario:
    preguntas: Preguntas
    informe: Informe
    investigacion: Respuesta
    propuesta: Propuesta
    avisos: list[str] = field(default_factory=list)

    @property
    def segundos(self) -> float:
        return self.investigacion.segundos + self.propuesta.segundos


def investigar(
    p: Preguntas, proveedor: Proveedor, cat: Catalogo = CATALOGO
) -> tuple[Informe, Respuesta]:
    esquema = esquema_informe()
    texto = mensaje_investigacion(p)
    if isinstance(proveedor, ConReserva):
        r = proveedor.pedir(
            sistema_investigador(cat),
            texto,
            esquema,
            web=True,
            sistema_reserva=sistema_investigador(cat, web=False),
        )
    else:
        r = proveedor.pedir(sistema_investigador(cat), texto, esquema, web=True)
    try:
        inf = Informe.model_validate(r.datos)
    except ValidationError as e:
        raise NoDisponible(f"el informe no sigue el esquema: {e.errors()[0]['msg']}") from e
    if r.proveedor == "ollama":
        inf.fuentes = []  # sin búsqueda, cualquier URL sería inventada
    return inf, r


def legendario(p: Preguntas, proveedor: Proveedor, cat: Catalogo = CATALOGO) -> ResultadoLegendario:
    inicio = time.monotonic()
    inf, r = investigar(p, proveedor, cat)
    if not r.segundos:
        r.segundos = time.monotonic() - inicio
    # Si Claude Code no pudo investigar, tampoco se le espera para montar.
    constructor = (
        proveedor.reserva
        if isinstance(proveedor, ConReserva) and r.proveedor == "ollama" and proveedor.reserva
        else proveedor
    )
    grafo = grafo_vacio(_id(inf.titulo), inf.titulo[:200], p.timeframe)
    propuesta = proponer(grafo, mensaje_construccion(p, inf), constructor, cat=cat)
    avisos = list(dict.fromkeys([*r.avisos, *propuesta.avisos]))
    if not inf.fuentes:
        avisos.append("Sin fuentes consultadas: la idea sale de lo que sabe el modelo.")
    return ResultadoLegendario(p, inf, r, propuesta, avisos)
