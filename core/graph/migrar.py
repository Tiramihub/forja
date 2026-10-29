"""Migraciones del grafo entre versiones de `schema_version` y carga validada.

`MIGRACIONES` asocia una versión de origen con la función que lleva el JSON a la versión
siguiente (y la escribe en `schema_version`).

- 1.0 -> 1.1 (ADR-0024): los parámetros de opción admiten `optimizable` y `candidatos`. Un
  1.0 no los tiene, así que solo cambia la versión.
"""

import copy
import json
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from core.graph.catalogo import CATALOGO, Catalogo
from core.graph.esquema import Grafo
from core.graph.validar import ErrorGrafo, normalizar, validar_datos

VERSION_ACTUAL = "1.1"

Migracion = Callable[[dict[str, Any]], dict[str, Any]]


def _1_0_a_1_1(datos: dict[str, Any]) -> dict[str, Any]:
    datos["schema_version"] = "1.1"
    return datos


MIGRACIONES: dict[str, Migracion] = {"1.0": _1_0_a_1_1}


class GrafoInvalido(ValueError):
    def __init__(self, errores: list[ErrorGrafo]) -> None:
        self.errores = errores
        super().__init__("grafo inválido:\n" + "\n".join(str(e) for e in errores))


def _g00(mensaje: str) -> GrafoInvalido:
    return GrafoInvalido([ErrorGrafo("G00", None, mensaje)])


def migrar(
    datos: Mapping[str, Any], migraciones: Mapping[str, Migracion] = MIGRACIONES
) -> dict[str, Any]:
    """Aplica las migraciones en cadena hasta VERSION_ACTUAL. No muta la entrada."""
    actual = copy.deepcopy(dict(datos))
    vistas: set[str] = set()
    while True:
        version = actual.get("schema_version")
        if not isinstance(version, str):
            raise _g00("falta schema_version o no es un texto")
        if version == VERSION_ACTUAL:
            return actual
        paso = migraciones.get(version)
        if paso is None:
            raise _g00(
                f"no hay migración desde la versión {version} (la actual es {VERSION_ACTUAL})"
            )
        vistas.add(version)
        try:
            actual = paso(actual)
        except Exception as e:
            raise _g00(f"la migración desde la versión {version} falló: {e!r}") from e
        if not isinstance(actual, dict):
            raise _g00(f"la migración desde la versión {version} no devolvió un objeto")
        if actual.get("schema_version") in vistas:
            raise _g00(f"la migración desde la versión {version} no avanza")


def _sin_claves_repetidas(pares: list[tuple[str, Any]]) -> dict[str, Any]:
    datos: dict[str, Any] = {}
    for clave, valor in pares:
        if clave in datos:
            raise _g00(f"JSON inválido: la clave {clave!r} está repetida")
        datos[clave] = valor
    return datos


def cargar(
    fuente: Mapping[str, Any] | str | bytes,
    *,
    catalogo: Catalogo = CATALOGO,
    migraciones: Mapping[str, Migracion] = MIGRACIONES,
) -> Grafo:
    """Lee un grafo (dict o texto JSON), lo migra, lo valida y lo devuelve normalizado.

    Lanza `GrafoInvalido` con todos los errores si no es válido.
    """
    if isinstance(fuente, str | bytes):
        try:
            datos = json.loads(fuente, object_pairs_hook=_sin_claves_repetidas)
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            raise _g00(f"JSON inválido: {e}") from e
        except RecursionError as e:
            raise _g00("JSON inválido: anidamiento excesivo") from e
    else:
        datos = fuente
    if not isinstance(datos, Mapping):
        raise _g00("el grafo debe ser un objeto JSON")
    migrado = migrar(datos, migraciones)
    errores = validar_datos(migrado, catalogo)
    if errores:
        raise GrafoInvalido(errores)
    return normalizar(Grafo.model_validate(migrado), catalogo)


def cargar_fichero(ruta: Path, *, catalogo: Catalogo = CATALOGO) -> Grafo:
    return cargar(ruta.read_text(encoding="utf-8"), catalogo=catalogo)
