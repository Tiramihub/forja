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
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field, ValidationError

import core
from cli.config import raiz_almacen
from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo
from core.data.formato import ts_a_iso
from core.engine.compilar import ErrorCompilacion
from core.engine.flujo import flujo, vista_previa
from core.engine.mercado import ErrorMercado
from core.flujos.backtest import ErrorBacktest, elegir_dataset
from core.flujos.vista import mercado_para_lienzo
from core.graph.catalogo import CATALOGO
from core.graph.esquema import Grafo
from core.graph.migrar import GrafoInvalido, cargar, migrar
from core.graph.salud import estilo, riesgo, salud
from core.graph.tipos import TipoPuerto, compatible
from core.graph.validar import error_de_esquema
from core.proyectos import ErrorProyectos, Proyectos, copia_de_seguridad, diferencia
from core.trials.registro import Registro
from core.validate.contexto import MAX_MERCADOS
from workers.cola import ESTADOS_FINALES, Cola, ErrorPeticion, Tarea
from workers.tareas import TAREAS, analizar

WEB = Path(__file__).resolve().parents[1] / "web" / "dist"
AVISO = "Simulación sobre datos pasados: Forja no promete rentabilidad."


class NuevoNombre(BaseModel):
    nombre: str = Field(min_length=1, max_length=200)


class NuevaVersion(BaseModel):
    grafo: dict[str, Any]
    comentario: str = ""


class PeticionLienzo(BaseModel):
    grafo: dict[str, Any]
    simbolo: str
    tf: str | None = None
    dataset: str | None = None
    ventana: int = Field(default=500, ge=10, le=20_000)


class PeticionSalud(BaseModel):
    grafo: dict[str, Any]
    operaciones: int | None = None
    duracion_mediana_min: float | None = None
    capital: float = 10_000.0


class NuevoTrabajo(BaseModel):
    tipo: str
    opciones: dict[str, Any] = Field(default_factory=dict)


def _errores(datos: dict[str, Any]) -> list[dict[str, Any]]:
    """Los errores del grafo, con la migración de versión de siempre (`cargar`)."""
    try:
        cargar(datos)
    except GrafoInvalido as e:
        return [{"codigo": x.codigo, "nodo": x.nodo, "mensaje": x.mensaje} for x in e.errores]
    return []


def crear_app(
    raiz: Path | None = None,
    tareas: dict[str, Tarea] | None = None,
    ligeros: int = 2,
    web: Path | None = WEB,
) -> FastAPI:
    """`raiz`: el almacén (por defecto, el del CLI). `tareas`: los tipos de trabajo. `web`: la
    interfaz compilada (`npm run build`), que se sirve en el mismo puerto si existe."""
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

    @app.get("/api/puertos")
    def puertos() -> dict[str, Any]:
        """Qué entrada admite cada salida: el lienzo no deja soltar un cable que G05 rechace."""
        return {
            "tipos": [t.value for t in TipoPuerto],
            "compatibles": {
                s.value: [e.value for e in TipoPuerto if compatible(salida=s, entrada=e)]
                for s in TipoPuerto
            },
        }

    @app.post("/api/grafos/validar")
    def validar_grafo(datos: dict[str, Any]) -> dict[str, Any]:
        errores = _errores(datos)
        return {"valido": not errores, "errores": errores}

    @app.post("/api/grafos/abrir")
    def abrir_grafo(datos: dict[str, Any]) -> dict[str, Any]:
        """El grafo migrado a la versión actual, para editarlo, con los errores de sus reglas.
        Sin grafo si ni siquiera tiene la estructura de uno."""
        try:
            g = Grafo.model_validate(migrar(datos))
        except GrafoInvalido as e:
            return {"grafo": None, "errores": [x.__dict__ for x in e.errores]}
        except ValidationError as e:
            return {"grafo": None, "errores": [error_de_esquema(e).__dict__]}
        return {"grafo": g.model_dump(mode="json", exclude_none=True), "errores": _errores(datos)}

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

    @app.get("/api/estrategias/{estrategia_id}")
    def leer_estrategia(estrategia_id: int) -> dict[str, Any]:
        with proyectos() as pr:
            e = pr.estrategia(estrategia_id)
        if e is None:
            raise HTTPException(404, "no existe esa estrategia")
        return e.__dict__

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

    @app.get("/api/datos/simbolos")
    def simbolos() -> list[dict[str, Any]]:
        """Los símbolos con datos en el almacén. Sin ficha no hay costes, así que no se simulan."""
        fichas = fichas_ejemplo()
        nombres = sorted({s for m in Almacen(raiz).listar() for s in m.simbolos})
        return [{"simbolo": s, "ficha": s in fichas} for s in nombres]

    # --- lienzo: vista previa, flujo y barra superior (ADR-0036 y ADR-0037) -------------

    mercados: dict[tuple[str, str, str], tuple[Any, int]] = {}

    def mercado_de(pet: PeticionLienzo, grafo: Grafo) -> tuple[Any, int]:
        """El mercado hasta el corte del holdout, en caché por dataset (MAX_MERCADOS)."""
        almacen = Almacen(raiz)
        simbolo = pet.simbolo.upper()
        tf = pet.tf or grafo.timeframe
        ds = elegir_dataset(almacen, simbolo, pet.dataset)
        clave = (ds.dataset_id, simbolo, tf)
        if clave not in mercados:
            with Registro(raiz / "forja.sqlite") as reg:
                mercados[clave] = mercado_para_lienzo(almacen, reg, simbolo, tf, ds.dataset_id)
            while len(mercados) > MAX_MERCADOS:
                mercados.pop(next(iter(mercados)))
        return mercados[clave]

    def grafo_valido(datos: dict[str, Any]) -> Grafo:
        errores = _errores(datos)
        if errores:
            raise HTTPException(422, {"errores": errores})
        return cargar(datos)

    def lienzo(pet: PeticionLienzo) -> tuple[Grafo, Any, int]:
        g = grafo_valido(pet.grafo)
        try:
            m, corte = mercado_de(pet, g)
        except (ErrorBacktest, ErrorMercado) as e:
            raise HTTPException(422, str(e)) from e
        return g, m, corte

    @app.post("/api/lienzo/vista-previa")
    def vista(pet: PeticionLienzo) -> dict[str, Any]:
        g, m, corte = lienzo(pet)
        try:
            v = vista_previa(g, m, ventana=pet.ventana)
        except ErrorCompilacion as e:
            raise HTTPException(422, str(e)) from e
        return {
            "ts": v.ts.tolist(), "o": v.o.tolist(), "h": v.h.tolist(), "l": v.lo.tolist(),
            "c": v.c.tolist(), "senales": v.senales, "entradas": v.entradas,
            "corte_holdout": ts_a_iso(corte), "aviso": "Solo señales: sin operaciones ni "
            "resultados (ADR-0036). Termina en el corte del holdout (ADR-0037).",
        }  # fmt: skip

    @app.post("/api/lienzo/flujo")
    def ver_flujo(pet: PeticionLienzo) -> dict[str, Any]:
        g, m, corte = lienzo(pet)
        try:
            f = flujo(g, m)
        except ErrorCompilacion as e:
            raise HTTPException(422, str(e)) from e
        return {
            "cables": [c.__dict__ for c in f.cables],
            "diagnostico": [d.__dict__ for d in f.diagnostico],
            "ordenes": [o.__dict__ for o in f.ordenes],
            "barras": int(m.barra.n),
            "corte_holdout": ts_a_iso(corte),
        }

    @app.post("/api/lienzo/salud")
    def ver_salud(pet: PeticionSalud) -> dict[str, Any]:
        try:  # aunque tenga errores de reglas: la salud es justo lo que los cuenta
            g = Grafo.model_validate(migrar(pet.grafo))
        except GrafoInvalido as e:
            raise HTTPException(422, {"errores": [x.__dict__ for x in e.errores]}) from e
        except ValidationError as e:
            raise HTTPException(422, {"errores": [error_de_esquema(e).__dict__]}) from e
        s = salud(g, operaciones=pet.operaciones, capital=pet.capital)
        r = riesgo(g, capital=pet.capital)
        return {
            "salud": {"pct": s.pct, "comprobaciones": s.comprobaciones,
                      "fallos": [f.__dict__ for f in s.fallos]},
            "riesgo": {"pct": r.pct, "por_orden": r.por_orden},
            "estilo": estilo(g, duracion_mediana_min=pet.duracion_mediana_min),
            "regimen": None,
            "regimen_aviso": "Sin clasificador: llega en la fase 5.",
        }  # fmt: skip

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

    # --- la interfaz compilada ------------------------------------------------------

    if web is not None and (web / "index.html").is_file():
        base = web.resolve()

        @app.get("/{ruta:path}", include_in_schema=False)
        def interfaz(ruta: str) -> FileResponse:
            """Los ficheros de `web/dist`; cualquier otra ruta es de la interfaz (React Router)."""
            if ruta == "api" or ruta.startswith("api/"):
                raise HTTPException(404, "no existe esa ruta de la API")
            fichero = (base / ruta).resolve()
            if ruta and fichero.is_file() and fichero.is_relative_to(base):
                return FileResponse(fichero)
            return FileResponse(base / "index.html")

    return app
