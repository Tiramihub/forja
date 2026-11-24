"""`forja papel-cartera`: el papel hacia delante de la cartera de cripto (ADR-0068).

- `forja papel-cartera nuevo`: congela la configuración del plan y fija el primer lunes medido.
- `forja papel-cartera`: baja las velas D1 cerradas de Binance de cada papel y lo pone al día.
"""

import argparse
import sys
from typing import Any

from cli.config import raiz_almacen
from core.data.almacen import Almacen
from core.flujos import papel_cartera as pc
from core.trials.registro import Registro


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{100 * x:.2f} %"


def _linea(d: dict[str, Any]) -> str:
    s = d["semanas"]
    acum = 1.0
    for f in s:
        acum *= 1.0 + f["neto"]
    texto = (f"desde {d['inicio'][:10]}: {len(s)} semanas, neto acumulado {_pct(acum - 1.0)}, "
             f"estado {d['estado']}")  # fmt: skip
    for v in d["veredictos"]:
        texto += (f"; semana {v['semana']}: p {v['p']:.4f} frente a {v['alfa']} "
                  f"({'verificada' if v['verificada'] else 'no'})")  # fmt: skip
    if d.get("reto_fxify"):
        texto += f"; reto FXIFY con el camino real (D1, optimista): {d['reto_fxify']}"
    return texto


def _despachar(args: argparse.Namespace) -> int:
    almacen = Almacen(raiz_almacen())
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        if args.accion == "nuevo":
            try:
                c = pc.nuevo_papel(almacen, reg)
            except pc.PapelYaExiste as e:
                print(f"error: {e}", file=sys.stderr)
                return 1
            print(f"  congelado: {c}")
            return 0
        carpetas = sorted((almacen.raiz / "resultados").glob(f"{pc.PREFIJO}*"))
        if not carpetas:
            print("no hay ningún papel: usa `forja papel-cartera nuevo`")
            return 0
        fallos = 0
        for c in carpetas:
            try:
                d = pc.actualizar_papel(c, almacen, reg)
            except (pc.BarraRevisada, OSError, ValueError) as e:
                print(f"error: {c.name}: {e}", file=sys.stderr)
                fallos += 1
                continue
            print(f"  {c.name}: {_linea(d)}")
    print("  Resultados sobre datos pasados.")
    return 1 if fallos else 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("papel-cartera", help="papel hacia delante de la cartera de cripto")
    p.add_argument("accion", nargs="?", choices=["nuevo"], help="nuevo: congela el papel")
    p.set_defaults(func=_despachar)
