"""`forja papel-regla`: papel hacia delante de una regla de un solo activo (ADR-0068).

- `forja papel-regla nuevo <grafo.json> --data BTCUSDT`: congela la regla (calendario de 7 días).
- `forja papel-regla`: pone al día cada papel con las velas D1 cerradas de Binance.
"""

import argparse
import sys
from pathlib import Path

from cli.config import raiz_almacen
from core.data.almacen import Almacen
from core.flujos import papel_regla as pr
from core.flujos.papel_cartera import BarraRevisada, PapelYaExiste
from core.graph.migrar import GrafoInvalido, cargar_fichero
from core.trials.registro import Registro


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{100 * x:.2f} %"


def _despachar(args: argparse.Namespace) -> int:
    almacen = Almacen(raiz_almacen())
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        if args.accion == "nuevo":
            if not args.grafo or not args.data:
                print("error: hace falta el grafo y --data", file=sys.stderr)
                return 2
            try:
                c = pr.nuevo_papel_regla(almacen, reg, cargar_fichero(Path(args.grafo)),
                                         args.data.upper())  # fmt: skip
            except (PapelYaExiste, GrafoInvalido, OSError) as e:
                print(f"error: {e}", file=sys.stderr)
                return 1
            print(f"  congelado: {c}")
            return 0
        carpetas = sorted((almacen.raiz / "resultados").glob(f"{pr.PREFIJO}*"))
        if not carpetas:
            print("no hay ningún papel de regla: usa `forja papel-regla nuevo <grafo> --data …`")
            return 0
        fallos = 0
        for c in carpetas:
            try:
                d = pr.actualizar_papel_regla(c, almacen, reg)
            except (BarraRevisada, OSError, ValueError) as e:
                print(f"error: {c.name}: {e}", file=sys.stderr)
                fallos += 1
                continue
            n = len(d["operaciones"])
            media = sum(f["neto"] for f in d["operaciones"]) / n if n else None
            texto = (f"{c.name} ({d['simbolo']}, desde {d['inicio'][:10]}): {n} operaciones, "
                     f"media neta {_pct(media)} frente a {_pct(d.get('media_resto'))} del resto, "
                     f"acumulado {_pct(d.get('acumulado'))}, estado {d['estado']}")  # fmt: skip
            for v in d["veredictos"]:
                texto += f"; con {v['operaciones']}: p {v['p']:.4f} frente a {v['alfa']}"
            print(f"  {texto}")
    print("  Resultados sobre datos pasados.")
    return 1 if fallos else 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("papel-regla", help="papel hacia delante de una regla de un solo activo")
    p.add_argument("accion", nargs="?", choices=["nuevo"], help="nuevo: congela la regla")
    p.add_argument("grafo", nargs="?", help="con nuevo: el grafo JSON de la regla")
    p.add_argument("--data", help="con nuevo: el símbolo (p. ej. BTCUSDT)")
    p.set_defaults(func=_despachar)
