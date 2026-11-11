"""`forja genoma <estrategia.json> --data SIMBOLO`: GenomeLab (plan de la fase 7, §1).

Un genético sobre la estructura y los parámetros, solo dentro de muestra. Cada individuo cuenta
en el registro y los ganadores salen como grafos para validar (ADR-0051).
"""

import argparse
import sys
from pathlib import Path

from cli.config import raiz_almacen
from cli.quantlab import ERRORES
from core.data.almacen import Almacen
from core.flujos.genoma import ResultadoGenomaFlujo, genoma_estrategia
from core.genome import ConfigGenoma
from core.graph.migrar import cargar_fichero
from core.optimize.objetivo import Objetivo
from core.progreso import Progreso
from core.trials.registro import Registro


def lanzar_genoma(
    args: argparse.Namespace, progreso: Progreso | None = None
) -> ResultadoGenomaFlujo:
    almacen = Almacen(raiz_almacen())
    cfg = ConfigGenoma(
        poblacion=args.poblacion, generaciones=args.generaciones, lambda_nodo=args.lambda_nodo
    )
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        return genoma_estrategia(
            cargar_fichero(Path(args.estrategia)),
            args.data.upper(),
            almacen=almacen,
            registro=registro,
            config=cfg,
            objetivo=Objetivo(metrica=args.metrica, min_operaciones=args.min_operaciones),
            semilla=args.semilla,
            dataset_id=args.dataset,
            progreso=progreso,
        )


def _genoma(args: argparse.Namespace) -> int:
    try:
        r = lanzar_genoma(args)
    except (*ERRORES, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    d = r.datos
    for aviso in r.avisos:
        print(f"aviso: {aviso}")
    print(f"  {d['evaluados']} individuos ({d['descartados']} hijos no validaron)")
    print(f"  base: aptitud {d['base']['aptitud']:.3f}")
    for k, t in enumerate(d["top"], start=1):
        print(f"  {k}. aptitud {t['aptitud']:.3f} ({t['nodos']} nodos, generación "
              f"{t['generacion']}): {t['origen']}")  # fmt: skip
    print(f"  resultado: {r.carpeta / 'genoma.json'}")
    return 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("genoma", help="GenomeLab: genético sobre la estructura de una estrategia")
    p.add_argument("estrategia", help="grafo JSON de la estrategia base")
    p.add_argument("--data", required=True, help="símbolo, p. ej. XAUUSD")
    p.add_argument("--poblacion", type=int, default=40)
    p.add_argument("--generaciones", type=int, default=15)
    p.add_argument("--lambda-nodo", type=float, default=0.02, help="penalización por nodo de más")
    p.add_argument(
        "--metrica",
        choices=["sharpe", "profit_factor", "retorno_dd", "sqn", "compuesto"],
        default="sharpe",
    )
    p.add_argument("--min-operaciones", type=int, default=30)
    p.add_argument("--semilla", type=int, default=0)
    p.add_argument("--dataset", help="dataset concreto (por defecto, el último del símbolo)")
    p.set_defaults(func=_genoma)
