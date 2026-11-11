"""El terminal de MetaTrader 5 del PC (ADR-0009) y la compilación con MetaEditor (§11).

Cualquier error o advertencia del registro de compilación bloquea la entrega.
"""

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from core.ajustes import MT5_POR_DEFECTO, VARIABLE_MT5


def mt5() -> Path:
    """La carpeta del terminal: `FORJA_MT5` o la de siempre. Se lee en cada llamada, porque la API
    la pone en el entorno de cada trabajo desde los ajustes (`core/ajustes.py`)."""
    return Path(os.environ.get(VARIABLE_MT5) or MT5_POR_DEFECTO)


_RESULTADO = re.compile(r"Result:\s*(\d+) errors?,\s*(\d+) warnings?", re.IGNORECASE)
_LINEA = re.compile(r".*\b(error|warning)\b.*:.*", re.IGNORECASE)


class ErrorCompilacionMql(RuntimeError):
    pass


@dataclass(frozen=True)
class Compilacion:
    mq5: Path
    ex5: Path
    registro: str


def hay_terminal() -> bool:
    return (mt5() / "MetaEditor64.exe").is_file()


def carpeta_terminal() -> Path:
    """La carpeta de datos del terminal: la que MetaTrader creó para esta instalación."""
    base = Path(os.environ["APPDATA"]) / "MetaQuotes" / "Terminal"
    for d in base.iterdir():
        origen = d / "origin.txt"
        if origen.is_file():
            texto = origen.read_bytes().decode("utf-16", errors="ignore").strip("﻿\x00 \r\n")
            if Path(texto) == mt5():
                return d
    raise FileNotFoundError("no se encuentra la carpeta de datos del terminal de MT5")


def leer_registro(texto: str) -> tuple[int, int, list[str]]:
    """Errores, advertencias y las líneas que los cuentan. Sin la línea de resultado, cuenta
    como error: un registro que no se entiende no es una compilación limpia."""
    m = _RESULTADO.search(texto)
    lineas = [x.strip() for x in texto.splitlines() if _LINEA.match(x) and not _RESULTADO.search(x)]
    if m is None:
        return 1, 0, lineas or ["el registro de MetaEditor no dice el resultado"]
    return int(m.group(1)), int(m.group(2)), lineas


def compilar(texto: str, nombre: str, destino: Path, *, ajeno: bool = False) -> Compilacion:
    """Compila en `MQL5/Experts/Forja/` del terminal y deja el `.mq5` y el `.ex5` en `destino`.
    Falla con las líneas del registro si hay cualquier error o advertencia. `ajeno`: un EA que no
    es de Forja (el importador): se guarda en UTF-16, como MetaEditor, y admite advertencias."""
    if not hay_terminal():
        raise ErrorCompilacionMql(f"no hay MetaEditor en {mt5()}")
    carpeta = carpeta_terminal() / "MQL5" / "Experts" / "Forja"
    carpeta.mkdir(parents=True, exist_ok=True)
    mq5 = carpeta / f"{nombre}.mq5"
    codificacion = "utf-16" if ajeno else "ascii"
    mq5.write_text(texto, encoding=codificacion, newline="\n")
    ex5 = mq5.with_suffix(".ex5")
    ex5.unlink(missing_ok=True)
    log = mq5.with_suffix(".log")
    log.unlink(missing_ok=True)
    # MetaEditor no devuelve un código de salida útil: manda el registro.
    subprocess.run(
        [str(mt5() / "MetaEditor64.exe"), f"/compile:{mq5}", f"/log:{log}"],
        check=False,
        timeout=300,
    )
    registro = log.read_bytes().decode("utf-16", errors="ignore") if log.exists() else ""
    errores, avisos, lineas = leer_registro(registro)
    if errores or (avisos and not ajeno) or not ex5.exists():
        detalle = "\n".join(lineas) or registro
        raise ErrorCompilacionMql(f"{errores} errores y {avisos} advertencias:\n{detalle}")
    destino.mkdir(parents=True, exist_ok=True)
    final_mq5 = destino / mq5.name
    final_mq5.write_text(texto, encoding=codificacion, newline="\n")
    final_ex5 = destino / ex5.name
    shutil.copyfile(ex5, final_ex5)
    return Compilacion(final_mq5, final_ex5, registro)
