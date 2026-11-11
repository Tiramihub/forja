"""Las rutas del replay (plan de la fase 7, §4): velas e indicadores hasta el corte del holdout,
la sesión manual con el mismo motor y las sesiones guardadas."""

from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from core.data.almacen import Almacen
from core.engine.compilar import ErrorCompilacion
from core.engine.mercado import ErrorMercado
from core.engine.motor import Config
from core.engine.replay import ErrorReplay, OrdenManual
from core.flujos.backtest import ErrorBacktest, a_ns
from core.flujos.replay import (
    MAX_BARRAS,
    DatosReplay,
    datos_replay,
    guardar_sesion,
    leer_sesion,
    listar_sesiones,
    resumen_sesion,
    simular,
    velas,
)
from core.graph.esquema import Grafo
from core.trials.registro import Registro

AVISO = "Resultados sobre datos pasados."


class PeticionVelas(BaseModel):
    simbolo: str = Field(min_length=1, max_length=40)
    tf: str = Field(min_length=2, max_length=4)
    desde: str  # fecha ISO: la primera vela del replay
    barras: int = Field(default=MAX_BARRAS, ge=1, le=MAX_BARRAS)
    grafo: dict[str, Any] | None = None  # sus indicadores, como líneas
    dataset: str | None = None


class Orden(BaseModel):
    ts: str  # la apertura de la barra en cuyo cierre se decide
    accion: Literal["compra", "venta", "cerrar"]
    lotes: float = Field(default=0.01, gt=0, le=100)
    stop: float | None = Field(default=None, gt=0)  # distancia en precio
    objetivo: float | None = Field(default=None, gt=0)


class PeticionSesion(BaseModel):
    simbolo: str = Field(min_length=1, max_length=40)
    tf: str = Field(min_length=2, max_length=4)
    desde: str
    hasta: str  # la barra a la que ha llegado el replay
    ordenes: list[Orden] = Field(default_factory=list, max_length=5000)
    capital: float = Field(default=10_000.0, gt=0)
    dataset: str | None = None


class SesionGuardada(PeticionSesion):
    nombre: str = Field(default="replay", max_length=200)
    posicion: str | None = None
    estrategia: str | None = Field(default=None, max_length=40)  # "id:versión" de sus líneas


def registrar(
    app: FastAPI,
    raiz: Path,
    mercado_hasta_corte: Callable[[str, str, str | None], tuple[Any, int]],
    grafo_valido: Callable[[dict[str, Any]], Grafo],
) -> None:
    cache: dict[tuple[str, str | None], DatosReplay] = {}

    def datos(simbolo: str, dataset: str | None) -> DatosReplay:
        """Lo leído del almacén, en caché: en play se pide la sesión cada segundo."""
        clave = (simbolo, dataset)
        if clave not in cache:
            with Registro(raiz / "forja.sqlite") as reg:
                cache[clave] = datos_replay(Almacen(raiz), reg, simbolo, dataset)
            while len(cache) > 4:
                cache.pop(next(iter(cache)))
        return cache[clave]

    @app.post("/api/replay/velas")
    def ver_velas(pet: PeticionVelas) -> dict[str, Any]:
        g = grafo_valido(pet.grafo) if pet.grafo is not None else None
        try:
            m, corte = mercado_hasta_corte(pet.simbolo, pet.tf, pet.dataset)
            with Registro(raiz / "forja.sqlite") as reg:
                return velas(Almacen(raiz), reg, pet.simbolo.upper(), pet.tf, a_ns(pet.desde),
                             barras=pet.barras, grafo=g, m=m, corte=corte)  # fmt: skip
        except (ErrorBacktest, ErrorMercado, ErrorCompilacion, ValueError) as e:
            raise HTTPException(422, str(e)) from e

    @app.post("/api/replay/sesion")
    def ver_sesion(pet: PeticionSesion) -> dict[str, Any]:
        try:
            ordenes = [OrdenManual(a_ns(o.ts), o.accion, o.lotes, o.stop, o.objetivo)
                       for o in pet.ordenes]  # fmt: skip
            simbolo = pet.simbolo.upper()
            d = datos(simbolo, pet.dataset)
            with Registro(raiz / "forja.sqlite") as reg:
                s = simular(Almacen(raiz), reg, simbolo, pet.tf, a_ns(pet.desde), a_ns(pet.hasta),
                            ordenes, config=Config(capital=pet.capital), datos=d)  # fmt: skip
        except (ErrorBacktest, ErrorMercado, ErrorReplay, ValueError) as e:
            raise HTTPException(422, str(e)) from e
        return resumen_sesion(s) | {"aviso": AVISO}

    @app.get("/api/replay/sesiones")
    def sesiones() -> list[dict[str, Any]]:
        return listar_sesiones(raiz)

    @app.get("/api/replay/sesiones/{sid}")
    def sesion(sid: str) -> dict[str, Any]:
        d = leer_sesion(raiz, sid)
        if d is None:
            raise HTTPException(404, "no existe esa sesión")
        return d

    @app.post("/api/replay/sesiones")
    def nueva(pet: SesionGuardada) -> dict[str, Any]:
        return {"id": guardar_sesion(raiz, pet.model_dump())}

    @app.put("/api/replay/sesiones/{sid}")
    def guardar(sid: str, pet: SesionGuardada) -> dict[str, Any]:
        if leer_sesion(raiz, sid) is None:
            raise HTTPException(404, "no existe esa sesión")
        return {"id": guardar_sesion(raiz, pet.model_dump(), sid)}
