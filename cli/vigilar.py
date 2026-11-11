"""`forja vigilar <grafo.json> --data SIMBOLO --desde AAAA-MM-DD`: el watchdog.

Compara lo que el EA hizo en la cuenta demo (su volcado, con `ForjaVigilancia=true`) con lo que el
motor esperaba sobre las mismas barras del bróker desde la fecha en que se puso. Solo lee.
"""

import argparse
import sys
from datetime import date
from pathlib import Path

from cli.config import raiz_almacen
from cli.quantlab import ERRORES
from core.flujos.vigilancia import Vigilancia, vigilar
from core.graph.migrar import cargar_fichero
from core.mql.tester import ErrorTerminal
from core.progreso import Progreso, avisar


def lanzar_vigilar(args: argparse.Namespace, progreso: Progreso | None = None) -> Vigilancia:
    avisar(progreso, "vigilancia", 1, 2)
    v = vigilar(
        cargar_fichero(Path(args.estrategia)),
        args.data.upper(),
        date.fromisoformat(args.desde),
        raiz=raiz_almacen(),
        volcado=Path(args.volcado) if args.volcado else None,
        zona=args.zona_servidor,
        capital=args.capital,
        validacion=args.validacion,
    )
    avisar(progreso, "listo", 2, 2)
    return v


def _vigilar(args: argparse.Namespace) -> int:
    try:
        v = lanzar_vigilar(args)
    except (*ERRORES, ErrorTerminal, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    for aviso in v.avisos:
        print(f"aviso: {aviso}")
    r = v.resultado
    print(
        f"  esperadas {r.n_motor}, hechas {r.n_mt5}, coinciden {r.coincidentes} "
        f"({r.pct_coincidencia:.1f} %)"
    )
    print(f"  neto: motor {r.neto_motor:.2f}, EA {r.neto_mt5:.2f}")
    if v.alerta:
        print(f"  ALERTA: el EA se separa de lo esperado. {r.primera_divergencia}")
    if v.carpeta:
        import json

        d = json.loads((v.carpeta / "vigilancia.json").read_text(encoding="utf-8"))
        print(f"  semáforo: {d['color']}. {d['propuesta']}")
    print(f"  resultado: {v.carpeta / 'vigilancia.json' if v.carpeta else ''}")
    return 2 if v.alerta else 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser(
        "vigilar", help="watchdog: compara lo que hizo el EA en la demo con el motor"
    )
    p.add_argument("estrategia", help="grafo JSON del EA")
    p.add_argument("--data", required=True, help="símbolo, p. ej. EURUSD")
    p.add_argument("--desde", required=True, help="AAAA-MM-DD: cuándo se puso el EA")
    p.add_argument("--volcado", help="el CSV del EA (por defecto, el de la carpeta común de MT5)")
    p.add_argument("--zona-servidor", default="eet", help="eet (MetaQuotes-Demo) o ny+7")
    p.add_argument("--capital", type=float, default=10_000.0, help="el capital de la cuenta")
    p.add_argument("--validacion", help="carpeta de la validación: su abanico mide la deriva")
    p.set_defaults(func=_vigilar)
