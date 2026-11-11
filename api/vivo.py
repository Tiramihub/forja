"""Las rutas de la operación (plan de la fase 7, §5): las sesiones de papel, el interruptor, la
deriva y las alertas. Nada de aquí toca una cuenta: el interruptor del EA es un fichero que el EA
lee en la carpeta común de MT5."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from core.graph.migrar import cargar_fichero
from core.vivo import alertas, sesion


class NuevaSesion(BaseModel):
    estrategia: int
    numero: int
    simbolo: str = Field(min_length=1, max_length=40)
    capital: float = Field(default=10_000.0, gt=0)
    validacion: str | None = Field(default=None, max_length=300)


def registrar(
    app: FastAPI,
    raiz: Path,
    encolar: Callable[[str, dict[str, Any]], dict[str, Any]],
    fichero_de_version: Callable[[int, int], Path],
) -> None:
    def leer(sid: str) -> dict[str, Any]:
        try:
            return sesion.leer(raiz, sid)
        except sesion.ErrorSesion as e:
            raise HTTPException(404, str(e)) from e

    @app.get("/api/vivo/sesiones")
    def sesiones() -> list[dict[str, Any]]:
        return sesion.listar(raiz)

    @app.get("/api/vivo/sesiones/{sid}")
    def ver(sid: str) -> dict[str, Any]:
        return leer(sid)

    @app.post("/api/vivo/sesiones", status_code=202)
    def nueva(pet: NuevaSesion) -> dict[str, Any]:
        grafo = cargar_fichero(fichero_de_version(pet.estrategia, pet.numero))
        try:
            sid = sesion.crear(raiz, grafo, pet.simbolo, capital=pet.capital,
                               validacion=pet.validacion)  # fmt: skip
        except sesion.ErrorSesion as e:
            raise HTTPException(422, str(e)) from e
        return {"sesion": sid, "trabajo": encolar("papel", {"sesion": sid})}

    @app.post("/api/vivo/sesiones/{sid}/parar")
    def parar(sid: str) -> dict[str, Any]:
        """El interruptor manual del papel."""
        leer(sid)
        sesion.parar(raiz, sid)
        return leer(sid)

    @app.post("/api/vivo/sesiones/{sid}/reanudar", status_code=202)
    def reanudar(sid: str) -> dict[str, Any]:
        leer(sid)
        sesion.reanudar(raiz, sid)
        return {"sesion": sid, "trabajo": encolar("papel", {"sesion": sid})}

    @app.get("/api/vivo/alertas")
    def ver_alertas(maximo: int = 200) -> list[dict[str, Any]]:
        return alertas.leer(raiz, max(1, min(maximo, alertas.MAX_LEIDAS)))
