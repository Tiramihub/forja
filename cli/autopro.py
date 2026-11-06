"""`forja autopro <estrategia.json> --data SIMBOLO [--exclusiones dias,horas,lados]`."""

import argparse
import os
import sys
from pathlib import Path

from cli.config import raiz_almacen
from cli.validar import ERRORES
from core.data.almacen import Almacen
from core.engine.motor import Config
from core.flujos.autopro import AutoPro, autopro_estrategia
from core.flujos.backtest import ErrorBacktest
from core.optimize.objetivo import Objetivo
from core.optimize.optimizador import ConfigOptimizacion
from core.progreso import Progreso
from core.trials.registro import Registro


def exclusiones_de(args: argparse.Namespace) -> set[str]:
    return {x.strip() for x in args.exclusiones.split(",") if x.strip()}


def lanzar(args: argparse.Namespace, progreso: Progreso | None = None) -> tuple[AutoPro, int]:
    """El Auto-Pro y las pruebas que suma ya su familia. La usan el comando y la API."""
    ruta = Path(args.estrategia)
    if not ruta.is_file():
        raise ErrorBacktest(f"{ruta} no existe")
    exclusiones = exclusiones_de(args)
    almacen = Almacen(raiz_almacen())
    comando = ["forja", "autopro", args.estrategia, "--data", args.data]
    comando += ["--tf", args.tf] if args.tf else []
    comando += ["--exclusiones", args.exclusiones] if args.exclusiones else []
    comando += ["--presupuesto", str(args.presupuesto), "--semilla", str(args.semilla)]
    comando += ["--objetivo", args.objetivo, "--min-operaciones", str(args.min_operaciones)]
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        a = autopro_estrategia(
            ruta,
            args.data.upper(),
            args.tf,
            almacen=almacen,
            registro=registro,
            exclusiones=exclusiones,
            config=ConfigOptimizacion(metodo="autopro", presupuesto=args.presupuesto),
            objetivo=Objetivo(metrica=args.objetivo, min_operaciones=args.min_operaciones),
            motor=Config(),
            semilla=args.semilla,
            procesos=args.procesos or max(1, (os.cpu_count() or 2) // 2),
            comando=comando,
            progreso=progreso,
        )
        return a, registro.contar(a.optimizacion.hash_familia)


def ejecutar(args: argparse.Namespace) -> int:
    if not Path(args.estrategia).is_file():
        print(f"error: {args.estrategia} no existe", file=sys.stderr)
        return 2
    exclusiones = exclusiones_de(args)
    try:
        a, n = lanzar(args)
    except ERRORES as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    o = a.optimizacion
    for aviso in o.avisos:
        print(f"aviso: {aviso}")
    r = o.resultado
    print(
        f"Auto-Pro: {r.evaluadas} combinaciones ({r.evaluadas_busqueda} en el barrido grueso → "
        f"fino); la familia suma {n} pruebas en el registro."
    )
    if exclusiones:
        print(f"Exclusiones optimizadas: {', '.join(sorted(exclusiones))} (cuentan como pruebas).")
    print("Top 5 diverso:")
    for i, c in enumerate(r.top, 1):
        valores = ", ".join(f"{k}={v}" for k, v in c.valores.items())
        print(f"  {i}. {c.meseta.clase:<6} p10 {c.meseta.p10:.3f}  {valores}")
    print("Reproducibilidad (las Top 5 rehechas desde su manifiesto):")
    for i, v in enumerate(a.verificaciones, 1):
        print(f"  {i}. prueba {v.prueba_id}: {v.detalle}")
    print(f"  reporte: {o.carpeta / 'reporte.html'}")
    print("  Optimización sobre datos pasados: no promete rentabilidad. Pásala por forja validar.")
    if not a.reproducible:
        print("error: el resultado no es reproducible", file=sys.stderr)
        return 1
    return 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser(
        "autopro", help="barrido grueso → fino con exclusiones y prueba de reproducibilidad"
    )
    p.add_argument("estrategia", help="grafo JSON")
    p.add_argument("--data", required=True, help="símbolo, p. ej. XAUUSD")
    p.add_argument("--tf", help="timeframe (por defecto, el del grafo)")
    p.add_argument(
        "--exclusiones", default="", help="dias, horas o lados, separados por comas (cuentan)"
    )
    p.add_argument("--presupuesto", type=int, default=9000)
    p.add_argument(
        "--objetivo",
        choices=["sharpe", "profit_factor", "retorno_dd", "sqn", "compuesto"],
        default="sharpe",
    )
    p.add_argument("--min-operaciones", type=int, default=30)
    p.add_argument("--semilla", type=int, default=0)
    p.add_argument(
        "--procesos", type=int, help="por defecto, los núcleos físicos (la mitad de los lógicos)"
    )
    p.set_defaults(func=ejecutar)
