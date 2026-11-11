"""Las rutas del Copilot (plan de la fase 6, §4; ADR-0049).

La API no le da al Copilot ni exportar, ni operar, ni datos de cuentas: solo recibe el grafo del
lienzo y devuelve operaciones ya validadas, que el lienzo enseña como diferencia.
"""

import json
import shutil
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, ValidationError

from copiloto import contexto
from copiloto.contexto import FUNCIONES
from copiloto.copiloto import proponer
from copiloto.legendario import AVISO_IDEA, Preguntas, legendario, mensaje_investigacion
from copiloto.operaciones import Operacion, OperacionInvalida, aplicar, grafo_vacio
from copiloto.proveedores import (
    MODELO_CLAUDE,
    MODELO_LOCAL,
    URL_OLLAMA,
    NoDisponible,
    Proveedor,
    por_defecto,
)
from copiloto.registro import RegistroCopiloto
from core.graph.esquema import Grafo
from core.graph.migrar import GrafoInvalido, migrar
from core.graph.salud import salud
from core.graph.validar import validar_datos
from core.mql.importar import importar_ea
from core.trials.registro import Registro


class Turno(BaseModel):
    rol: Literal["usuario", "copiloto"]
    texto: str = Field(max_length=20_000)


class PeticionCopiloto(BaseModel):
    grafo: dict[str, Any]
    mensaje: str = Field(default="", max_length=8000)
    funcion: Literal["editar", "explicar", "siguiente", "auditar", "informe"] = "editar"
    historial: list[Turno] = Field(default_factory=list, max_length=200)  # Chat Ingeniero
    simbolo: str | None = None  # para la auditoría: el activo en que se usa
    resultados: dict[str, Any] | None = None  # del backtest o la validación, nunca del holdout


class CodigoEA(BaseModel):
    codigo: str = Field(min_length=1, max_length=200_000)
    nombre: str = Field(default="importado", max_length=200)


class Aplicar(BaseModel):
    grafo: dict[str, Any]
    operaciones: list[Operacion]


class Aceptadas(BaseModel):
    indices: list[int]
    grafo: dict[str, Any] | None = None


def _ollama(url: str = URL_OLLAMA) -> dict[str, Any]:
    try:
        with urllib.request.urlopen(f"{url}/api/tags", timeout=2) as r:  # solo localhost
            modelos = [m["name"] for m in json.loads(r.read().decode("utf-8")).get("models", [])]
    except OSError, ValueError:
        return {"activo": False, "modelo": MODELO_LOCAL, "instalado": False}
    return {"activo": True, "modelo": MODELO_LOCAL, "instalado": MODELO_LOCAL in modelos}


def _id_ea(nombre: str) -> str:
    import re

    s = re.sub(r"[^a-z0-9_-]+", "-", Path(nombre).stem.lower()).strip("-")[:60]
    return s if s and s[0].isalnum() else "importado"


def reglas_fijas(grafo: dict[str, Any], simbolo: str | None, raiz: Path) -> list[dict[str, Any]]:
    """La auditoría fija, sin IA (`core/graph/salud.py`); si no es un grafo, sus errores."""
    try:
        g = Grafo.model_validate(migrar(grafo))
    except GrafoInvalido, ValidationError:
        return [{"codigo": e.codigo, "nodo": e.nodo, "mensaje": e.mensaje}
                for e in validar_datos(grafo)]  # fmt: skip
    corte = None
    if simbolo:
        with Registro(raiz / "forja.sqlite") as reg:
            corte = reg.corte(simbolo.upper())
    return [f.__dict__ for f in salud(g, simbolo=simbolo, corte=corte).fallos]


def registrar(app: FastAPI, raiz: Path, fabrica: Callable[[], Proveedor] | None = None) -> None:
    """`fabrica`: el proveedor (por defecto, Claude Code con Ollama de reserva)."""
    temporal = raiz / "copiloto" / "tmp"

    def proveedor() -> Proveedor:
        if fabrica is not None:
            return fabrica()
        temporal.mkdir(parents=True, exist_ok=True)
        return por_defecto(carpeta=temporal)

    @app.get("/api/copiloto/estado")
    def estado_copiloto() -> dict[str, Any]:
        """Qué motores hay: Claude Code (el de siempre) y Ollama (solo de reserva)."""
        return {
            "claude_code": {
                "instalado": shutil.which("claude") is not None,
                "modelo": MODELO_CLAUDE,
            },
            "ollama": _ollama(),
        }

    @app.post("/api/copiloto/proponer")
    def proponer_copiloto(pet: PeticionCopiloto) -> dict[str, Any]:
        if pet.funcion not in FUNCIONES:
            raise HTTPException(422, f"función desconocida: {pet.funcion}")
        mensaje = pet.mensaje.strip()
        reglas = None
        if pet.funcion == "auditar":
            reglas = reglas_fijas(pet.grafo, pet.simbolo, raiz)
            mensaje = mensaje or "Audita la estrategia."
        elif pet.funcion == "informe":
            mensaje = mensaje or "Redacta el informe de diseño."
        elif not mensaje:
            raise HTTPException(422, "falta el mensaje")
        try:
            p = proponer(
                pet.grafo,
                mensaje,
                proveedor(),
                funcion=pet.funcion,
                resultados=pet.resultados,
                historial=[(t.rol, t.texto) for t in pet.historial] or None,
                reglas=None
                if reglas is None
                else [
                    f"{r['codigo']}{f' [{r["nodo"]}]' if r['nodo'] else ''} {r['mensaje']}"
                    for r in reglas
                ],
            )
        except NoDisponible as e:
            raise HTTPException(503, f"El Copilot no está disponible: {e}") from e
        sistemas = p.sistemas or [contexto.sistema(pet.mensaje, pet.grafo)]
        id_ = RegistroCopiloto(raiz).guardar(
            funcion=pet.funcion, mensaje=mensaje, grafo=pet.grafo, propuesta=p,
            sistemas=sistemas,
        )  # fmt: skip
        return {
            "conversacion": id_,
            "explicacion": p.explicacion,
            "operaciones": [o.model_dump() for o in p.operaciones],
            "grafo": p.grafo,
            "proveedor": p.proveedor,
            "modelo": p.modelo,
            "local": p.proveedor == "ollama",
            "intentos": len(p.intentos),
            "segundos": round(p.segundos, 1),
            "avisos": p.avisos,
            "errores": p.errores,
            "reglas": reglas,  # la auditoría fija (solo al auditar)
        }

    @app.post("/api/copiloto/legendario")
    def legendario_copiloto(pre: Preguntas) -> dict[str, Any]:
        """Las cinco preguntas → investigación en internet con fuentes → propuesta de grafo
        (ADR-0022). Tarda minutos: la búsqueda y la lectura de las fuentes van primero."""
        try:
            r = legendario(pre, proveedor())
        except NoDisponible as e:
            raise HTTPException(503, f"El Bot Legendario no está disponible: {e}") from e
        p = r.propuesta
        id_ = RegistroCopiloto(raiz).guardar(
            funcion="legendario",
            mensaje=mensaje_investigacion(pre),
            grafo=grafo_vacio(),
            propuesta=p,
            sistemas=p.sistemas,
            extra={
                "preguntas": pre.model_dump(),
                "informe": r.informe.model_dump(),
                "investigacion": {"proveedor": r.investigacion.proveedor,
                                  "modelo": r.investigacion.modelo,
                                  "segundos": r.investigacion.segundos},
            },
        )  # fmt: skip
        return {
            "conversacion": id_,
            "informe": r.informe.model_dump(),
            "aviso_idea": AVISO_IDEA,
            "explicacion": p.explicacion,
            "operaciones": [o.model_dump() for o in p.operaciones],
            "grafo": p.grafo,
            "proveedor": r.investigacion.proveedor,
            "modelo": r.investigacion.modelo,
            "local": r.investigacion.proveedor == "ollama",
            "segundos": round(r.segundos, 1),
            "avisos": r.avisos,
            "errores": p.errores,
        }

    @app.post("/api/importar-ea")
    def importar_ea_patrones(cuerpo: CodigoEA) -> dict[str, Any]:
        """Un .mq5/.mq4 → grafo: la vuelta completa si es de Forja, o los patrones de un EA simple
        (§11). Sin IA: lo que no entiende sale con su línea."""
        r = importar_ea(cuerpo.codigo, Path(cuerpo.nombre).stem)
        return {
            "grafo": r.grafo.model_dump(mode="json", exclude_none=True) if r.grafo else None,
            "origen": r.origen,
            "avisos": r.avisos,
            "no_entendido": [x.__dict__ for x in r.no_entendido],
        }

    @app.post("/api/copiloto/importar-ea")
    def importar_ea_copiloto(cuerpo: CodigoEA) -> dict[str, Any]:
        """Lo que los patrones no entienden: el Copilot lee el código y propone un grafo con las
        operaciones de siempre. La equivalencia se confirma en el tester, no aquí (§11)."""
        r = importar_ea(cuerpo.codigo, Path(cuerpo.nombre).stem)
        pistas = "".join(f"\n- línea {x.numero}: {x.motivo}" for x in r.no_entendido)
        mensaje = (
            "Convierte este EA de MetaTrader en un grafo de Forja que haga lo mismo: mismas "
            "entradas, salidas, stops, objetivos y lotes. Pon el timeframe del EA con "
            "cambiar_grafo. Lo que no puedas montar con los bloques, dilo en la explicación "
            "con su línea."
            + (f" El importador automático no entendió:{pistas}" if pistas else "")
            + "\nCódigo:\n"
            + cuerpo.codigo[:60_000]
        )
        base = grafo_vacio(_id_ea(cuerpo.nombre), f"Importado: {Path(cuerpo.nombre).stem}")
        try:
            p = proponer(base, mensaje, proveedor())
        except NoDisponible as e:
            raise HTTPException(503, f"El Copilot no está disponible: {e}") from e
        id_ = RegistroCopiloto(raiz).guardar(
            funcion="importar_ea", mensaje=mensaje, grafo=base, propuesta=p, sistemas=p.sistemas
        )
        return {
            "conversacion": id_,
            "grafo": p.grafo,
            "explicacion": p.explicacion,
            "local": p.proveedor == "ollama",
            "modelo": p.modelo,
            "avisos": [
                *p.avisos,
                "Propuesto por el Copilot: confirma la equivalencia en el tester de MT5.",
            ],
            "errores": p.errores,
        }

    @app.post("/api/copiloto/aplicar")
    def aplicar_copiloto(cuerpo: Aplicar) -> dict[str, Any]:
        """Las operaciones elegidas sobre el grafo del lienzo: la misma lógica que valida la
        propuesta, para aceptar por partes sin repetirla en la web."""
        try:
            a = aplicar(cuerpo.grafo, cuerpo.operaciones)
        except OperacionInvalida as e:
            return {"grafo": None, "errores": [{"codigo": "COP", "nodo": None, "mensaje": str(e)}]}
        return {"grafo": a.datos, "errores": [x.__dict__ for x in a.errores]}

    @app.post("/api/copiloto/conversaciones/{id_}/aceptadas")
    def aceptar_copiloto(id_: str, cuerpo: Aceptadas) -> dict[str, Any]:
        try:
            d = RegistroCopiloto(raiz).marcar_aceptadas(id_, cuerpo.indices, cuerpo.grafo)
        except KeyError as e:
            raise HTTPException(404, "no existe esa conversación") from e
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
        return {"conversacion": id_, "aceptadas": d["aceptadas"]}
