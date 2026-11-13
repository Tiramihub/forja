"""API de Forja sobre el núcleo (plan de la Fase 4, §2).

Solo escucha en 127.0.0.1 (§14). Sirve lo que calcula `core/` y pone en la cola los trabajos, que
son los comandos del CLI: no repite ninguna regla. No guarda ni sirve credenciales.
"""

import asyncio
import json
import math
import os
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Any, Literal

import numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response, StreamingResponse
from pydantic import BaseModel, Field, ValidationError

import core
from api import copiloto as rutas_copiloto
from api import replay as rutas_replay
from api import vivo as rutas_vivo
from cli.config import raiz_almacen
from core import ajustes as aj
from core.blueprint import PASOS_AVANZADO, PASOS_GUIADO, Blueprint, a_grafo, lista_de_control
from core.blueprint.plantillas import TIMEFRAME_DE, asistente, plantilla, plantillas, reporte
from core.data.almacen import Almacen
from core.data.descargar.fichas import cargar_costes
from core.data.ficha import fichas_ejemplo
from core.data.formato import ts_a_iso
from core.engine.compilar import ErrorCompilacion
from core.engine.flujo import flujo, vista_previa
from core.engine.mercado import ErrorMercado
from core.engine.motor import SLIPPAGE_VALOR
from core.flujos.backtest import ErrorBacktest, a_ns, elegir_dataset
from core.flujos.datos import (
    catalogo_almacen,
    detalle_simbolo,
    mercados_descarga,
    ultimas_descargas,
)
from core.flujos.paridad import solapa_holdout
from core.flujos.quantlab import recrear as recrear_quantlab
from core.flujos.vista import mercado_para_lienzo
from core.graph.catalogo import CATALOGO
from core.graph.esquema import Grafo
from core.graph.hash import hash_familia, hash_logica
from core.graph.huella import compatibilidad_regimen, huella
from core.graph.migrar import GrafoInvalido, cargar, cargar_fichero, migrar
from core.graph.salud import estilo, riesgo, salud
from core.graph.tipos import TipoPuerto, compatible
from core.graph.validar import error_de_esquema
from core.metrics.hurst import hurst_de_cierres, perfil_hurst
from core.proyectos import ErrorProyectos, Proyectos, copia_de_seguridad, diferencia
from core.proyectos.paquete import (
    IMPORTADO,
    Enlace,
    exportar,
    hash_origen,
    importar,
    indice_resultados,
    resumen,
)
from core.quantlab.herramientas import puertos_de_senal
from core.regime.analizador import analizar as analizar_regimen
from core.regime.clasificador import ESTADOS as ESTADOS_REGIMEN
from core.regime.clasificador import clasificar as clasificar_regimen
from core.trials.manifiesto import Manifiesto
from core.trials.registro import AVISO_HOLDOUT_GASTADO, Registro
from core.validate.contexto import MAX_MERCADOS
from workers.cola import ESTADOS_FINALES, Cola, ErrorPeticion, Tarea
from workers.cola_redis import ColaRedis, desde_entorno
from workers.tareas import TAREAS, analizar, opciones_de

WEB = Path(__file__).resolve().parents[1] / "web" / "dist"
# Filas de un Parquet que se sirven de una vez (las operaciones de un backtest caben de sobra).
MAX_FILAS = 200_000
AVISO = "Resultados sobre datos pasados."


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
    simbolo: str | None = None  # para el régimen del activo
    operaciones: int | None = None
    duracion_mediana_min: float | None = None
    capital: float = 10_000.0


class PeticionHuella(BaseModel):
    grafo: dict[str, Any]
    simbolo: str | None = None
    tf: str | None = None


class UsarPlantilla(BaseModel):
    proyecto: int
    nombre: str | None = Field(default=None, max_length=200)


class PeticionAsistente(BaseModel):
    estilo: Literal["scalping", "intradia", "swing"]
    simbolo: str = Field(min_length=1, max_length=32)
    riesgo: Literal["bajo", "medio", "alto"]


class GuardarBlueprint(BaseModel):
    proyecto: int
    blueprint: dict[str, Any]


class VersionGuardada(BaseModel):
    estrategia: int
    numero: int


class PeticionPuertos(BaseModel):
    grafo: dict[str, Any]


class PeticionCampana(BaseModel):
    carpeta: str  # resultados/campana-…
    id: str  # la hipótesis (su estrategia está en estrategias/<id>.json)


class PeticionRecrear(BaseModel):
    grafo: dict[str, Any]
    puerto: str
    direccion: Literal["largo", "corto"] = "largo"
    salidas: dict[str, float] | None = None
    # Si viene, la estrategia recreada se guarda como una nueva del mismo proyecto.
    estrategia_origen: int | None = None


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
    copiloto: Callable[[], Any] | None = None,
) -> FastAPI:
    """`raiz`: el almacén (por defecto, el del CLI). `tareas`: los tipos de trabajo. `web`: la
    interfaz compilada (`npm run build`), que se sirve en el mismo puerto si existe."""
    raiz = raiz or raiz_almacen()
    tareas = TAREAS if tareas is None else tareas
    # El entorno del proceso de la API, tal como arrancó: si trae FORJA_MT5, manda sobre ajustes.
    entorno_inicial = dict(os.environ)

    def entorno() -> dict[str, str]:
        """El de cada trabajo: el almacén y la ruta de MT5 de los ajustes. Va siempre entera,
        para que un proceso de la cola que se reutiliza no se quede con la de antes."""
        try:
            mt5, _ = aj.ruta_mt5(raiz, entorno_inicial)
        except aj.ErrorAjustes:
            mt5, _ = aj.ruta_mt5(None, entorno_inicial)
        return {"FORJA_DATA_STORE": str(raiz), aj.VARIABLE_MT5: str(mt5)}

    @asynccontextmanager
    async def vida(app: FastAPI) -> AsyncIterator[None]:
        for base in ("proyectos.sqlite", "forja.sqlite"):
            copia_de_seguridad(raiz / base, raiz / "copias", guardar=10)
        cola: Cola | ColaRedis = Cola(raiz / "trabajos.sqlite", tareas, entorno=entorno(),
                                      ligeros=ligeros)  # fmt: skip
        # Con FORJA_REDIS_URL, los trabajos largos van a los workers remotos (fase 7, §6); los
        # de MT5 siguen en la cola local, en el PC (ADR-0009).
        remota = desde_entorno(tareas, raiz, local=cola, entorno=entorno())
        if remota is not None:
            cola = remota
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

    def cola() -> Cola | ColaRedis:
        c: Cola | ColaRedis = app.state.cola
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

    cortes: dict[str, str] = {}

    def corte_de(simbolo: str) -> str | None:
        """El corte del holdout del activo, en caché: una vez fijado no cambia, y la salud se
        pide en cada edición del lienzo (revisión del cierre de la 6b)."""
        clave = simbolo.upper()
        if clave not in cortes:
            with Registro(raiz / "forja.sqlite") as reg:
                c = reg.corte(clave)
            if c is None:
                return None  # sin fijar todavía: se vuelve a mirar la próxima vez
            cortes[clave] = c
        return cortes[clave]

    @app.post("/api/lienzo/salud")
    def ver_salud(pet: PeticionSalud) -> dict[str, Any]:
        try:  # aunque tenga errores de reglas: la salud es justo lo que los cuenta
            g = Grafo.model_validate(migrar(pet.grafo))
        except GrafoInvalido as e:
            raise HTTPException(422, {"errores": [x.__dict__ for x in e.errores]}) from e
        except ValidationError as e:
            raise HTTPException(422, {"errores": [error_de_esquema(e).__dict__]}) from e
        rg = regimen_de(pet.simbolo, g.timeframe) if pet.simbolo else None
        corte = corte_de(pet.simbolo) if pet.simbolo else None
        s = salud(g, operaciones=pet.operaciones, capital=pet.capital, simbolo=pet.simbolo,
                  corte=corte)  # fmt: skip
        r = riesgo(g, capital=pet.capital)
        # La N de la familia del grafo (principio 9): lo que ya se ha probado con esta estructura.
        # El hash sale del grafo normalizado (`cargar`); con errores de reglas no hay N.
        pruebas = None
        try:
            normal = cargar(pet.grafo)
        except GrafoInvalido:
            normal = None
        if normal is not None:
            with Registro(raiz / "forja.sqlite") as reg:
                pruebas = reg.contar(hash_familia(normal))
        return {
            "pruebas": pruebas,
            "salud": {"pct": s.pct, "comprobaciones": s.comprobaciones,
                      "fallos": [f.__dict__ for f in s.fallos]},
            "riesgo": {"pct": r.pct, "por_orden": r.por_orden},
            "estilo": estilo(g, duracion_mediana_min=pet.duracion_mediana_min),
            "regimen": None if rg is None else rg["estado"],
            "regimen_aviso": (
                "Sin datos del activo para clasificar."
                if rg is None
                else f"Régimen de {rg['simbolo']} en {rg['tf']} en la última barra antes del "
                "corte del holdout (core/regime): lo posterior no se mira (ADR-0037)."
            ),
        }  # fmt: skip

    # --- huella, biblioteca, asistente y Blueprint (paso 8) ---------------------------

    regimenes: dict[tuple[str, str], Any] = {}

    def regimen_de(simbolo: str, tf: str) -> dict[str, Any] | None:
        """El clasificador sobre las barras anteriores al corte (ADR-0037), en caché: el estado de
        la última barra, los componentes y los cierres. None sin datos."""
        clave = (simbolo.upper(), tf)
        if clave not in regimenes:
            try:
                m, _ = mercado_hasta_corte(simbolo, tf, None)
            except ErrorBacktest, ErrorMercado, ValueError, FileNotFoundError:
                regimenes[clave] = None
            else:
                b = m.barra
                comp = clasificar_regimen(b.h, b.lo, b.c)
                ultimo = int(comp.estado[-1]) if len(comp.estado) else -1
                regimenes[clave] = {
                    "simbolo": clave[0],
                    "tf": tf,
                    "estado": ESTADOS_REGIMEN[ultimo] if ultimo >= 0 else None,
                    "comp": comp,
                    "c": b.c,
                }
        r: dict[str, Any] | None = regimenes[clave]
        return r

    @app.get("/api/datos/simbolos/{simbolo}/regimen")
    def regimen_simbolo(simbolo: str, tf: str = "H1") -> dict[str, Any]:
        """El analizador de regímenes del activo, con las barras anteriores al corte. Solo
        describe: no suma a la N."""
        reg = regimen_de(simbolo, tf)
        if reg is None:
            raise HTTPException(404, f"no hay datos de {simbolo.upper()} en {tf}")
        datos: dict[str, Any] = _finitos(analizar_regimen(reg["c"], reg["comp"]))
        return {**datos, "simbolo": reg["simbolo"], "tf": tf, "estado_al_corte": reg["estado"]}

    hursts: dict[tuple[str, str], Any] = {}

    def hurst_de(simbolo: str, tf: str) -> Any:
        """El Hurst del activo con las barras anteriores al corte (ADR-0037), en caché; None si
        no hay datos del símbolo o no bastan."""
        clave = (simbolo.upper(), tf)
        if clave not in hursts:
            try:
                m, _ = mercado_hasta_corte(simbolo, tf, None)
                hursts[clave] = hurst_de_cierres(m.barra.c)
            except ErrorBacktest, ErrorMercado, ValueError, FileNotFoundError:
                hursts[clave] = None
        return hursts[clave]

    def huella_json(g: Grafo, simbolo: str | None, tf: str | None = None) -> dict[str, Any]:
        hu = huella(g, hurst_de(simbolo, tf or g.timeframe) if simbolo else None)
        return {**hu.__dict__, "simbolo": simbolo.upper() if simbolo else None}

    @app.post("/api/lienzo/huella")
    def ver_huella(pet: PeticionHuella) -> dict[str, Any]:
        """Perfil de la estrategia, Hurst del activo y compatibilidad. No es un backtest."""
        return huella_json(grafo_valido(pet.grafo), pet.simbolo, pet.tf)

    def resumen_reporte(id_: str) -> dict[str, Any] | None:
        r = reporte(id_)
        if r is None:
            return None
        series = r.get("series", {})
        return {s: (v or {}).get("veredicto") for s, v in series.items()}

    @app.get("/api/biblioteca")
    def biblioteca(simbolo: str | None = None) -> list[dict[str, Any]]:
        """Las plantillas, con su reporte sintético y, si se da un símbolo, su compatibilidad
        con el Hurst de ese activo en el timeframe de cada plantilla."""
        salida = []
        for p in plantillas():
            fila: dict[str, Any] = {
                "id": p.id,
                "nombre": p.nombre,
                "descripcion": p.descripcion,
                "origen": p.origen,
                "perfil": p.perfil,
                "timeframe": p.grafo.timeframe,
                "simbolo": p.grafo.simbolo_por_defecto,
                "estilo": estilo(p.grafo),
                "nodos": len(p.grafo.nodos),
                "reporte": resumen_reporte(p.id),
            }
            if simbolo:
                h = huella_json(p.grafo, simbolo)
                reg = regimen_de(simbolo, p.grafo.timeframe)
                estado_reg = None if reg is None else reg["estado"]
                fila |= {
                    "hurst": h["hurst"],
                    "compatibilidad": h["compatibilidad"],
                    "regimen": estado_reg,
                    "compat_regimen": compatibilidad_regimen(p.perfil, estado_reg),
                }
            salida.append(fila)
        return salida

    @app.get("/api/biblioteca/{id_}")
    def ver_plantilla(id_: str, simbolo: str | None = None) -> dict[str, Any]:
        try:
            p = plantilla(id_)
        except KeyError as e:
            raise HTTPException(404, str(e.args[0])) from e
        return {
            "id": p.id,
            "nombre": p.nombre,
            "descripcion": p.descripcion,
            "origen": p.origen,
            "grafo": p.grafo.model_dump(mode="json", exclude_none=True),
            "blueprint": None if p.blueprint is None else p.blueprint.model_dump(mode="json"),
            "reporte": reporte(p.id),
            "huella": huella_json(p.grafo, simbolo or p.grafo.simbolo_por_defecto),
        }

    def guardar_grafo_nuevo(
        proyecto_id: int, nombre: str, g: Grafo, comentario: str
    ) -> dict[str, Any]:
        try:
            with proyectos() as pr:
                e = pr.crear_estrategia(proyecto_id, nombre)
                v = pr.guardar(e.id, g, comentario)
        except ErrorProyectos as x:
            raise HTTPException(409, str(x)) from x
        return {"estrategia": e.__dict__, "version": v.__dict__}

    @app.post("/api/biblioteca/{id_}/usar", status_code=201)
    def usar_plantilla(id_: str, cuerpo: UsarPlantilla) -> dict[str, Any]:
        """Una estrategia nueva del proyecto con la plantilla como v1."""
        try:
            p = plantilla(id_)
        except KeyError as e:
            raise HTTPException(404, str(e.args[0])) from e
        return guardar_grafo_nuevo(cuerpo.proyecto, cuerpo.nombre or p.nombre, p.grafo,
                                   f"Desde la plantilla {p.nombre}")  # fmt: skip

    @app.post("/api/asistente")
    def asistente_inicio(pet: PeticionAsistente) -> dict[str, Any]:
        """Estilo, mercado y riesgo → una plantilla configurada. Con datos del activo, elige
        por su Hurst (sin el holdout)."""
        tf = TIMEFRAME_DE[pet.estilo]
        h = hurst_de(pet.simbolo, tf)
        prop = asistente(pet.estilo, pet.simbolo, pet.riesgo,
                         perfil_activo=None if h is None else perfil_hurst(h.h))  # fmt: skip
        return {
            "plantilla": prop.plantilla,
            "motivo": prop.motivo,
            "hurst": None if h is None else h.h,
            "blueprint": prop.blueprint.model_dump(mode="json"),
            "grafo": prop.grafo.model_dump(mode="json", exclude_none=True),
            "lista_de_control": [x.__dict__ for x in lista_de_control(prop.grafo)],
        }

    def grafo_de_blueprint(datos: dict[str, Any]) -> tuple[Blueprint, Grafo]:
        try:
            bp = Blueprint.model_validate(datos)
            return bp, a_grafo(bp)
        except ValidationError as e:
            campos = [
                {"campo": ".".join(str(x) for x in d["loc"]), "mensaje": d["msg"]}
                for d in e.errors()
            ]
            raise HTTPException(422, campos) from e
        except GrafoInvalido as e:
            raise HTTPException(422, {"errores": [x.__dict__ for x in e.errores]}) from e

    @app.post("/api/blueprint/grafo")
    def blueprint_grafo(datos: dict[str, Any]) -> dict[str, Any]:
        """El grafo del formulario y la lista de control del último paso. No guarda nada."""
        _, g = grafo_de_blueprint(datos)
        return {
            "grafo": g.model_dump(mode="json", exclude_none=True),
            "lista_de_control": [x.__dict__ for x in lista_de_control(g)],
            "pasos": {"guiado": list(PASOS_GUIADO), "avanzado": list(PASOS_AVANZADO)},
        }

    @app.post("/api/blueprint/guardar", status_code=201)
    def blueprint_guardar(cuerpo: GuardarBlueprint) -> dict[str, Any]:
        bp, g = grafo_de_blueprint(cuerpo.blueprint)
        return guardar_grafo_nuevo(cuerpo.proyecto, bp.nombre, g, f"Desde el Blueprint ({bp.modo})")

    # --- Quant Lab (plan de la fase 5, §4) -------------------------------------------
    # El estudio y la ingeniería inversa son trabajos (`quantlab`, `inversa`): pasan por el CLI
    # y por el registro. Aquí, lo que no mide nada: los puertos de señal y «Recrear como EA».

    @app.post("/api/quantlab/puertos")
    def quantlab_puertos(pet: PeticionPuertos) -> dict[str, Any]:
        try:
            g = cargar(pet.grafo)
        except GrafoInvalido as e:
            raise HTTPException(422, {"errores": [x.__dict__ for x in e.errores]}) from e
        return {"puertos": puertos_de_senal(g)}

    @app.post("/api/quantlab/recrear")
    def quantlab_recrear(pet: PeticionRecrear) -> dict[str, Any]:
        """La estrategia con la señal como entrada, para abrirla en el lienzo. Con
        `estrategia_origen`, la guarda como una estrategia nueva de su proyecto."""
        try:
            g = recrear_quantlab(cargar(pet.grafo), pet.puerto, pet.direccion, pet.salidas)
        except GrafoInvalido as e:
            raise HTTPException(422, {"errores": [x.__dict__ for x in e.errores]}) from e
        except (TypeError, ValueError) as e:
            raise HTTPException(422, str(e)) from e
        salida: dict[str, Any] = {"grafo": g.model_dump(mode="json", exclude_none=True)}
        if pet.estrategia_origen is not None:
            with proyectos() as pr:
                origen = pr.estrategia(pet.estrategia_origen)
            if origen is None:
                raise HTTPException(404, "no existe la estrategia de origen")
            salida |= guardar_grafo_nuevo(
                origen.proyecto_id,
                f"{origen.nombre} (EA del Quant Lab)",
                g,
                f"Recreada como EA desde {pet.puerto}",
            )
        return salida

    # --- campañas (plan de la fase 9) ------------------------------------------------

    @app.get("/api/campanas")
    def lista_campanas() -> list[dict[str, Any]]:
        """Las campañas del almacén (spot y binarias), de la más reciente a la más antigua, con
        su embudo."""
        out = []
        base = raiz / "resultados"
        ficheros = [*base.glob("campana-*/campana.json"), *base.glob("binarias-*/binarias.json")]
        for f in sorted(ficheros, key=lambda p: -p.stat().st_mtime):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except OSError, json.JSONDecodeError:
                continue
            out.append({
                "carpeta": f.parent.relative_to(raiz).as_posix(),
                "modo": d.get("modo", "spot"),
                "huella": d.get("huella", "")[:16],
                "activos": len(d.get("activos", [])),
                "tfs": d.get("tfs", []),
                "embudo": d.get("embudo", {}),
                "actualizada": ts_a_iso(int(f.stat().st_mtime * 10**9)),
            })  # fmt: skip
        return out

    @app.get("/api/binarias/seguimientos")
    def lista_seguimientos() -> list[dict[str, Any]]:
        """Los seguimientos hacia delante y los historiales del bróker (fase 11), del más
        reciente al más antiguo."""
        out = []
        base = raiz / "resultados"
        ficheros = [
            *base.glob("seguimiento-*/seguimiento.json"),
            *base.glob("broker-*/broker.json"),
        ]
        for f in sorted(ficheros, key=lambda p: -p.stat().st_mtime):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except OSError, json.JSONDecodeError:
                continue
            fila: dict[str, Any] = {
                "carpeta": f.parent.relative_to(raiz).as_posix(),
                "modo": d.get("modo", ""),
                "actualizada": ts_a_iso(int(f.stat().st_mtime * 10**9)),
            }
            if d.get("modo") == "seguimiento":
                fila |= {k: d.get(k) for k in ("simbolo", "tf", "vencimiento", "direccion",
                                               "congelado", "estado")}  # fmt: skip
            else:
                fila |= {"operaciones": d.get("operaciones"), "fichero": d.get("fichero"),
                         "acierto": d.get("acierto")}  # fmt: skip
            out.append(fila)
        return out

    @app.get("/api/fondeo")
    def lista_fondeo() -> list[dict[str, Any]]:
        """Los estudios de fondeo y las carteras para el challenge (fase 12), del más reciente
        al más antiguo."""
        out = []
        base = raiz / "resultados"
        ficheros = [*base.glob("fondeo-*/fondeo.json"), *base.glob("cartera-*/cartera.json")]
        for f in sorted(ficheros, key=lambda p: -p.stat().st_mtime):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except OSError, json.JSONDecodeError:
                continue
            fila: dict[str, Any] = {
                "carpeta": f.parent.relative_to(raiz).as_posix(),
                "modo": d.get("modo", ""),
                "perfil": (d.get("perfil") or {}).get("nombre"),
                "actualizada": ts_a_iso(int(f.stat().st_mtime * 10**9)),
            }
            if d.get("modo") == "fondeo":
                fila |= {"simbolo": d.get("simbolo"), "tf": d.get("tf"),
                         "apta": (d.get("criterio") or {}).get("apta")}  # fmt: skip
            else:
                fila |= {"carteras": len(d.get("carteras", [])), "aptas": d.get("aptas", 0)}
            out.append(fila)
        return out

    @app.post("/api/campanas/estrategia", status_code=201)
    def estrategia_de_campana(pet: PeticionCampana) -> dict[str, Any]:
        """La estrategia de una hipótesis, guardada como nueva en el proyecto «Campañas» (que se
        crea si no está), para abrirla en el lienzo."""
        carpeta = ruta_resultado(pet.carpeta)
        fichero = "binarias.json" if carpeta.name.startswith("binarias-") else "campana.json"
        if not (carpeta / fichero).is_file():
            raise HTTPException(404, "no es una campaña")
        datos = json.loads((carpeta / fichero).read_text(encoding="utf-8"))
        h = next((x for x in datos.get("hipotesis", []) if x.get("id") == pet.id), None)
        if h is None or not h.get("estrategia"):
            raise HTTPException(404, "esa hipótesis no tiene estrategia")
        try:
            g = cargar_fichero(ruta_resultado(f"{pet.carpeta}/{h['estrategia']}"))
        except GrafoInvalido as e:
            raise HTTPException(422, {"errores": [x.__dict__ for x in e.errores]}) from e
        lado = "largo" if h["direccion"] > 0 else "corto"
        nombre = f"{h['simbolo']} {h['tf']} · {h['patron']} ({lado})"
        if "vencimiento" in h:  # binaria
            nombre = f"{nombre} · binaria a {h['vencimiento']} barras"
        with proyectos() as pr:
            p = next((x for x in pr.proyectos() if x.nombre == "Campañas"), None)
            if p is None:
                p = pr.crear_proyecto("Campañas")
            ya = next((e for e in pr.estrategias(p.id) if e.nombre == nombre), None)
        if ya is not None:  # abrirla otra vez no la duplica
            return {"estrategia": ya.__dict__}
        return guardar_grafo_nuevo(p.id, nombre, g, f"Desde la campaña {datos['huella'][:16]}")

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
        if cuerpo.tipo == "descargar" and "descargar" in tareas:
            # El mercado tiene que estar en el catálogo antes de ocupar el carril de descargas.
            from cli.datos import mercados_de

            try:
                args = analizar("descargar", opciones)
                if args.todos:
                    raise ValueError("desde la interfaz se descarga un mercado cada vez")
                mercados_de(args)
            except ErrorPeticion as e:
                raise HTTPException(422, str(e)) from e
            except (KeyError, ValueError) as e:
                raise HTTPException(422, str(e.args[0]) if e.args else str(e)) from e
        if cuerpo.tipo == "paridad" and "paridad" in tareas:
            # Desde la interfaz, la paridad termina antes del corte: su pantalla enseña beneficio
            # (ADR-0037). El CLI la deja lanzar dentro, con su aviso.
            try:
                args = analizar("paridad", opciones)
                hasta = date.fromisoformat(args.hasta)
            except (ErrorPeticion, ValueError) as e:
                raise HTTPException(422, str(e)) from e
            simbolo = (args.data or "").upper()
            with Registro(raiz / "forja.sqlite") as reg:
                corte = solapa_holdout(reg, simbolo, hasta) if simbolo else None
            if corte is not None:
                raise HTTPException(
                    422,
                    f"La paridad entra en el holdout de {simbolo} (desde {corte}): desde la "
                    "interfaz debe terminar antes. Mirar el beneficio de ese tramo gasta el "
                    "holdout.",
                )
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
        versiones = []
        if manifiesto is not None:
            with proyectos() as pr:
                pares = pr.versiones_con_logica(hash_origen(carpeta, manifiesto))
            versiones = [
                {"estrategia": e.id, "numero": v.numero, "nombre": e.nombre,
                 "proyecto_id": e.proyecto_id}
                for e, v in pares
            ]  # fmt: skip
        return {
            "carpeta": ruta,
            "ficheros": ficheros,
            "manifiesto": manifiesto,
            "pruebas_familia": pruebas_familia(carpeta, manifiesto),
            # Las versiones con la lógica de la estrategia lanzada: el enlace sale de ahí.
            "versiones": versiones,
            # Copiado de otro almacén al importar un proyecto: su corte puede ser otro.
            "importado": (carpeta / IMPORTADO).is_file(),
        }

    def pruebas_familia(carpeta: Path, manifiesto: dict[str, Any] | None) -> int | None:
        """Las pruebas de selección que lleva la familia del resultado (principio 9): la N."""
        with Registro(raiz / "forja.sqlite") as reg:
            familia = None
            prueba = (manifiesto or {}).get("prueba_id")
            if isinstance(prueba, int):
                try:
                    p = reg.obtener(prueba)
                except KeyError:  # el registro no es el de este resultado
                    return None
                # Un resultado importado trae el id de otro registro: solo vale si es la misma
                # estrategia; si no, la N sería la de otra familia.
                propia = (manifiesto or {}).get("estrategia", {}).get("hash_logica")
                if propia is not None and p.hash_logica != propia:
                    return None
                familia = p.hash_familia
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
        if f.suffix in (".html", ".htm"):
            # Un reporte se abre aislado: sus scripts no pueden usar la API (un resultado puede
            # llegar de un ZIP importado).
            return FileResponse(
                f,
                headers={
                    # Sin allow-same-origin: sus scripts no pueden usar la API. allow-modals deja
                    # imprimirlo en PDF.
                    "Content-Security-Policy": "sandbox allow-scripts allow-popups allow-modals"
                },
            )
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
            gastado = reg.holdout_gastado(simbolo)
        return {
            "simbolo": simbolo,
            "aperturas": aperturas,
            "lista": lista,
            "gastado": gastado,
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
        m = Manifiesto.leer(carpeta / "manifest.json")
        try:
            tipo, opciones = opciones_de(m.argumentos())
        except ErrorPeticion as e:
            raise HTTPException(422, str(e)) from e
        if "estrategia" in opciones:
            h = hash_origen(carpeta, m.model_dump(mode="json"))
            opciones["estrategia"] = str(estrategia_de(Path(str(opciones["estrategia"])), h))
        return encolar(tipo, opciones)

    def estrategia_de(ruta: Path, h: str) -> Path:
        """La estrategia que se lanzó (su `hash_logica`): el fichero del manifiesto si sigue
        igual; si falta, una versión guardada con esa lógica. Repetir nunca corre otra
        estrategia con el mismo nombre (p. ej. un `e3/v1.json` de otro almacén tras importar)."""
        try:
            if ruta.is_file():
                if hash_logica(cargar_fichero(ruta)) == h:
                    return ruta
                raise HTTPException(422, f"{ruta} ya no es la estrategia de ese resultado")
        except OSError, GrafoInvalido:
            pass
        with proyectos() as pr:
            pares = pr.versiones_con_logica(h)
        if pares:
            e, v = pares[0]
            return fichero_de_version(VersionGuardada(estrategia=e.id, numero=v.numero))
        raise HTTPException(422, "no se encuentra la estrategia de ese resultado")

    # --- pantalla de datos (solo lee; el holdout se cuenta, no se enseña) ---------------

    @app.get("/api/datos/catalogo")
    def datos_catalogo() -> list[dict[str, Any]]:
        with Registro(raiz / "forja.sqlite") as reg:
            return catalogo_almacen(Almacen(raiz), reg)

    @app.get("/api/datos/simbolos/{simbolo}")
    def datos_simbolo(simbolo: str) -> dict[str, Any]:
        try:
            with Registro(raiz / "forja.sqlite") as reg:
                d = detalle_simbolo(Almacen(raiz), reg, simbolo)
        except KeyError as e:
            raise HTTPException(404, str(e.args[0])) from e
        limpio: dict[str, Any] = _finitos(d)
        return limpio

    @app.get("/api/datos/mercados")
    def datos_mercados() -> list[dict[str, Any]]:
        return mercados_descarga(Almacen(raiz))

    @app.get("/api/datos/descargas")
    def datos_descargas(limite: int = 50) -> list[dict[str, Any]]:
        return ultimas_descargas(raiz, max(1, min(limite, 500)))

    # --- pantalla de proyectos ------------------------------------------------------

    indice: dict[str, Any] = {"clave": None, "enlaces": []}

    def enlaces() -> list[Enlace]:
        """El índice de resultados, rehecho solo cuando cambia la carpeta (los resultados no
        cambian una vez escritos; uno nuevo cambia la fecha de la carpeta)."""
        res = raiz / "resultados"
        clave = (res.stat().st_mtime_ns, sum(1 for _ in res.iterdir())) if res.is_dir() else None
        if clave != indice["clave"]:
            indice["clave"], indice["enlaces"] = clave, indice_resultados(res)
        lista: list[Enlace] = indice["enlaces"]
        return lista

    def contar_pruebas(reg: Registro) -> Callable[[Grafo], int]:
        return lambda g: reg.contar(hash_familia(g))

    @app.get("/api/proyectos/resumen")
    def resumen_proyectos() -> list[dict[str, Any]]:
        """Cada estrategia con su estado de validación, sus pruebas (la N de la familia de su
        última versión) y su última actividad."""
        with proyectos() as pr, Registro(raiz / "forja.sqlite") as reg:
            return resumen(pr, enlaces(), raiz / "resultados", contar_pruebas(reg))

    @app.get("/api/proyectos/{proyecto_id}/zip")
    def exportar_proyecto(proyecto_id: int, resultados: bool = False) -> Response:
        try:
            with proyectos() as pr, Registro(raiz / "forja.sqlite") as reg:
                p = pr.proyecto(proyecto_id)
                datos = exportar(
                    pr,
                    proyecto_id,
                    raiz / "resultados",
                    con_resultados=resultados,
                    pruebas=contar_pruebas(reg),
                )
        except ErrorProyectos as e:
            raise HTTPException(404, str(e)) from e
        nombre = "".join(c if c.isalnum() or c in "-_" else "_" for c in (p.nombre if p else ""))
        fichero = f"forja-{nombre or 'proyecto'}.zip"
        return Response(
            datos,
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{fichero}"'},
        )

    @app.post("/api/proyectos/importar", status_code=201)
    async def importar_proyecto(peticion: Request, nombre: str | None = None) -> dict[str, Any]:
        """El cuerpo es el ZIP tal cual (`application/zip`)."""
        datos = await peticion.body()
        if not datos:
            raise HTTPException(422, "falta el ZIP en el cuerpo de la petición")

        def hacer() -> Any:
            with proyectos() as pr:
                return importar(pr, datos, raiz / "resultados", nombre=nombre or None)

        try:
            imp = await asyncio.to_thread(hacer)
        except ErrorProyectos as e:
            raise HTTPException(409 if "ya existe" in str(e) else 422, str(e)) from e
        return {
            "proyecto": imp.proyecto.__dict__,
            "estrategias": imp.estrategias,
            "versiones": imp.versiones,
            "resultados_copiados": imp.resultados_copiados,
            "resultados_existentes": imp.resultados_existentes,
            "pruebas_en_origen": imp.pruebas_en_origen,
            "aviso": "Las pruebas registradas no viajan: la N de estas estrategias es la de "
            "este almacén.",
        }

    # --- ajustes --------------------------------------------------------------------

    def estado_ajustes() -> dict[str, Any]:
        error = None
        try:
            a = aj.leer(raiz)
        except aj.ErrorAjustes as e:
            a, error = aj.Ajustes(), str(e)
        ruta, origen = aj.ruta_mt5(None if error else raiz, entorno_inicial)
        tabla = cargar_costes()
        return {
            "ajustes": a.model_dump(mode="json"),
            "error": error,
            "mt5": {"ruta": str(ruta), "origen": origen, **aj.estado_mt5(ruta)},
            "slippage_por_defecto": SLIPPAGE_VALOR,
            "costes_por_clase": {
                "estado": tabla.estado,
                "clases": {k: v.model_dump(mode="json") for k, v in tabla.clases.items()},
            },
        }

    @app.get("/api/ajustes")
    def leer_ajustes() -> dict[str, Any]:
        return estado_ajustes()

    @app.put("/api/ajustes")
    def guardar_ajustes(cuerpo: aj.Ajustes) -> dict[str, Any]:
        aj.guardar(raiz, cuerpo)
        cola().entorno = entorno()  # para los trabajos que se lancen desde ahora
        return estado_ajustes()

    # --- el Copilot (fase 6b; ADR-0049) ---------------------------------------------

    rutas_copiloto.registrar(app, raiz, copiloto)

    # --- el replay (fase 7a; plan de la fase 7, §4) ------------------------------------

    rutas_replay.registrar(app, raiz, mercado_hasta_corte, grafo_valido)

    # --- la operación (fase 7b; plan de la fase 7, §5) -----------------------------------

    rutas_vivo.registrar(
        app, raiz, encolar, lambda e, n: fichero_de_version(VersionGuardada(estrategia=e, numero=n))
    )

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
