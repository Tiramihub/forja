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
from pydantic import BaseModel, Field

from copiloto import contexto
from copiloto.contexto import FUNCIONES
from copiloto.copiloto import proponer
from copiloto.operaciones import Operacion, OperacionInvalida, aplicar
from copiloto.proveedores import (
    MODELO_CLAUDE,
    MODELO_LOCAL,
    URL_OLLAMA,
    NoDisponible,
    Proveedor,
    por_defecto,
)
from copiloto.registro import RegistroCopiloto


class PeticionCopiloto(BaseModel):
    grafo: dict[str, Any]
    mensaje: str = Field(min_length=1, max_length=8000)
    funcion: Literal["editar", "explicar", "siguiente"] = "editar"
    resultados: dict[str, Any] | None = None  # del backtest o la validación, nunca del holdout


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
        try:
            p = proponer(
                pet.grafo, pet.mensaje, proveedor(), funcion=pet.funcion, resultados=pet.resultados
            )
        except NoDisponible as e:
            raise HTTPException(503, f"El Copilot no está disponible: {e}") from e
        sistemas = p.sistemas or [contexto.sistema(pet.mensaje, pet.grafo)]
        id_ = RegistroCopiloto(raiz).guardar(
            funcion=pet.funcion, mensaje=pet.mensaje, grafo=pet.grafo, propuesta=p,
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
