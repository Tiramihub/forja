"""API de Forja sobre el núcleo (plan de la Fase 4, §2).

Solo escucha en 127.0.0.1 (§14). Sirve lo que calcula `core/` y pone en la cola los trabajos, que
son los comandos del CLI: no repite ninguna regla. No guarda ni sirve credenciales.
"""

import asyncio
import json
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, ValidationError

import core
from cli.config import raiz_almacen
from core.graph.catalogo import CATALOGO
from core.graph.esquema import Grafo
from core.graph.migrar import GrafoInvalido, cargar
from core.graph.validar import error_de_esquema, validar
from core.proyectos import ErrorProyectos, Proyectos, copia_de_seguridad, diferencia
from workers.cola import ESTADOS_FINALES, Cola, ErrorPeticion, Tarea
from workers.tareas import TAREAS, analizar

AVISO = "Simulación sobre datos pasados: Forja no promete rentabilidad."


class NuevoNombre(BaseModel):
    nombre: str = Field(min_length=1, max_length=200)


class NuevaVersion(BaseModel):
    grafo: dict[str, Any]
    comentario: str = ""


class NuevoTrabajo(BaseModel):
    tipo: str
    opciones: dict[str, Any] = Field(default_factory=dict)


def _errores(datos: dict[str, Any]) -> list[dict[str, Any]]:
    try:
        g = Grafo.model_validate(datos)
    except ValidationError as e:
        errores = [error_de_esquema(e)]
    else:
        errores = validar(g)
    return [{"codigo": e.codigo, "nodo": e.nodo, "mensaje": e.mensaje} for e in errores]


def crear_app(
    raiz: Path | None = None, tareas: dict[str, Tarea] | None = None, ligeros: int = 2
) -> FastAPI:
    """`raiz`: el almacén (por defecto, el del CLI). `tareas`: los tipos de trabajo."""
    raiz = raiz or raiz_almacen()
    tareas = TAREAS if tareas is None else tareas
    entorno = {"FORJA_DATA_STORE": str(raiz)}

    @asynccontextmanager
    async def vida(app: FastAPI) -> AsyncIterator[None]:
        for base in ("proyectos.sqlite", "forja.sqlite"):
            copia_de_seguridad(raiz / base, raiz / "copias", guardar=10)
        cola = Cola(raiz / "trabajos.sqlite", tareas, entorno=entorno, ligeros=ligeros)
        cola.arrancar()
        app.state.cola = cola
        Proyectos(raiz / "proyectos.sqlite").cerrar()  # crea la base si no existe
        try:
            yield
        finally:
            cola.parar()

    app = FastAPI(title="Forja", version=core.__version__, lifespan=vida)

    def proyectos() -> Proyectos:
        """Una conexión por petición: FastAPI atiende cada una en un hilo del grupo."""
        return Proyectos(raiz / "proyectos.sqlite")

    def cola() -> Cola:
        c: Cola = app.state.cola
        return c

    # --- generales ---------------------------------------------------------------

    @app.get("/api/estado")
    def estado() -> dict[str, Any]:
        return {"forja": core.__version__, "motor": core.MOTOR_VERSION, "aviso": AVISO}

    @app.get("/api/catalogo")
    def catalogo() -> list[dict[str, Any]]:
        return [CATALOGO.obtener(t).model_dump(mode="json") for t in CATALOGO.tipos()]

    @app.post("/api/grafos/validar")
    def validar_grafo(datos: dict[str, Any]) -> dict[str, Any]:
        errores = _errores(datos)
        return {"valido": not errores, "errores": errores}

    # --- proyectos y versiones ----------------------------------------------------

    @app.get("/api/proyectos")
    def lista_proyectos() -> list[dict[str, Any]]:
        with proyectos() as pr:
            return [p.__dict__ for p in pr.proyectos()]

    @app.post("/api/proyectos", status_code=201)
    def crear_proyecto(cuerpo: NuevoNombre) -> dict[str, Any]:
        try:
            with proyectos() as pr:
                return pr.crear_proyecto(cuerpo.nombre).__dict__
        except ErrorProyectos as e:
            raise HTTPException(409, str(e)) from e

    @app.get("/api/proyectos/{proyecto_id}/estrategias")
    def lista_estrategias(proyecto_id: int) -> list[dict[str, Any]]:
        with proyectos() as pr:
            return [e.__dict__ for e in pr.estrategias(proyecto_id)]

    @app.post("/api/proyectos/{proyecto_id}/estrategias", status_code=201)
    def crear_estrategia(proyecto_id: int, cuerpo: NuevoNombre) -> dict[str, Any]:
        try:
            with proyectos() as pr:
                return pr.crear_estrategia(proyecto_id, cuerpo.nombre).__dict__
        except ErrorProyectos as e:
            raise HTTPException(409, str(e)) from e

    @app.get("/api/estrategias/{estrategia_id}/versiones")
    def lista_versiones(estrategia_id: int) -> list[dict[str, Any]]:
        with proyectos() as pr:
            return [v.__dict__ for v in pr.versiones(estrategia_id)]

    @app.post("/api/estrategias/{estrategia_id}/versiones", status_code=201)
    def guardar_version(estrategia_id: int, cuerpo: NuevaVersion) -> dict[str, Any]:
        errores = _errores(cuerpo.grafo)
        if errores:
            raise HTTPException(422, {"errores": errores})
        try:
            with proyectos() as pr:
                v = pr.guardar(estrategia_id, cargar(cuerpo.grafo), cuerpo.comentario)
        except (ErrorProyectos, GrafoInvalido) as e:
            raise HTTPException(422, str(e)) from e
        return v.__dict__

    @app.get("/api/estrategias/{estrategia_id}/versiones/{numero}")
    def leer_version(estrategia_id: int, numero: int) -> dict[str, Any]:
        try:
            with proyectos() as pr:
                g = pr.grafo(estrategia_id, numero)
        except ErrorProyectos as e:
            raise HTTPException(404, str(e)) from e
        return g.model_dump(mode="json")

    @app.get("/api/estrategias/{estrategia_id}/diferencia")
    def ver_diferencia(estrategia_id: int, a: int, b: int) -> dict[str, Any]:
        try:
            with proyectos() as pr:
                d = diferencia(pr.grafo(estrategia_id, a), pr.grafo(estrategia_id, b))
        except ErrorProyectos as e:
            raise HTTPException(404, str(e)) from e
        return {
            "anadidos": d.anadidos,
            "quitados": d.quitados,
            "cambiados": [c.__dict__ for c in d.cambiados],
            "iguales": d.iguales,
        }

    # --- trabajos -----------------------------------------------------------------

    @app.post("/api/trabajos", status_code=202)
    def nuevo_trabajo(cuerpo: NuevoTrabajo) -> dict[str, Any]:
        if cuerpo.tipo not in tareas:
            raise HTTPException(422, f"tipo de trabajo desconocido: {cuerpo.tipo}")
        try:
            if cuerpo.tipo in TAREAS:  # los comandos del CLI se comprueban antes de encolarlos
                analizar(cuerpo.tipo, cuerpo.opciones)
            id_ = cola().enviar(cuerpo.tipo, cuerpo.opciones)
        except ErrorPeticion as e:
            raise HTTPException(422, str(e)) from e
        t = cola().trabajo(id_)
        assert t is not None
        return t

    @app.get("/api/trabajos")
    def lista_trabajos(limite: int = 50) -> list[dict[str, Any]]:
        return cola().trabajos(limite)

    @app.get("/api/trabajos/{id_}")
    def leer_trabajo(id_: str) -> dict[str, Any]:
        t = cola().trabajo(id_)
        if t is None:
            raise HTTPException(404, "no existe ese trabajo")
        return t

    @app.post("/api/trabajos/{id_}/cancelar")
    def cancelar_trabajo(id_: str) -> dict[str, Any]:
        if cola().trabajo(id_) is None:
            raise HTTPException(404, "no existe ese trabajo")
        return {"cancelado": cola().cancelar(id_)}

    @app.get("/api/trabajos/{id_}/eventos")
    async def eventos(id_: str) -> StreamingResponse:
        """El trabajo por SSE: un evento cada vez que cambia, y el último al terminar."""
        if cola().trabajo(id_) is None:
            raise HTTPException(404, "no existe ese trabajo")

        async def flujo() -> AsyncIterator[str]:
            anterior = None
            while True:
                t = cola().trabajo(id_)
                if t is None:
                    return
                texto = json.dumps(t, ensure_ascii=False)
                if texto != anterior:
                    yield f"data: {texto}\n\n"
                    anterior = texto
                if t["estado"] in ESTADOS_FINALES:
                    return
                await asyncio.sleep(float(os.environ.get("FORJA_SSE_INTERVALO", "0.25")))

        return StreamingResponse(flujo(), media_type="text/event-stream")

    return app
