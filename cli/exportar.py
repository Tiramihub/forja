"""`forja exportar <estrategia.json> [--mql5 | --mql4] [--compilar] [--salida CARPETA]`."""

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

from cli.config import raiz_almacen
from core.graph.hash import hash_completo
from core.graph.migrar import GrafoInvalido, cargar_fichero
from core.mql.generador import ErrorExportacion, aviso_paridad, generar
from core.mql.terminal import ErrorCompilacionMql, compilar
from core.progreso import Progreso

ERRORES = (ErrorExportacion, ErrorCompilacionMql, GrafoInvalido)


@dataclass(frozen=True)
class Exportacion:
    fichero: Path  # el código (.mq5 o .mq4)
    lenguaje: str
    compilado: Path | None  # el .ex5, si se compiló


def lanzar(args: argparse.Namespace, progreso: Progreso | None = None) -> Exportacion:
    """El EA de `forja exportar`. Lo usan el comando y la API."""
    ruta = Path(args.estrategia)
    if not ruta.is_file():
        raise ErrorExportacion(f"{ruta} no existe")
    lenguaje = "mql4" if args.mql4 else "mql5"
    if args.compilar and args.mql4:
        raise ErrorExportacion(
            "el código MQL4 se genera, pero compilarlo pide el MetaEditor de MT4, que no está "
            "en este PC. Exporta sin --compilar y ábrelo en MT4."
        )
    grafo = cargar_fichero(ruta)
    texto = generar(grafo, lenguaje)
    aviso = aviso_paridad(grafo)
    if aviso:
        print(aviso, file=sys.stderr)
    destino = (
        Path(args.salida)
        if args.salida
        else Path(raiz_almacen()) / "resultados" / f"ea-{hash_completo(grafo)[:16]}"
    )
    if args.compilar:
        c = compilar(texto, grafo.id, destino)
        return Exportacion(c.mq5, lenguaje, c.ex5)
    destino.mkdir(parents=True, exist_ok=True)
    fichero = destino / f"{grafo.id}.{'mq4' if args.mql4 else 'mq5'}"
    fichero.write_text(texto, encoding="ascii", newline="\n")
    return Exportacion(fichero, lenguaje, None)


def ejecutar(args: argparse.Namespace) -> int:
    if not Path(args.estrategia).is_file():
        print(f"error: {args.estrategia} no existe", file=sys.stderr)
        return 2
    try:
        x = lanzar(args)
    except ERRORES as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if x.compilado is not None:
        print(f"Compilado sin errores ni advertencias: {x.compilado}")
    fichero = x.fichero
    print(f"Código: {fichero}")
    print("Un EA generado no se da por bueno hasta pasar la paridad con el Strategy Tester (§11).")
    return 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("exportar", help="genera el EA de una estrategia, de forma determinista")
    p.add_argument("estrategia", help="grafo JSON")
    lenguaje = p.add_mutually_exclusive_group()
    lenguaje.add_argument("--mql5", action="store_true", help="MQL5 (por defecto)")
    lenguaje.add_argument("--mql4", action="store_true", help="MQL4")
    p.add_argument("--compilar", action="store_true", help="compila con MetaEditor (solo MQL5)")
    p.add_argument("--salida", help="carpeta (por defecto, resultados/ea-<hash> del almacén)")
    p.set_defaults(func=ejecutar)
