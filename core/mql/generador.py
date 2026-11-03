"""Generador MQL determinista (§11): grafo → representación intermedia → plantillas → `.mq5`.

El mismo grafo da el mismo código, byte a byte: no entra la hora, ni el orden del JSON, ni
nada que no salga del grafo. Sin IA en esta ruta. La cabecera lleva los hashes y el grafo
(en Base64, para que el fichero sea ASCII), y con eso se hace la vuelta completa.

Las plantillas están en `mql/templates/`: el esqueleto del EA y una por tipo de nodo.
"""

import base64
import textwrap
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined

import core
from core.canonico import json_canonico
from core.graph.esquema import Grafo
from core.graph.hash import forma, hash_completo, hash_logica
from core.graph.migrar import cargar
from core.mql.ir import ErrorExportacion, NodoIR, construir

__all__ = ["ErrorExportacion", "generar", "grafo_de_mq"]

GENERADOR_VERSION = "0.1.0"
PLANTILLAS = Path(__file__).resolve().parents[2] / "mql" / "templates"
INICIO_GRAFO = "// forja-grafo-inicio"
FIN_GRAFO = "// forja-grafo-fin"
# Lo que `iMA` y compañía entienden como precio aplicado.
APLICADOS = {
    "close": "PRICE_CLOSE",
    "open": "PRICE_OPEN",
    "high": "PRICE_HIGH",
    "low": "PRICE_LOW",
    "tipico": "PRICE_TYPICAL",
    "mediano": "PRICE_MEDIAN",
}


def plantillas_de_nodos(lenguaje: str = "mql5") -> frozenset[str]:
    """Los tipos de nodo que tienen plantilla."""
    carpeta = PLANTILLAS / lenguaje / "nodos"
    return frozenset(f.name.removesuffix(".j2") for f in carpeta.glob("*.j2"))


def _entorno() -> Environment:
    return Environment(
        loader=FileSystemLoader(PLANTILLAS),
        undefined=StrictUndefined,
        autoescape=False,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )


def _aplicado(n: NodoIR) -> str:
    """El precio aplicado de un indicador nativo sobre una fuente de precio."""
    fuente, puerto = n.refs["serie"]
    if fuente != "precio" or puerto not in APLICADOS:
        raise ErrorExportacion(f"{n.id}: un indicador sobre otra serie aún no tiene plantilla")
    return APLICADOS[puerto]


def grafo_de_mq(texto: str) -> Grafo:
    """La vuelta completa: el grafo que lleva dentro un EA generado por Forja."""
    lineas = texto.splitlines()
    if INICIO_GRAFO not in lineas or FIN_GRAFO not in lineas:
        raise ErrorExportacion("este fichero no lo generó Forja: no lleva el grafo")
    trozos = lineas[lineas.index(INICIO_GRAFO) + 1 : lineas.index(FIN_GRAFO)]
    return cargar(base64.b64decode("".join(t.removeprefix("// ") for t in trozos)).decode("utf-8"))


def generar(grafo: Grafo, lenguaje: str = "mql5") -> str:
    if lenguaje != "mql5":
        raise ErrorExportacion(f"{lenguaje}: el generador todavía no lo escribe")
    ea = construir(grafo)
    # Cada EA tiene sus números mágicos, sacados de su lógica: nada que dependa de la máquina.
    ea.magico = int(hash_logica(grafo)[:7], 16)
    env = _entorno()
    for n in ea.series:
        if "serie" in n.refs and n.tipo.startswith("indicador."):
            n.extra["aplicado"] = _aplicado(n)

    def macro(n: NodoIR, nombre: str) -> str:
        modulo: Any = env.get_template(f"{lenguaje}/nodos/{n.tipo}.j2").module
        texto: str = getattr(modulo, nombre)(n)
        return texto.rstrip("\n")

    env.globals["macro"] = macro
    canonico = json_canonico(forma(grafo, "completo"))
    grafo_b64 = base64.b64encode(canonico.encode("utf-8")).decode("ascii")
    texto = env.get_template(f"{lenguaje}/ea.j2").render(
        ea=ea,
        arrays=sorted(
            [*ea.fuentes, *(a for n in ea.series for a in n.salidas.values())],
        ),
        calculados=sorted(a for n in ea.series for a in n.salidas.values()),
        forja_version=core.__version__,
        generador_version=GENERADOR_VERSION,
        hash_logica=hash_logica(grafo),
        hash_completo=hash_completo(grafo),
        inicio_grafo=INICIO_GRAFO,
        fin_grafo=FIN_GRAFO,
        grafo_lineas=textwrap.wrap(grafo_b64, 90),
        fuente_copia={
            "close": "CopyClose",
            "open": "CopyOpen",
            "high": "CopyHigh",
            "low": "CopyLow",
        },
    )
    if not texto.isascii():  # el grafo va en Base64: lo demás debe ser ASCII
        raise ErrorExportacion("el código generado no es ASCII: revisa las plantillas")
    return texto
