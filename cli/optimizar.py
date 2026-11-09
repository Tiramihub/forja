"""`forja optimizar <estrategia.json> --data SIMBOLO --tf TF --metodo ... --presupuesto N`."""

import argparse
import os
import sys
from pathlib import Path

from cli.config import raiz_almacen
from core.data.almacen import Almacen
from core.engine.compilar import ErrorCompilacion
from core.engine.mercado import ErrorMercado
from core.engine.motor import Config
from core.flujos.backtest import ErrorBacktest
from core.flujos.optimizar import Optimizacion, optimizar_estrategia
from core.graph.migrar import GrafoInvalido
from core.optimize.objetivo import Objetivo
from core.optimize.optimizador import ConfigOptimizacion
from core.progreso import Progreso
from core.trials.registro import Registro

ERRORES = (ErrorBacktest, ErrorCompilacion, ErrorMercado, GrafoInvalido, ValueError)


def lanzar(args: argparse.Namespace, progreso: Progreso | None = None) -> tuple[Optimizacion, int]:
    """La optimización y las pruebas que suma ya su familia. La usan el comando y la API."""
    ruta = Path(args.estrategia)
    if not ruta.is_file():
        raise ErrorBacktest(f"{ruta} no existe")
    almacen = Almacen(raiz_almacen())
    config = ConfigOptimizacion(metodo=args.metodo, presupuesto=args.presupuesto)
    objetivo = Objetivo(
        metrica=args.objetivo,
        min_operaciones=args.min_operaciones,
        max_dd_pct=args.max_dd,
        min_pf=args.min_pf,
    )
    comando = ["forja", "optimizar", args.estrategia, "--data", args.data]
    for opcion in ("tf", "dataset", "max_dd", "min_pf"):
        if getattr(args, opcion) is not None:
            comando += [f"--{opcion.replace('_', '-')}", str(getattr(args, opcion))]
    comando += ["--metodo", args.metodo, "--presupuesto", str(args.presupuesto)]
    comando += ["--objetivo", args.objetivo, "--min-operaciones", str(args.min_operaciones)]
    comando += ["--semilla", str(args.semilla)]
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        o = optimizar_estrategia(
            ruta,
            args.data.upper(),
            args.tf,
            almacen=almacen,
            registro=registro,
            config=config,
            objetivo=objetivo,
            motor=Config(),
            semilla=args.semilla,
            procesos=args.procesos or max(1, (os.cpu_count() or 2) // 2),
            dataset_id=args.dataset,
            comando=comando,
            progreso=progreso,
        )
        return o, registro.contar(o.hash_familia)


def ejecutar(args: argparse.Namespace) -> int:
    if not Path(args.estrategia).is_file():
        print(f"error: {args.estrategia} no existe", file=sys.stderr)
        return 2
    try:
        o, n_familia = lanzar(args)
    except ERRORES as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    for aviso in o.avisos:
        print(f"aviso: {aviso}")
    r = o.resultado
    print(
        f"{r.evaluadas} combinaciones evaluadas ({r.evaluadas_busqueda} en la búsqueda y el resto "
        f"en la vecindad de los finalistas); la familia suma {n_familia} pruebas en el registro."
    )
    print("Top 5 diverso, ordenado por el percentil 10 de su vecindad:")
    for i, c in enumerate(r.top, 1):
        valores = ", ".join(f"{k}={v}" for k, v in c.valores.items())
        m = c.meseta
        print(
            f"  {i}. {m.clase:<6} p10 {m.p10:.3f}  objetivo {c.puntuacion:.3f}  "
            f"({m.pct_rentables:.0f} % de vecinos rentables)  {valores}"
        )
    print(f"  resultados: {o.carpeta / 'resultados.json'}")
    print(f"  reporte: {o.carpeta / 'reporte.html'}")
    print("  Siguiente paso: pasa las mejores por forja validar para ver cuánto aguantan.")
    return 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("optimizar", help="optimiza una estrategia en el tramo de entrenamiento")
    p.add_argument("estrategia", help="grafo JSON con parámetros optimizables")
    p.add_argument("--data", required=True, help="símbolo, p. ej. XAUUSD")
    p.add_argument("--tf", help="timeframe (por defecto, el del grafo)")
    p.add_argument("--dataset", help="dataset_id (por defecto, el más reciente del símbolo)")
    p.add_argument("--metodo", choices=["auto", "rejilla", "sobol", "genetica"], default="auto")
    p.add_argument("--presupuesto", type=int, default=9000)
    p.add_argument(
        "--objetivo",
        choices=["sharpe", "profit_factor", "retorno_dd", "sqn", "compuesto"],
        default="sharpe",
    )
    p.add_argument("--min-operaciones", type=int, default=30)
    p.add_argument("--max-dd", type=float, help="drawdown máximo en %% (si no, sin límite)")
    p.add_argument("--min-pf", type=float, help="profit factor mínimo (si no, sin límite)")
    p.add_argument("--semilla", type=int, default=0)
    p.add_argument(
        "--procesos", type=int, help="por defecto, los núcleos físicos (la mitad de los lógicos)"
    )
    p.set_defaults(func=ejecutar)
