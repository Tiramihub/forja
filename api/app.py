"""API de Forja sobre el núcleo (plan de la Fase 4, §2).

Solo escucha en 127.0.0.1 (§14). Sirve lo que calcula `core/` y pone en la cola los trabajos, que
son los comandos del CLI: no repite ninguna regla. No guarda ni sirve credenciales.
"""

import asyncio
import json
import math
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import numpy as np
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
from core.flujos.backtest import ErrorBacktest, a_ns, elegir_dataset
from core.flujos.vista import mercado_para_lienzo
from core.graph.catalogo import CATALOGO
from core.graph.esquema import Grafo
from core.graph.hash import hash_familia
from core.graph.migrar import GrafoInvalido, cargar, cargar_fichero, migrar
from core.graph.salud import estilo, riesgo, salud
from core.graph.tipos import TipoPuerto, compatible
from core.graph.validar import error_de_esquema
from core.proyectos import ErrorProyectos, Proyectos, copia_de_seguridad, diferencia
from core.trials.manifiesto import Manifiesto
from core.trials.registro import AVISO_HOLDOUT_GASTADO, Registro
from core.validate.contexto import MAX_MERCADOS
from workers.cola import ESTADOS_FINALES, Cola, ErrorPeticion, Tarea
from workers.tareas import TAREAS, analizar, opciones_de

WEB = Path(__file__).resolve().parents[1] / "web" / "dist"
# Filas de un Parquet que se sirven de una vez (las operaciones de un backtest caben de sobra).
MAX_FILAS = 200_000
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


class VersionGuardada(BaseModel):
    estrategia: int
    numero: int


class NuevoTrabajo(BaseModel):
    tipo: str
    opciones: dict[str, Any] = Field(default_factory=dict)
    # Lanzar sobre una versión guardada: su grafo se escribe en el almacén y es la estrategia.
    version: VersionGuardada | None = None


class Repetir(BaseModel):
    carpeta: str  # relativa al almacén


def _finitos(x: Any) -> Any:
    """JSON no tiene infinito ni NaN: salen como null (p. ej. la distancia a un objetivo que no
    hay)."""
    if isinstance(x, float):
        return x if math.isfinite(x) else None
    if isinstance(x, dict):
        return {k: _finitos(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_finitos(v) for v in x]
    return x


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
        return mercado_hasta_corte(pet.simbolo, pet.tf or grafo.timeframe, pet.dataset)

    def mercado_hasta_corte(simbolo: str, tf: str, dataset: str | None) -> tuple[Any, int]:
        """El mercado hasta el corte del holdout, en caché por dataset (MAX_MERCADOS)."""
        almacen = Almacen(raiz)
        simbolo = simbolo.upper()
        ds = elegir_dataset(almacen, simbolo, dataset)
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

    def fichero_de_version(v: VersionGuardada) -> Path:
        """El grafo de una versión, escrito una vez en el almacén. Las versiones no cambian, así
        que el fichero tampoco: el manifiesto del resultado lleva su hash."""
        ruta = raiz / "estrategias" / f"e{v.estrategia}" / f"v{v.numero}.json"
        if not ruta.is_file():
            try:
                with proyectos() as pr:
                    g = pr.grafo(v.estrategia, v.numero)
            except ErrorProyectos as e:
                raise HTTPException(404, str(e)) from e
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text(g.model_dump_json(indent=2, exclude_none=True) + "\n", "utf-8")
        return ruta

    def encolar(tipo: str, opciones: dict[str, Any]) -> dict[str, Any]:
        if tipo not in tareas:
            raise HTTPException(422, f"tipo de trabajo desconocido: {tipo}")
        try:
            if tipo in TAREAS:  # los comandos del CLI se comprueban antes de encolarlos
                analizar(tipo, opciones)
            id_ = cola().enviar(tipo, opciones)
        except ErrorPeticion as e:
            raise HTTPException(422, str(e)) from e
        t = cola().trabajo(id_)
        assert t is not None
        return t

    @app.post("/api/trabajos", status_code=202)
    def nuevo_trabajo(cuerpo: NuevoTrabajo) -> dict[str, Any]:
        opciones = dict(cuerpo.opciones)
        if cuerpo.version is not None:
            opciones["estrategia"] = str(fichero_de_version(cuerpo.version))
        if cuerpo.tipo == "examen" and isinstance(opciones.get("validacion"), str):
            # La web da la ruta relativa al almacén; el comando la lee desde donde se ejecute.
            opciones["validacion"] = str(ruta_resultado(opciones["validacion"]))
        return encolar(cuerpo.tipo, opciones)

    @app.get("/api/trabajos")
    def lista_trabajos(limite: int = 50, estrategia: int | None = None) -> list[dict[str, Any]]:
        """Los últimos trabajos; con `estrategia`, solo los lanzados sobre sus versiones."""
        lista = cola().trabajos(limite if estrategia is None else max(limite, 500))
        if estrategia is not None:
            marca = f"estrategias{os.sep}e{estrategia}{os.sep}"
            lista = [t for t in lista if marca in str(t["opciones"].get("estrategia", ""))]
        return lista[:limite]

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

    # --- resultados: los ficheros que deja cada comando ---------------------------------

    def ruta_resultado(ruta: str) -> Path:
        """Una ruta dentro de `resultados/` del almacén, y nada fuera de ahí."""
        base = (raiz / "resultados").resolve()
        destino = (raiz / ruta).resolve()
        if not destino.is_relative_to(base):
            raise HTTPException(404, "solo se leen ficheros de resultados/")
        if not destino.exists():
            raise HTTPException(404, f"no existe {ruta}")
        return destino

    @app.get("/api/resultados/carpeta")
    def carpeta_resultado(ruta: str) -> dict[str, Any]:
        """Los ficheros de un resultado y su manifiesto, si lo tiene."""
        carpeta = ruta_resultado(ruta)
        if not carpeta.is_dir():
            raise HTTPException(422, f"{ruta} no es una carpeta")
        ficheros = [
            {"nombre": f.name, "bytes": f.stat().st_size}
            for f in sorted(carpeta.iterdir())
            if f.is_file()
        ]
        manifiesto = None
        if (carpeta / "manifest.json").is_file():
            m = Manifiesto.leer(carpeta / "manifest.json")
            manifiesto = {**m.model_dump(mode="json"), "argumentos": m.argumentos()}
        return {
            "carpeta": ruta,
            "ficheros": ficheros,
            "manifiesto": manifiesto,
            "pruebas_familia": pruebas_familia(carpeta, manifiesto),
        }

    def pruebas_familia(carpeta: Path, manifiesto: dict[str, Any] | None) -> int | None:
        """Las pruebas de selección que lleva la familia del resultado (principio 9): la N."""
        with Registro(raiz / "forja.sqlite") as reg:
            familia = None
            prueba = (manifiesto or {}).get("prueba_id")
            if isinstance(prueba, int):
                try:
                    familia = reg.obtener(prueba).hash_familia
                except KeyError:  # el registro no es el de este resultado
                    return None
            elif (carpeta / "estrategia.json").is_file():
                try:
                    familia = hash_familia(cargar_fichero(carpeta / "estrategia.json"))
                except GrafoInvalido:
                    return None
            return None if familia is None else reg.contar(familia)

    @app.get("/api/resultados/fichero", response_model=None)
    def fichero_resultado(ruta: str) -> Any:
        """JSON tal cual; Parquet como columnas y filas; el resto (HTML, MQL), el fichero."""
        f = ruta_resultado(ruta)
        if not f.is_file():
            raise HTTPException(422, f"{ruta} no es un fichero")
        if f.suffix == ".json":
            return _finitos(json.loads(f.read_text(encoding="utf-8")))
        if f.suffix == ".parquet":
            import pyarrow.parquet as pq

            tabla = pq.read_table(f)
            filas = tabla.slice(0, MAX_FILAS).to_pylist()
            return {
                "columnas": tabla.column_names,
                "filas": _finitos(filas),
                "total": tabla.num_rows,
                "recortado": tabla.num_rows > MAX_FILAS,
            }
        return FileResponse(f)

    @app.get("/api/resultados/velas")
    def velas_resultado(
        ruta: str,
        tf: str | None = None,
        desde: int | None = None,
        hasta: int | None = None,
        maximo: int = 5000,
    ) -> dict[str, Any]:
        """Las velas del dataset y del tramo de un resultado, para dibujar encima sus
        operaciones. Como el lienzo, nunca pasan del corte del holdout (ADR-0037). `desde` y
        `hasta` (ns UTC) acotan la ventana; salen como mucho `maximo` barras desde `desde`."""
        carpeta = ruta_resultado(ruta)
        if not (carpeta / "manifest.json").is_file():
            raise HTTPException(422, "ese resultado no tiene manifiesto")
        m = Manifiesto.leer(carpeta / "manifest.json")
        if tf is None:
            try:
                tf = opciones_de(m.argumentos())[1].get("tf")
            except ErrorPeticion:
                tf = None
        if tf is None:
            try:
                tf = cargar_fichero(Path(m.estrategia.ruta)).timeframe
            except (OSError, GrafoInvalido) as e:
                raise HTTPException(422, "di el timeframe con tf") from e
        try:
            mercado, corte = mercado_hasta_corte(m.dataset.simbolo, tf, m.dataset.dataset_id)
        except (ErrorBacktest, ErrorMercado) as e:
            raise HTTPException(422, str(e)) from e
        b = mercado.barra
        ini = max(a_ns(m.dataset.desde), desde or 0)
        fin = min(a_ns(m.dataset.hasta), hasta if hasta is not None else corte, corte - 1)
        idx = np.flatnonzero((b.ts >= ini) & (b.ts <= fin))
        tope = max(1, min(maximo, 50_000))
        sel = idx[:tope]
        return {
            "tf": tf,
            "ts": b.ts[sel].tolist(),
            "o": b.o[sel].tolist(),
            "h": b.h[sel].tolist(),
            "l": b.lo[sel].tolist(),
            "c": b.c[sel].tolist(),
            "recortado": len(idx) > tope,
            "corte_holdout": ts_a_iso(corte),
        }

    @app.get("/api/resultados/examen")
    def estado_examen(ruta: str) -> dict[str, Any]:
        """Lo que hay que ver antes de abrir el holdout: cuántas veces se ha abierto ya el del
        activo de esta validación (en todas las estrategias) y si esta ya se examinó. Solo lee."""
        carpeta = ruta_resultado(ruta)
        if not (carpeta / "informe.json").is_file():
            raise HTTPException(422, f"{ruta} no es una carpeta de validación")
        simbolo = json.loads((carpeta / "informe.json").read_text(encoding="utf-8"))["simbolo"]
        with Registro(raiz / "forja.sqlite") as reg:
            aperturas = reg.aperturas(simbolo)
            lista = reg.aperturas_de(simbolo)
        return {
            "simbolo": simbolo,
            "aperturas": aperturas,
            "lista": lista,
            "gastado": aperturas >= AVISO_HOLDOUT_GASTADO,
            "minimo_gastado": AVISO_HOLDOUT_GASTADO,
            "examinado": (carpeta / "examen.json").is_file(),
        }

    @app.post("/api/resultados/repetir", status_code=202)
    def repetir(cuerpo: Repetir) -> dict[str, Any]:
        """Vuelve a lanzar el comando exacto del manifiesto. La repetición exacta de una prueba no
        suma a la N (ADR-0015): eso lo decide el registro, igual que desde el CLI."""
        carpeta = ruta_resultado(cuerpo.carpeta)
        if not (carpeta / "manifest.json").is_file():
            raise HTTPException(422, "ese resultado no tiene manifiesto")
        try:
            tipo, opciones = opciones_de(Manifiesto.leer(carpeta / "manifest.json").argumentos())
        except ErrorPeticion as e:
            raise HTTPException(422, str(e)) from e
        return encolar(tipo, opciones)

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
