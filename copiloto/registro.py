"""Cada conversación del Copilot queda guardada (plan de la fase 6, §4): las respuestas del
modelo no son deterministas, así que se guarda lo que se pidió, lo que respondió en cada intento,
la propuesta y qué operaciones aceptó el usuario.

`<almacén>/copiloto/conversaciones/AAAA-MM-DD/<id>.json`. El prompt de sistema (el catálogo, que
casi nunca cambia) va una sola vez por su hash, en `copiloto/sistemas/<hash>.txt`.
"""

import hashlib
import json
import uuid
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from copiloto.copiloto import Propuesta
from core.graph.esquema import Grafo
from core.graph.hash import hash_completo
from core.graph.migrar import migrar


def _hash_grafo(datos: dict[str, Any]) -> str | None:
    try:
        return hash_completo(Grafo.model_validate(migrar(datos)))
    except Exception:
        return None


def _escribir(ruta: Path, datos: dict[str, Any]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(ruta)


class RegistroCopiloto:
    def __init__(self, raiz: Path) -> None:
        self.carpeta = raiz / "copiloto"

    def _ruta(self, id_: str) -> Path:
        if not id_ or any(c not in "0123456789abcdef-" for c in id_):
            raise KeyError(id_)
        hallados = list((self.carpeta / "conversaciones").glob(f"*/{id_}.json"))
        if not hallados:
            raise KeyError(id_)
        return hallados[0]

    def guardar_sistema(self, texto: str) -> str:
        h = hashlib.sha256(texto.encode("utf-8")).hexdigest()[:16]
        ruta = self.carpeta / "sistemas" / f"{h}.txt"
        if not ruta.exists():
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text(texto, encoding="utf-8")
        return h

    def guardar(
        self,
        *,
        funcion: str,
        mensaje: str,
        grafo: dict[str, Any],
        propuesta: Propuesta,
        sistemas: list[str],
        extra: dict[str, Any] | None = None,
    ) -> str:
        id_ = str(uuid.uuid4())
        ahora = datetime.now(UTC)
        datos = {
            "id": id_,
            "fecha": ahora.isoformat(timespec="seconds"),
            "funcion": funcion,
            "mensaje": mensaje,
            "grafo_antes": grafo,
            "hash_antes": _hash_grafo(grafo),
            "sistemas": [self.guardar_sistema(s) for s in sistemas],
            "proveedor": propuesta.proveedor,
            "modelo": propuesta.modelo,
            "intentos": [asdict(i) for i in propuesta.intentos],
            "explicacion": propuesta.explicacion,
            "operaciones": [o.model_dump() for o in propuesta.operaciones],
            "errores": propuesta.errores,
            "avisos": propuesta.avisos,
            "hash_propuesto": _hash_grafo(propuesta.grafo) if propuesta.grafo else None,
            "aceptadas": None,  # las marca el lienzo al aceptar
        } | (extra or {})
        _escribir(self.carpeta / "conversaciones" / ahora.date().isoformat() / f"{id_}.json", datos)
        return id_

    def leer(self, id_: str) -> dict[str, Any]:
        datos: dict[str, Any] = json.loads(self._ruta(id_).read_text(encoding="utf-8"))
        return datos

    def marcar_aceptadas(
        self, id_: str, indices: list[int], grafo: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Qué operaciones aceptó el usuario y el grafo con el que se quedó."""
        ruta = self._ruta(id_)
        datos: dict[str, Any] = json.loads(ruta.read_text(encoding="utf-8"))
        n = len(datos["operaciones"])
        if any(i < 0 or i >= n for i in indices):
            raise ValueError(f"la propuesta tiene {n} operaciones")
        datos["aceptadas"] = {
            "indices": sorted(set(indices)),
            "fecha": datetime.now(UTC).isoformat(timespec="seconds"),
            "hash_grafo": _hash_grafo(grafo) if grafo else None,
        }
        _escribir(ruta, datos)
        return datos
