"""Proyectos, estrategias y versiones (§13; plan de la Fase 4, §4).

- Jerarquía: proyecto → estrategia → versión. Cada versión guarda el grafo en JSON canónico con
  su `hash_completo`, su fecha y su comentario, y no se puede cambiar ni borrar: lo impiden dos
  disparadores de SQLite.
- Guardar el mismo grafo que la última versión no crea otra. Volver a uno anterior sí: es un
  cambio más del historial.
- Un grafo inválido (G01-G12) no se guarda.
- Va en `data_store/proyectos.sqlite`, aparte del registro de pruebas, que sigue siendo la única
  fuente de la N. El enlace de cada resultado con su versión sale del `hash_completo` de su
  manifiesto: no se guarda dos veces.
"""

import shutil
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from types import TracebackType
from typing import Any, Self

from core.canonico import json_canonico
from core.graph.esquema import Grafo
from core.graph.hash import forma, hash_completo, hash_logica
from core.graph.migrar import GrafoInvalido, cargar
from core.graph.validar import validar

__all__ = [
    "Cambio",
    "Diferencia",
    "ErrorProyectos",
    "Estrategia",
    "Proyecto",
    "Proyectos",
    "Version",
    "copia_de_seguridad",
    "diferencia",
]

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS proyecto (
  id INTEGER PRIMARY KEY,
  nombre TEXT NOT NULL UNIQUE,
  creado TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS estrategia (
  id INTEGER PRIMARY KEY,
  proyecto_id INTEGER NOT NULL REFERENCES proyecto(id),
  nombre TEXT NOT NULL,
  creada TEXT NOT NULL,
  UNIQUE (proyecto_id, nombre)
);
CREATE TABLE IF NOT EXISTS version (
  id INTEGER PRIMARY KEY,
  estrategia_id INTEGER NOT NULL REFERENCES estrategia(id),
  numero INTEGER NOT NULL,
  hash TEXT NOT NULL,
  grafo TEXT NOT NULL,
  comentario TEXT NOT NULL,
  creada TEXT NOT NULL,
  UNIQUE (estrategia_id, numero)
);
CREATE INDEX IF NOT EXISTS version_hash ON version(hash);
CREATE TRIGGER IF NOT EXISTS version_inmutable_update BEFORE UPDATE ON version
BEGIN SELECT RAISE(ABORT, 'una versión es inmutable'); END;
CREATE TRIGGER IF NOT EXISTS version_inmutable_delete BEFORE DELETE ON version
BEGIN SELECT RAISE(ABORT, 'una versión es inmutable'); END;
"""


class ErrorProyectos(ValueError):
    pass


@dataclass(frozen=True)
class Proyecto:
    id: int
    nombre: str
    creado: str


@dataclass(frozen=True)
class Estrategia:
    id: int
    proyecto_id: int
    nombre: str
    creada: str


@dataclass(frozen=True)
class Version:
    estrategia_id: int
    numero: int
    hash: str
    comentario: str
    creada: str


def _ahora() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Proyectos:
    def __init__(self, ruta: Path) -> None:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        self.ruta = ruta
        self._con = sqlite3.connect(ruta)
        self._con.execute("PRAGMA foreign_keys = ON")
        self._con.executescript(_ESQUEMA)

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        tipo: type[BaseException] | None,
        valor: BaseException | None,
        traza: TracebackType | None,
    ) -> None:
        self.cerrar()

    def cerrar(self) -> None:
        self._con.close()

    # --- proyectos y estrategias ---------------------------------------------------

    def crear_proyecto(self, nombre: str) -> Proyecto:
        creado = _ahora()
        try:
            with self._con:
                cur = self._con.execute(
                    "INSERT INTO proyecto (nombre, creado) VALUES (?, ?)", (nombre, creado)
                )
        except sqlite3.IntegrityError as e:
            raise ErrorProyectos(f"el proyecto {nombre!r} ya existe") from e
        return Proyecto(int(cur.lastrowid or 0), nombre, creado)

    def proyectos(self) -> list[Proyecto]:
        filas = self._con.execute("SELECT id, nombre, creado FROM proyecto ORDER BY id")
        return [Proyecto(*f) for f in filas]

    def crear_estrategia(self, proyecto_id: int, nombre: str) -> Estrategia:
        creada = _ahora()
        try:
            with self._con:
                cur = self._con.execute(
                    "INSERT INTO estrategia (proyecto_id, nombre, creada) VALUES (?, ?, ?)",
                    (proyecto_id, nombre, creada),
                )
        except sqlite3.IntegrityError as e:
            if "UNIQUE" in str(e):
                raise ErrorProyectos(f"la estrategia {nombre!r} ya existe") from e
            raise ErrorProyectos(f"no existe el proyecto {proyecto_id}") from e
        return Estrategia(int(cur.lastrowid or 0), proyecto_id, nombre, creada)

    def estrategias(self, proyecto_id: int) -> list[Estrategia]:
        filas = self._con.execute(
            "SELECT id, proyecto_id, nombre, creada FROM estrategia WHERE proyecto_id = ? "
            "ORDER BY id",
            (proyecto_id,),
        )
        return [Estrategia(*f) for f in filas]

    def estrategia(self, estrategia_id: int) -> Estrategia | None:
        f = self._con.execute(
            "SELECT id, proyecto_id, nombre, creada FROM estrategia WHERE id = ?", (estrategia_id,)
        ).fetchone()
        return None if f is None else Estrategia(*f)

    # --- versiones -----------------------------------------------------------------

    def guardar(
        self, estrategia_id: int, grafo: Grafo, comentario: str, *, creada: str | None = None
    ) -> Version:
        """Una versión nueva, o la última si el grafo no ha cambiado. `creada` solo la pone la
        importación de un proyecto, que conserva las fechas de origen."""
        try:
            with self._con:
                return self._guardar(estrategia_id, grafo, comentario, creada or _ahora())
        except sqlite3.IntegrityError as e:
            raise ErrorProyectos(f"no existe la estrategia {estrategia_id}") from e

    def _guardar(self, estrategia_id: int, grafo: Grafo, comentario: str, creada: str) -> Version:
        """`guardar` sin transacción propia: la abre quien llama."""
        errores = validar(grafo)
        if errores:
            raise ErrorProyectos("grafo inválido: " + "; ".join(str(e) for e in errores))
        h = hash_completo(grafo)
        ultima = self.ultima(estrategia_id)
        if ultima is not None and ultima.hash == h:
            return ultima
        numero = 1 if ultima is None else ultima.numero + 1
        self._con.execute(
            "INSERT INTO version (estrategia_id, numero, hash, grafo, comentario, creada) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (estrategia_id, numero, h, json_canonico(forma(grafo, "completo")), comentario, creada),
        )
        return Version(estrategia_id, numero, h, comentario, creada)

    def importar(
        self, nombre: str, estrategias: list[tuple[str, list[tuple[Grafo, str, str]]]]
    ) -> Proyecto:
        """Un proyecto entero de una vez: `[(estrategia, [(grafo, comentario, creada), ...])]`.
        Todo o nada: si algo falla, no queda nada a medias."""
        creado = _ahora()
        try:
            with self._con:
                cur = self._con.execute(
                    "INSERT INTO proyecto (nombre, creado) VALUES (?, ?)", (nombre, creado)
                )
                pid = int(cur.lastrowid or 0)
                for nombre_e, versiones in estrategias:
                    cur = self._con.execute(
                        "INSERT INTO estrategia (proyecto_id, nombre, creada) VALUES (?, ?, ?)",
                        (pid, nombre_e, versiones[0][2] if versiones else creado),
                    )
                    eid = int(cur.lastrowid or 0)
                    for grafo, comentario, creada in versiones:
                        self._guardar(eid, grafo, comentario, creada)
        except sqlite3.IntegrityError as e:
            if "proyecto.nombre" in str(e):
                raise ErrorProyectos(f"el proyecto {nombre!r} ya existe") from e
            raise ErrorProyectos(f"el proyecto trae estrategias repetidas: {e}") from e
        return Proyecto(pid, nombre, creado)

    def versiones_con_logica(self, hash_: str) -> list[tuple[Estrategia, Version]]:
        """Las versiones cuyo grafo tiene ese `hash_logica` (el de la estrategia de la que sale
        un resultado): así se liga un resultado a su versión sin guardar el enlace dos veces.
        Las versiones que solo cambian en lo cosmético (posiciones, notas) salen todas."""
        filas = self._con.execute(
            "SELECT e.id, e.proyecto_id, e.nombre, e.creada, v.estrategia_id, v.numero, v.hash, "
            "v.comentario, v.creada, v.grafo FROM version v "
            "JOIN estrategia e ON e.id = v.estrategia_id ORDER BY v.estrategia_id, v.numero"
        )
        salida = []
        for f in filas:
            try:
                if hash_logica(cargar(f[9])) == hash_:
                    salida.append((Estrategia(*f[:4]), Version(*f[4:9])))
            except GrafoInvalido:
                continue  # una versión dañada no se liga a nada
        return salida

    def proyecto(self, proyecto_id: int) -> Proyecto | None:
        f = self._con.execute(
            "SELECT id, nombre, creado FROM proyecto WHERE id = ?", (proyecto_id,)
        ).fetchone()
        return None if f is None else Proyecto(*f)

    def versiones(self, estrategia_id: int) -> list[Version]:
        filas = self._con.execute(
            "SELECT estrategia_id, numero, hash, comentario, creada FROM version "
            "WHERE estrategia_id = ? ORDER BY numero",
            (estrategia_id,),
        )
        return [Version(*f) for f in filas]

    def grafo(self, estrategia_id: int, numero: int) -> Grafo:
        fila = self._con.execute(
            "SELECT hash, grafo FROM version WHERE estrategia_id = ? AND numero = ?",
            (estrategia_id, numero),
        ).fetchone()
        if fila is None:
            raise ErrorProyectos(f"no existe la versión {numero} de la estrategia {estrategia_id}")
        try:
            g = cargar(fila[1])
        except GrafoInvalido as e:
            raise ErrorProyectos(f"la versión {numero} está corrupta: {e}") from e
        if hash_completo(g) != fila[0]:
            raise ErrorProyectos(f"la versión {numero} no cuadra con su hash: está corrupta")
        return g

    def ultima(self, estrategia_id: int) -> Version | None:
        f = self._con.execute(
            "SELECT estrategia_id, numero, hash, comentario, creada FROM version "
            "WHERE estrategia_id = ? ORDER BY numero DESC LIMIT 1",
            (estrategia_id,),
        ).fetchone()
        return None if f is None else Version(*f)


# --- diferencias -------------------------------------------------------------------


@dataclass(frozen=True)
class Cambio:
    nodo: str | None  # None: un campo del grafo, no de un nodo
    campo: str  # p. ej. "params.periodo.valor" o "entradas.a"
    antes: Any
    despues: Any


@dataclass(frozen=True)
class Diferencia:
    anadidos: list[str]
    quitados: list[str]
    cambiados: list[Cambio]

    @property
    def iguales(self) -> bool:
        return not (self.anadidos or self.quitados or self.cambiados)


def _plano(d: Any, prefijo: str = "") -> dict[str, Any]:
    if isinstance(d, dict):
        out: dict[str, Any] = {}
        for k, v in d.items():
            out |= _plano(v, f"{prefijo}{k}.")
        return out or {prefijo.rstrip("."): {}}
    return {prefijo.rstrip("."): d}


def diferencia(a: Grafo, b: Grafo, *, con_posiciones: bool = True) -> Diferencia:
    """Lo que cambia de `a` a `b`: nodos añadidos y quitados, y cada campo cambiado de los
    nodos comunes (tipo, entradas, parámetros, nota y posición) y del propio grafo."""
    da, db = forma(a, "completo"), forma(b, "completo")
    na = {n["id"]: n for n in da.pop("nodos")}
    nb = {n["id"]: n for n in db.pop("nodos")}
    if not con_posiciones:
        for n in (*na.values(), *nb.values()):
            n.pop("posicion", None)
    cambios: list[Cambio] = []
    for nodo, x, y in [(None, da, db)] + [(i, na[i], nb[i]) for i in sorted(na.keys() & nb.keys())]:
        px, py = _plano(x), _plano(y)
        for campo in sorted(px.keys() | py.keys()):
            if px.get(campo) != py.get(campo):
                cambios.append(Cambio(nodo, campo, px.get(campo), py.get(campo)))
    return Diferencia(sorted(nb.keys() - na.keys()), sorted(na.keys() - nb.keys()), cambios)


# --- copias de seguridad -----------------------------------------------------------


def copia_de_seguridad(base: Path, destino: Path, guardar: int = 10) -> Path | None:
    """Copia `base` en `destino` con la fecha en el nombre, con la API de copia de SQLite (es
    segura con la base abierta), y deja solo las `guardar` últimas."""
    if not base.exists():
        return None
    destino.mkdir(parents=True, exist_ok=True)
    sello = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
    copia = destino / f"{base.stem}-{sello}{base.suffix}"
    origen = sqlite3.connect(base)
    try:
        con = sqlite3.connect(copia)
        try:
            origen.backup(con)
        finally:
            con.close()
    finally:
        origen.close()
    for vieja in sorted(destino.glob(f"{base.stem}-*{base.suffix}"))[:-guardar]:
        vieja.unlink()
    shutil.copystat(base, copia)
    return copia
