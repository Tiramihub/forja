"""`forja seguimiento`: una regla binaria medida hacia delante (plan de la fase 11, §3).

- `forja seguimiento nuevo <carpeta binaria-…>` la congela en el final de los datos del almacén.
- `forja seguimiento [--hasta AAAA-MM-DD]` trae los días nuevos de Dukascopy de cada regla que se
  sigue y la mide con su prueba de Wald.
"""

import argparse
import sys
from datetime import date
from pathlib import Path
from typing import Any

from cli.config import raiz_almacen
from core.binarias.seguimiento import ALFA, TOPE
from core.data.almacen import Almacen
from core.data.descargar import DiscoInsuficiente, ErrorDescarga
from core.flujos import seguimiento as sg
from core.trials.registro import Registro

ESTADOS = {"en_curso": "en curso", "superado": "superado", "rechazado": "rechazado"}


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{100 * x:.1f} %"


def _linea(d: dict[str, Any]) -> str:
    e, w = d["estado"], d["wald"]
    acierto = _pct(e["aciertos"] / e["n"]) if e["n"] else "—"
    lado = "largo" if d["direccion"] > 0 else "corto"
    texto = (
        f"{d['simbolo']} {d['tf']} {lado} a {d['vencimiento']} barras: {ESTADOS[e['veredicto']]}, "
        f"{e['n']} contratos desde {d['congelado'][:10]}, acierto {acierto} "
        f"(sin ventaja {_pct(w['p0'])}, con ventaja {_pct(w['p1'])})"
    )
    if e["decidido_en"]:
        texto += f"; decidido en el contrato {e['decidido_en']}"
    if d["anomalos"]:
        texto += f"; {d['anomalos']} fuera por spread anómalo"
    if (g := d.get("degradada")) and g["n"]:
        texto += (
            f"; con {g['retraso_min']} min de retraso y medio diferencial, {_pct(g['acierto'])}"
        )
    return texto


def _nuevo(args: argparse.Namespace) -> int:
    almacen = Almacen(raiz_almacen())
    try:
        with Registro(almacen.raiz / "forja.sqlite") as registro:
            r = sg.nuevo_seguimiento(
                Path(args.carpeta), almacen=almacen, registro=registro, alfa=args.alfa,
                tope=args.tope,
            )  # fmt: skip
    except (sg.SeguimientoYaExiste, OSError, KeyError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"  {_linea(r.datos)}")
    print(f"  carpeta: {r.carpeta}")
    print("  Resultados sobre datos pasados.")
    return 0


def _actualizar(args: argparse.Namespace) -> int:
    almacen = Almacen(raiz_almacen())
    carpetas = sg.seguimientos(almacen)
    if not carpetas:
        print("no se sigue ninguna regla: usa `forja seguimiento nuevo <carpeta binaria-…>`")
        return 0
    hasta = date.fromisoformat(args.hasta) if args.hasta else None
    fallos = 0
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        for c in carpetas:
            try:
                r = sg.actualizar_seguimiento(
                    c,
                    almacen=almacen,
                    registro=registro,
                    fuente=sg.fuente_dukascopy(almacen.raiz),
                    hasta=hasta,
                )
            except (OSError, KeyError, ValueError, ErrorDescarga, DiscoInsuficiente) as e:
                # Un fallo de la descarga no para los demás seguimientos.
                print(f"error: {c.name}: {e}", file=sys.stderr)
                fallos += 1
                continue
            print(f"  {_linea(r.datos)}")
    print("  Resultados sobre datos pasados.")
    return 1 if fallos else 0


def _despachar(args: argparse.Namespace) -> int:
    return _nuevo(args) if args.accion == "nuevo" else _actualizar(args)


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("seguimiento", help="mide reglas binarias con los datos que llegan después")
    p.add_argument("accion", nargs="?", choices=["nuevo"], help="nuevo: congela una regla")
    p.add_argument("carpeta", nargs="?", help="con nuevo: la carpeta binaria-… de la regla")
    p.add_argument("--hasta", help="AAAA-MM-DD exclusivo; por defecto, hoy")
    p.add_argument("--alfa", type=float, default=ALFA, help="con nuevo: nivel de error (0,05)")
    p.add_argument("--tope", type=int, default=TOPE, help="con nuevo: contratos como mucho (800)")
    p.set_defaults(func=_despachar)
