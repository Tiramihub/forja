"""`forja multiregimen --data SIMBOLO --tf TF`: el diseñador multi-régimen (plan de la fase 7, §2).

Una sub-estrategia por estado del clasificador y un Smart Router que activa la de cada barra.
La cantera: la biblioteca de plantillas (salvo con `--sin-biblioteca`), la estrategia que se le dé
(`--estrategia`, la del lienzo al lanzarlo desde allí) y las de `--candidata`.
"""

import argparse
import sys
from pathlib import Path

from cli.config import raiz_almacen
from cli.quantlab import ERRORES
from core.data.almacen import Almacen
from core.flujos.multiregimen import ResultadoMultiRegimenFlujo, cantera_biblioteca, multiregimen
from core.graph.migrar import cargar_fichero
from core.optimize.multiregimen import ConfigMultiRegimen
from core.optimize.objetivo import Objetivo
from core.progreso import Progreso
from core.trials.registro import Registro


def lanzar_multiregimen(
    args: argparse.Namespace, progreso: Progreso | None = None
) -> ResultadoMultiRegimenFlujo:
    almacen = Almacen(raiz_almacen())
    candidatas = {} if args.sin_biblioteca else cantera_biblioteca()
    for ruta in [*([args.estrategia] if args.estrategia else []), *(args.candidata or [])]:
        g = cargar_fichero(Path(ruta))
        candidatas[f"{g.id}"] = g
    tf = args.tf or (cargar_fichero(Path(args.estrategia)).timeframe if args.estrategia else "H1")
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        return multiregimen(
            args.data.upper(),
            tf.upper(),
            almacen=almacen,
            registro=registro,
            candidatas=candidatas,
            config=ConfigMultiRegimen(min_operaciones=args.min_operaciones),
            objetivo=Objetivo(metrica=args.metrica),
            dataset_id=args.dataset,
            progreso=progreso,
        )


def _multiregimen(args: argparse.Namespace) -> int:
    try:
        r = lanzar_multiregimen(args)
    except (*ERRORES, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    d = r.datos
    for aviso in r.avisos:
        print(f"aviso: {aviso}")
    for e in d["estados"]:
        partes = [f"{lado}: {v['elegida'] or '—'}" for lado, v in e["lados"].items()]
        print(f"  {e['nombre']}: {', '.join(partes)}")
    if d["mejor"]:
        print(f"  puntuación {d['mejor']['puntuacion']:.3f} ({d['mejor']['nodos']} nodos)")
        print(f"  estrategia: {r.estrategia}")
    print(f"  resultado: {r.carpeta / 'multiregimen.json'}")
    return 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("multiregimen", help="una sub-estrategia por régimen con el Smart Router")
    p.add_argument("--data", required=True, help="símbolo, p. ej. XAUUSD")
    p.add_argument("--tf", help="timeframe del grafo (por defecto, el de --estrategia o H1)")
    p.add_argument("--estrategia", help="una estrategia más para la cantera")
    p.add_argument("--candidata", action="append", help="grafo JSON candidato (se repite)")
    p.add_argument("--sin-biblioteca", action="store_true", help="sin las plantillas")
    p.add_argument("--min-operaciones", type=int, default=15, help="por estado y dirección")
    p.add_argument(
        "--metrica",
        choices=["sharpe", "profit_factor", "retorno_dd", "sqn", "compuesto"],
        default="sharpe",
    )
    p.add_argument("--dataset", help="dataset concreto (por defecto, el último del símbolo)")
    p.set_defaults(func=_multiregimen)
