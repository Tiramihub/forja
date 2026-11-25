"""Punto de entrada `forja`. El CLI usa el núcleo directamente (§3)."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

import core
from cli import (
    autopro,
    backtest,
    banco_campana,
    binarias,
    broker,
    campana,
    cartera_fondeo,
    datos,
    estres,
    exportar,
    fondeo,
    genoma,
    importar_ea,
    multiregimen,
    optimizar,
    papel,
    papel_cartera,
    papel_regla,
    paridad,
    portafolio,
    propfirm,
    proyeccion,
    quantlab,
    seguimiento,
    spot_campana,
    validar,
    vigilar,
    web,
    worker,
)
from cli.config import aplicar_ajustes
from core.graph.hash import hash_completo, hash_familia, hash_logica
from core.graph.migrar import GrafoInvalido, cargar_fichero


def _version(_: argparse.Namespace) -> int:
    print(f"forja {core.__version__} (motor {core.MOTOR_VERSION})")
    return 0


def _validar_grafo(args: argparse.Namespace) -> int:
    ruta = Path(args.fichero)
    if not ruta.is_file():
        print(f"error: {ruta} no existe", file=sys.stderr)
        return 2
    try:
        grafo = cargar_fichero(ruta)
    except GrafoInvalido as e:
        print(f"{ruta}: {len(e.errores)} error(es)", file=sys.stderr)
        for error in e.errores:
            print(f"  {error}", file=sys.stderr)
        return 1
    print(f"{ruta}: grafo válido ({len(grafo.nodos)} nodos)")
    print(f"  hash_logica   {hash_logica(grafo)}")
    print(f"  hash_familia  {hash_familia(grafo)}")
    print(f"  hash_completo {hash_completo(grafo)}")
    return 0


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="forja",
        description="Forja: backtesting y validación de bots de trading. "
        "Encuentra, valida y exporta las mejores ventajas.",
    )
    sub = parser.add_subparsers(dest="comando", required=True)
    sub.add_parser("version", help="versión de Forja y del motor").set_defaults(func=_version)
    p = sub.add_parser("validar-grafo", help="valida un grafo de estrategia (JSON)")
    p.add_argument("fichero", help="ruta del grafo JSON")
    p.set_defaults(func=_validar_grafo)
    datos.registrar(sub)
    backtest.registrar(sub)
    optimizar.registrar(sub)
    validar.registrar(sub)
    autopro.registrar(sub)
    estres.registrar(sub)
    exportar.registrar(sub)
    paridad.registrar(sub)
    quantlab.registrar(sub)
    propfirm.registrar(sub)
    proyeccion.registrar(sub)
    campana.registrar(sub)
    binarias.registrar(sub)
    banco_campana.registrar(sub)
    spot_campana.registrar(sub)
    seguimiento.registrar(sub)
    papel_cartera.registrar(sub)
    papel_regla.registrar(sub)
    broker.registrar(sub)
    fondeo.registrar(sub)
    cartera_fondeo.registrar(sub)
    genoma.registrar(sub)
    importar_ea.registrar(sub)
    multiregimen.registrar(sub)
    papel.registrar(sub)
    portafolio.registrar(sub)
    vigilar.registrar(sub)
    web.registrar(sub)
    worker.registrar(sub)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    # La consola de Windows puede no ser UTF-8: mejor un carácter sustituido que un fallo.
    for flujo in (sys.stdout, sys.stderr):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(errors="replace")
    args = construir_parser().parse_args(argv)
    error = aplicar_ajustes()
    if error:
        print(f"aviso: se ignoran los ajustes: {error}", file=sys.stderr)
    codigo: int = args.func(args)
    return codigo


if __name__ == "__main__":
    raise SystemExit(main())
