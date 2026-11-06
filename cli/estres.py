"""`forja estres <estrategia.json> --data SIMBOLO [--horizonte 365 --caminos 1000 --modelo
bloques|garch] [--disenar --presupuesto N]` (Vision Lab, ADR-0016)."""

import argparse
import sys
from pathlib import Path

import numpy as np

from cli.config import raiz_almacen
from cli.validar import ERRORES
from core.data.almacen import Almacen
from core.engine.motor import Config
from core.flujos.backtest import ErrorBacktest
from core.flujos.estres import Estres, estres_en_almacen
from core.optimize.objetivo import Objetivo
from core.optimize.optimizador import ConfigOptimizacion
from core.progreso import Progreso
from core.trials.registro import Registro
from core.validate.vision import ConfigVision


def lanzar(args: argparse.Namespace, progreso: Progreso | None = None) -> Estres:
    """El Vision Lab de `forja estres`. Lo usan el comando y la API."""
    ruta = Path(args.estrategia)
    if not ruta.is_file():
        raise ErrorBacktest(f"{ruta} no existe")
    almacen = Almacen(raiz_almacen())
    cfg = ConfigVision(
        modelo=args.modelo,
        horizonte_dias=args.horizonte,
        caminos=args.caminos,
        bloque_semanas=args.bloque,
    )
    diseno = (
        ConfigOptimizacion(metodo="auto", presupuesto=args.presupuesto) if args.disenar else None
    )
    comando = ["forja", "estres", args.estrategia, "--data", args.data, "--modelo", args.modelo]
    comando += ["--tf", args.tf] if args.tf else []
    comando += ["--horizonte", str(args.horizonte), "--caminos", str(args.caminos)]
    comando += ["--bloque", str(args.bloque), "--semilla", str(args.semilla)]
    comando += ["--min-operaciones", str(args.min_operaciones)]
    comando += ["--disenar", "--presupuesto", str(args.presupuesto)] if args.disenar else []
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        return estres_en_almacen(
            ruta,
            args.data.upper(),
            args.tf,
            almacen=almacen,
            registro=registro,
            config=cfg,
            semilla=args.semilla,
            motor=Config(),
            diseno=diseno,
            objetivo=Objetivo(min_operaciones=args.min_operaciones),
            comando=comando,
        )


def ejecutar(args: argparse.Namespace) -> int:
    if not Path(args.estrategia).is_file():
        print(f"error: {args.estrategia} no existe", file=sys.stderr)
        return 2
    try:
        e = lanzar(args)
    except ERRORES as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    for aviso in e.avisos:
        print(aviso)
    r = e.resultado
    print(f"{r.caminos} caminos a {r.horizonte_dias} días ({r.modelo}):")
    for nombre, x in (("Neto", r.netos), ("Drawdown máximo %", r.dd_pct)):
        p5, p50, p95 = (float(v) for v in np.percentile(x, [5, 50, 95]))
        print(f"  {nombre:<18} p5 {p5:10.2f}  mediana {p50:10.2f}  p95 {p95:10.2f}")
    print(f"  Caminos con pérdida: {float((r.netos < 0).mean() * 100):.1f} %")
    print(f"  reporte: {e.carpeta / 'reporte.html'}")
    return 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser(
        "estres", help="Vision Lab: el EA sobre caminos simulados (estrés, nunca validación)"
    )
    p.add_argument("estrategia", help="grafo JSON")
    p.add_argument("--data", required=True, help="símbolo, p. ej. XAUUSD")
    p.add_argument("--tf", help="timeframe (por defecto, el del grafo)")
    p.add_argument("--modelo", choices=["bloques", "garch"], default="bloques")
    p.add_argument("--horizonte", type=int, default=365, help="días de cada camino")
    p.add_argument("--caminos", type=int, default=1000)
    p.add_argument("--bloque", type=int, default=1, help="semanas seguidas por bloque")
    p.add_argument("--semilla", type=int, default=0)
    p.add_argument(
        "--disenar",
        action="store_true",
        help="optimiza antes sobre los caminos (suma a la N; luego hay que validar)",
    )
    p.add_argument("--presupuesto", type=int, default=500, help="combinaciones del diseño")
    p.add_argument("--min-operaciones", type=int, default=30)
    p.set_defaults(func=ejecutar)
