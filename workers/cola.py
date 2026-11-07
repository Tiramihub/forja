"""Cola local de trabajos (ADR-0035; plan de la Fase 4, §2).

- Los trabajos se guardan en SQLite: tipo, opciones, estado, avance, resultado y error. Si la API
  se reinicia, los que estaban en cola o corriendo quedan como «interrumpido».
- Corren en procesos aparte. Los pesados (optimizar, validar...) de uno en uno, porque ya
  reparten su propio paralelismo; los ligeros (un backtest), en paralelo.
- El proceso hijo escribe su avance en la base, y la API lo lee de ahí: no hay estado compartido
  en memoria.
- Cancelar un trabajo en cola lo quita; uno que corre se para en su siguiente aviso de progreso.
"""

import importlib
import json
import os
import sqlite3
import traceback
import uuid
from collections.abc import Callable, Mapping
from concurrent.futures import Future, ProcessPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Any

from core.progreso import Avance, Progreso

ESTADOS_FINALES = frozenset({"hecho", "fallido", "cancelado", "interrumpido"})

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS trabajo (
  id TEXT PRIMARY KEY,
  tipo TEXT NOT NULL,
  opciones TEXT NOT NULL,
  estado TEXT NOT NULL,
  creado TEXT NOT NULL,
  empezado TEXT,
  terminado TEXT,
  avance TEXT,
  resultado TEXT,
  error TEXT
);
CREATE INDEX IF NOT EXISTS trabajo_creado ON trabajo(creado);
"""


@dataclass(frozen=True)
class Tarea:
    funcion: str  # "modulo:nombre": (opciones, progreso) -> dict con el resultado
    pesada: bool
    # Las descargas van por su carril, de una en una: tardan horas esperando a la red y no deben
    # tapar ni a los pesados ni a los ligeros.
    descarga: bool = False


class Cancelado(Exception):
    pass


class ErrorPeticion(ValueError):
    """La petición no vale: el trabajo no llega a la cola."""


def _ahora() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def _conectar(ruta: Path) -> sqlite3.Connection:
    con = sqlite3.connect(ruta, timeout=30)
    con.execute("PRAGMA journal_mode = WAL")
    return con


def _fila(f: tuple[Any, ...]) -> dict[str, Any]:
    claves = ("id", "tipo", "opciones", "estado", "creado", "empezado", "terminado", "avance",
              "resultado", "error")  # fmt: skip
    d = dict(zip(claves, f, strict=True))
    for k in ("opciones", "avance", "resultado"):
        d[k] = json.loads(d[k]) if d[k] is not None else None
    return d


def resolver(funcion: str) -> Callable[..., Any]:
    modulo, nombre = funcion.split(":")
    f: Callable[..., Any] = getattr(importlib.import_module(modulo), nombre)
    return f


def _ejecutar(funcion: str, id_: str, ruta_db: Path, entorno: dict[str, str], cwd: str) -> None:
    """Lo que corre en el proceso hijo: el trabajo, con su avance y su resultado en la base."""
    os.environ.update(entorno)
    os.chdir(cwd)
    con = _conectar(ruta_db)
    try:
        estado = con.execute("SELECT estado FROM trabajo WHERE id = ?", (id_,)).fetchone()
        if estado is not None and estado[0] == "cancelando":  # se canceló antes de empezar
            _terminar(con, id_, "cancelado", None, None)
        if estado is None or estado[0] != "en_cola":
            return
        opciones = json.loads(
            con.execute("SELECT opciones FROM trabajo WHERE id = ?", (id_,)).fetchone()[0]
        )
        with con:
            con.execute(
                "UPDATE trabajo SET estado = 'corriendo', empezado = ? WHERE id = ?",
                (_ahora(), id_),
            )

        def progreso(a: Avance) -> None:
            fila = con.execute("SELECT estado FROM trabajo WHERE id = ?", (id_,)).fetchone()
            if fila is not None and fila[0] == "cancelando":
                raise Cancelado
            avance = {"etapa": a.etapa, "paso": a.paso, "pasos": a.pasos, "detalle": a.detalle,
                      "fraccion": a.fraccion}  # fmt: skip
            with con:
                con.execute("UPDATE trabajo SET avance = ? WHERE id = ?", (json.dumps(avance), id_))

        try:
            resultado = resolver(funcion)(opciones, progreso)
        except Cancelado:
            _terminar(con, id_, "cancelado", None, None)
        except Exception as e:
            _terminar(
                con, id_, "fallido", None, f"{type(e).__name__}: {e}\n{traceback.format_exc()}"
            )
        else:
            _terminar(con, id_, "hecho", resultado, None)
    finally:
        con.close()


def _terminar(
    con: sqlite3.Connection, id_: str, estado: str, resultado: Any, error: str | None
) -> None:
    with con:
        con.execute(
            "UPDATE trabajo SET estado = ?, terminado = ?, resultado = ?, error = ? WHERE id = ?",
            (estado, _ahora(), None if resultado is None else json.dumps(resultado), error, id_),
        )


class Cola:
    def __init__(
        self,
        ruta_db: Path,
        tareas: Mapping[str, Tarea],
        *,
        entorno: dict[str, str] | None = None,
        ligeros: int = 2,
    ) -> None:
        ruta_db.parent.mkdir(parents=True, exist_ok=True)
        self.ruta_db = ruta_db
        self.tareas = dict(tareas)
        self.entorno = entorno or {}
        self._ligeros_n = ligeros
        self._pesados: ProcessPoolExecutor | None = None
        self._ligeros: ProcessPoolExecutor | None = None
        self._descargas: ProcessPoolExecutor | None = None
        self._futuros: dict[str, Future[None]] = {}
        con = _conectar(ruta_db)
        con.executescript(_ESQUEMA)
        con.close()

    def arrancar(self) -> int:
        """Marca como interrumpidos los trabajos que quedaron a medias. Devuelve cuántos."""
        con = _conectar(self.ruta_db)
        try:
            with con:
                cur = con.execute(
                    "UPDATE trabajo SET estado = 'interrumpido', terminado = ? "
                    "WHERE estado IN ('en_cola', 'corriendo', 'cancelando')",
                    (_ahora(),),
                )
            return cur.rowcount
        finally:
            con.close()

    def parar(self) -> None:
        for ex in (self._pesados, self._ligeros, self._descargas):
            if ex is not None:
                ex.shutdown(wait=True, cancel_futures=True)
        self._pesados = self._ligeros = self._descargas = None

    def _ejecutor(self, pesada: bool, descarga: bool = False) -> ProcessPoolExecutor:
        if descarga:
            if self._descargas is None:
                self._descargas = ProcessPoolExecutor(max_workers=1)
            return self._descargas
        if pesada:
            if self._pesados is None:
                self._pesados = ProcessPoolExecutor(max_workers=1)
            return self._pesados
        if self._ligeros is None:
            self._ligeros = ProcessPoolExecutor(max_workers=self._ligeros_n)
        return self._ligeros

    def enviar(self, tipo: str, opciones: dict[str, Any]) -> str:
        tarea = self.tareas.get(tipo)
        if tarea is None:
            raise ErrorPeticion(f"tipo de trabajo desconocido: {tipo}")
        id_ = uuid.uuid4().hex
        con = _conectar(self.ruta_db)
        try:
            with con:
                con.execute(
                    "INSERT INTO trabajo (id, tipo, opciones, estado, creado) "
                    "VALUES (?, ?, ?, 'en_cola', ?)",
                    (id_, tipo, json.dumps(opciones), _ahora()),
                )
        finally:
            con.close()
        futuro = self._ejecutor(tarea.pesada, tarea.descarga).submit(
            _ejecutar, tarea.funcion, id_, self.ruta_db, self.entorno, os.getcwd()
        )
        self._futuros[id_] = futuro
        futuro.add_done_callback(partial(self._vigilar, id_))
        return id_

    def _vigilar(self, id_: str, futuro: Future[None]) -> None:
        """Si el proceso hijo murió sin cerrar su trabajo, lo cierra como fallido."""
        self._futuros.pop(id_, None)
        error = None if futuro.cancelled() else futuro.exception()
        t = self.trabajo(id_)
        if t is None or t["estado"] in ESTADOS_FINALES:
            return
        con = _conectar(self.ruta_db)
        try:
            estado = "cancelado" if futuro.cancelled() else "fallido"
            _terminar(con, id_, estado, None, None if error is None else repr(error))
        finally:
            con.close()

    def trabajo(self, id_: str) -> dict[str, Any] | None:
        con = _conectar(self.ruta_db)
        try:
            f = con.execute("SELECT * FROM trabajo WHERE id = ?", (id_,)).fetchone()
        finally:
            con.close()
        return None if f is None else _fila(f)

    def trabajos(self, limite: int = 50) -> list[dict[str, Any]]:
        con = _conectar(self.ruta_db)
        try:
            filas = con.execute(
                "SELECT * FROM trabajo ORDER BY creado DESC LIMIT ?", (limite,)
            ).fetchall()
        finally:
            con.close()
        return [_fila(f) for f in filas]

    def cancelar(self, id_: str) -> bool:
        """True si se canceló o se pidió parar; False si ya había terminado."""
        t = self.trabajo(id_)
        if t is None or t["estado"] in ESTADOS_FINALES:
            return False
        futuro = self._futuros.get(id_)
        con = _conectar(self.ruta_db)
        try:
            if t["estado"] == "en_cola" and futuro is not None and futuro.cancel():
                _terminar(con, id_, "cancelado", None, None)
            else:
                with con:
                    con.execute(
                        "UPDATE trabajo SET estado = 'cancelando' "
                        "WHERE id = ? AND estado IN ('en_cola', 'corriendo')",
                        (id_,),
                    )
        finally:
            con.close()
        return True


def sin_progreso(_: Avance) -> None:
    """Para correr una tarea a mano, fuera de la cola."""


__all__ = [
    "ESTADOS_FINALES",
    "Cancelado",
    "Cola",
    "ErrorPeticion",
    "Progreso",
    "Tarea",
    "resolver",
    "sin_progreso",
]
