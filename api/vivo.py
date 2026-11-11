"""Las rutas de la operación (plan de la fase 7, §5): las sesiones de papel, el interruptor, la
deriva y las alertas. Nada de aquí toca una cuenta: el interruptor del EA es un fichero que el EA
lee en la carpeta común de MT5."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from core.graph.migrar import GrafoInvalido, cargar_fichero
from core.vivo import alertas, interruptor, sesion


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
        try:
            grafo = cargar_fichero(fichero_de_version(pet.estrategia, pet.numero))
        except GrafoInvalido as e:
            raise HTTPException(422, f"la versión no valida con las reglas de hoy: {e}") from e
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

    @app.get("/api/vivo/vigilancias")
    def vigilancias() -> list[dict[str, Any]]:
        """Los EAs de la demo con su último watchdog (`forja vigilar`), su deriva y su
        interruptor."""
        out = []
        for ruta in sorted((raiz / "resultados").glob("vigilancia-*/vigilancia.json")):
            try:
                d = json.loads(ruta.read_text(encoding="utf-8"))
            except OSError, json.JSONDecodeError:
                continue
            ea_id = d.get("ea_id") or d.get("estrategia")
            out.append({
                "ea_id": ea_id, "simbolo": d.get("simbolo"), "desde": d.get("desde"),
                "hasta": d.get("hasta"), "alerta": d.get("alerta"), "color": d.get("color"),
                "propuesta": d.get("propuesta"), "deriva": d.get("deriva"),
                "coincidencia": (d.get("resultado") or {}).get("pct_coincidencia"),
                "netos_reales": d.get("netos_reales", []), "avisos": d.get("avisos", []),
                "parado": _parado(str(ea_id)),
                "carpeta": ruta.parent.relative_to(raiz).as_posix(),
            })  # fmt: skip
        return out

    def _parado(ea_id: str) -> bool | None:
        try:
            return interruptor.ea_parado(interruptor.carpeta_comun(), ea_id)
        except OSError, ValueError, RuntimeError, KeyError:
            return None  # sin terminal de MT5 en este equipo

    @app.post("/api/vivo/ea/{ea_id}/parar")
    def parar_ea(ea_id: str) -> dict[str, Any]:
        """El interruptor del EA: deja el fichero de parada en la carpeta común de MT5."""
        try:
            interruptor.parar_ea(interruptor.carpeta_comun(), ea_id)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
        except (OSError, RuntimeError, KeyError) as e:
            raise HTTPException(503, f"no se encuentra la carpeta común de MT5: {e}") from e
        texto = "Interruptor: orden de parar al EA (cierra lo suyo y no abre nada)."
        alertas.avisar(raiz, "aviso", f"vigilancia:{ea_id}", texto)
        return {"ea_id": ea_id, "parado": True}

    @app.post("/api/vivo/ea/{ea_id}/reanudar")
    def reanudar_ea(ea_id: str) -> dict[str, Any]:
        try:
            interruptor.reanudar_ea(interruptor.carpeta_comun(), ea_id)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
        except (OSError, RuntimeError, KeyError) as e:
            raise HTTPException(503, f"no se encuentra la carpeta común de MT5: {e}") from e
        alertas.avisar(raiz, "info", f"vigilancia:{ea_id}", "Interruptor retirado: el EA vuelve "
                       "a operar.", fuera=False)  # fmt: skip
        return {"ea_id": ea_id, "parado": False}

    @app.get("/api/vivo/alertas")
    def ver_alertas(maximo: int = 200) -> list[dict[str, Any]]:
        return alertas.leer(raiz, max(1, min(maximo, alertas.MAX_LEIDAS)))
