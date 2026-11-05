"""Los trabajos que la API pone en la cola (plan de la Fase 4, §2).

Cada trabajo es un comando del CLI: sus opciones se convierten en los mismos argumentos y pasan
por el mismo analizador y la misma función que `forja <comando>`. Así un trabajo lanzado desde la
web da la misma prueba, el mismo manifiesto y el mismo resultado que el comando, y la API no
repite ninguna regla.
"""

import argparse
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from typing import Any

from cli.config import raiz_almacen
from core.progreso import Progreso
from workers.cola import ErrorPeticion, Tarea

# Los argumentos posicionales de cada comando, en orden.
POSICIONALES: dict[str, tuple[str, ...]] = {"backtest": ("estrategia",)}

TAREAS: dict[str, Tarea] = {"backtest": Tarea("workers.tareas:backtest", pesada=False)}


def argumentos(comando: str, opciones: dict[str, Any]) -> list[str]:
    """`{"estrategia": "a.json", "data": "XAUUSD", "sin_costes": True}` →
    `["backtest", "a.json", "--data", "XAUUSD", "--sin-costes"]`."""
    posicionales = POSICIONALES.get(comando)
    if posicionales is None:
        raise ErrorPeticion(f"comando desconocido: {comando}")
    argv = [comando]
    for nombre in posicionales:
        if opciones.get(nombre) in (None, ""):
            raise ErrorPeticion(f"falta {nombre}")
        argv.append(str(opciones[nombre]))
    for nombre, valor in opciones.items():
        if nombre in posicionales or valor is None or valor is False:
            continue
        opcion = "--" + nombre.replace("_", "-")
        argv += [opcion] if valor is True else [opcion, str(valor)]
    return argv


def analizar(comando: str, opciones: dict[str, Any]) -> argparse.Namespace:
    """Los argumentos ya analizados, o `ErrorPeticion` con el mensaje del analizador."""
    from cli.main import construir_parser

    errores = StringIO()
    try:
        with redirect_stderr(errores):
            return construir_parser().parse_args(argumentos(comando, opciones))
    except SystemExit as e:
        mensaje = errores.getvalue().strip().splitlines()
        raise ErrorPeticion(mensaje[-1] if mensaje else "argumentos no válidos") from e


def _relativa(ruta: Path) -> str:
    try:
        return ruta.resolve().relative_to(raiz_almacen().resolve()).as_posix()
    except ValueError:
        return str(ruta)


def backtest(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.backtest import lanzar

    r = lanzar(analizar("backtest", opciones), progreso)
    return {
        "prueba_id": r.prueba_id,
        "carpeta": _relativa(r.carpeta),
        "reporte": _relativa(r.reporte),
        "avisos": r.avisos,
        "sin_costes": r.resultado.config.sin_costes,
    }
