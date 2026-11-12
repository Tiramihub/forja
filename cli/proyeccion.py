"""`forja proyeccion --data SIMBOLO`: mide la proyección de Pattern Scalp (plan de la fase 8, §5).

Dirección frente al 50 %, calibración (Brier) y error del camino frente a no proyectar nada, sobre
los datos hasta el corte del holdout. Las «velas del futuro» son una referencia, no una predicción.
"""

import argparse
import sys

from cli.config import raiz_almacen
from cli.quantlab import ERRORES
from core.data.almacen import Almacen
from core.flujos.proyeccion import proyeccion
from core.trials.registro import Registro


def _proyeccion(args: argparse.Namespace) -> int:
    almacen = Almacen(raiz_almacen())
    params = {k: getattr(args, k) for k in ("patron", "vecinos", "horizonte", "memoria",
                                            "peso_markov")}  # fmt: skip
    try:
        with Registro(almacen.raiz / "forja.sqlite") as reg:
            r = proyeccion(args.data.upper(), args.tf, almacen=almacen, registro=reg,
                           params=params, dataset_id=args.dataset)  # fmt: skip
    except (*ERRORES, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    for aviso in r.avisos:
        print(f"aviso: {aviso}")
    for linea in r.datos["medida"]["explicacion"]:
        print(f"  {linea}")
    print(f"  resultado: {r.carpeta / 'proyeccion.json'}")
    return 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser(
        "proyeccion", help="mide la proyección de Pattern Scalp (las «velas del futuro»)"
    )
    p.add_argument("--data", required=True, help="símbolo, p. ej. XAUUSD")
    p.add_argument("--tf", default="H1")
    p.add_argument("--patron", type=int)
    p.add_argument("--vecinos", type=int)
    p.add_argument("--horizonte", type=int)
    p.add_argument("--memoria", type=int)
    p.add_argument("--peso-markov", type=float, dest="peso_markov")
    p.add_argument("--dataset", help="dataset concreto (por defecto, el último del símbolo)")
    p.set_defaults(func=_proyeccion)
