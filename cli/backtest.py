"""`forja backtest <estrategia.json> --data SIMBOLO --tf TF`."""

import argparse
import sys
from pathlib import Path

from cli.config import raiz_almacen
from core.data.almacen import Almacen
from core.engine.compilar import ErrorCompilacion
from core.engine.mercado import ErrorMercado
from core.engine.motor import SLIPPAGE_VALOR, Config
from core.flujos.backtest import Backtest, ErrorBacktest, backtest
from core.graph.migrar import GrafoInvalido
from core.progreso import Progreso
from core.trials.registro import Registro


def lanzar(args: argparse.Namespace, progreso: Progreso | None = None) -> Backtest:
    """El backtest de `args`, tal como lo pide el CLI. Lo usan el comando y la API (plan de la
    Fase 4, §2): los dos llegan aquí con los mismos argumentos, así que dan la misma prueba."""
    ruta = Path(args.estrategia)
    if not ruta.is_file():
        raise ErrorBacktest(f"{ruta} no existe")
    almacen = Almacen(raiz_almacen())
    valor = SLIPPAGE_VALOR[args.slippage] if args.slippage_valor is None else args.slippage_valor
    config = Config(
        capital=args.capital,
        semilla=args.semilla,
        sin_costes=args.sin_costes,
        slippage=args.slippage,
        slippage_valor=valor,
    )
    comando = ["forja", "backtest", args.estrategia, "--data", args.data]
    for opcion in ("tf", "desde", "hasta", "dataset"):
        if getattr(args, opcion):
            comando += [f"--{opcion}", str(getattr(args, opcion))]
    comando += ["--semilla", str(args.semilla), "--capital", f"{args.capital:g}"]
    comando += ["--slippage", args.slippage, "--slippage-valor", f"{valor:g}"]
    if args.sin_costes:
        comando.append("--sin-costes")
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        return backtest(
            ruta,
            args.data.upper(),
            args.tf,
            almacen=almacen,
            registro=registro,
            desde=args.desde,
            hasta=args.hasta,
            dataset_id=args.dataset,
            config=config,
            comando=comando,
            progreso=progreso,
        )


# Los errores que son culpa de la petición, no de Forja: el CLI los imprime y la API los devuelve.
ERRORES = (ErrorBacktest, ErrorCompilacion, ErrorMercado, GrafoInvalido)


def ejecutar(args: argparse.Namespace) -> int:
    if not Path(args.estrategia).is_file():
        print(f"error: {args.estrategia} no existe", file=sys.stderr)
        return 2
    try:
        r = lanzar(args)
    except ERRORES as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    config = r.resultado.config
    for aviso in r.avisos:
        print(f"aviso: {aviso}")
    m = r.metricas
    if config.sin_costes:
        print("¡BACKTEST SIN COSTES! No sirve para decidir nada.")
    print(f"prueba {r.prueba_id}: {m['operaciones']['numero']} operaciones")
    print(
        f"  neto {m['rentabilidad']['beneficio_neto']:.2f}  PF {m['ratios']['profit_factor']}"
        f"  Sharpe {m['ratios']['sharpe']}  DD {m['riesgo']['max_dd_pct']:.2f} %"
    )
    print(f"  reporte: {r.reporte}")
    print("  Simulación sobre datos pasados: no promete rentabilidad.")
    return 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("backtest", help="ejecuta un backtest y genera su reporte HTML")
    p.add_argument("estrategia", help="grafo JSON de la estrategia")
    p.add_argument("--data", required=True, help="símbolo, p. ej. XAUUSD")
    p.add_argument("--tf", help="timeframe (por defecto, el del grafo)")
    p.add_argument("--desde")
    p.add_argument("--hasta")
    p.add_argument("--dataset", help="dataset_id (por defecto, el más reciente del símbolo)")
    p.add_argument("--semilla", type=int, default=0)
    p.add_argument("--capital", type=float, default=10_000.0)
    p.add_argument(
        "--slippage",
        choices=list(SLIPPAGE_VALOR),
        default=Config().slippage,
        help="spread (fracción del spread de la barra, por defecto), fijo, aleatorio o atr",
    )
    p.add_argument(
        "--slippage-valor",
        type=float,
        help="por defecto, 0,25 del spread; 1 punto en fijo y aleatorio; 1 ATR en atr",
    )
    p.add_argument("--sin-costes", action="store_true")
    p.set_defaults(func=ejecutar)
