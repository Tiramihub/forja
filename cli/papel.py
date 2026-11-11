"""`forja papel`: paper trading propio (plan de la fase 7, §5).

- `forja papel <estrategia.json> --data BTCUSDT [--validacion resultados/validacion-…]`: crea una
  sesión y corre el papel (una vuelta al cerrar cada barra base) hasta el interruptor.
- `forja papel <sesión>`: sigue una sesión ya creada.
- `forja papel <sesión> --parar`: el interruptor manual (el bucle se detiene en su próxima vuelta).

Cripto, con las klines públicas de Binance. El resto de activos va por el EA en la demo de MT5 y
el watchdog (`forja vigilar`). Nunca toca una cuenta.
"""

import argparse
import sys
from pathlib import Path
from typing import Any

from cli.config import raiz_almacen
from core.graph.migrar import GrafoInvalido, cargar_fichero
from core.progreso import Progreso
from core.vivo import sesion


def lanzar_papel(args: argparse.Namespace, progreso: Progreso | None = None) -> dict[str, Any]:
    raiz = raiz_almacen()
    sid = args.sesion
    if sid.endswith(".json"):
        if not args.data:
            raise sesion.ErrorSesion("una sesión nueva necesita --data (el símbolo)")
        sid = sesion.crear(raiz, cargar_fichero(Path(sid)), args.data, capital=args.capital,
                           validacion=args.validacion)  # fmt: skip
        print(f"  sesión {sid}")
    if args.parar:
        sesion.parar(raiz, sid)
        return {"sesion": sid, "parada": True}
    sesion.reanudar(raiz, sid)
    ultimo = sesion.bucle(raiz, sid, progreso=progreso, vueltas=args.vueltas)
    estado = (ultimo or {}).get("estado") or {}
    return {"sesion": sid, "parada": False, "hasta": estado.get("hasta"),
            "balance": estado.get("balance"), "color": estado.get("color")}  # fmt: skip


def _papel(args: argparse.Namespace) -> int:
    try:
        r = lanzar_papel(args)
    except (sesion.ErrorSesion, GrafoInvalido, OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if r["parada"]:
        print(f"  interruptor activado en {r['sesion']}")
    else:
        print(f"  {r['sesion']}: hasta {r['hasta']}, balance {r['balance']}, semáforo "
              f"{r['color']}")  # fmt: skip
    return 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("papel", help="paper trading propio (cripto con Binance)")
    p.add_argument("sesion", help="id de una sesión, o el grafo JSON para crear una")
    p.add_argument("--data", help="símbolo de una sesión nueva, p. ej. BTCUSDT")
    p.add_argument("--capital", type=float, default=10_000.0)
    p.add_argument("--validacion", help="carpeta de la validación con el abanico de la deriva")
    p.add_argument("--vueltas", type=int, help="parar tras N vueltas (por defecto, nunca)")
    p.add_argument("--parar", action="store_true", help="el interruptor manual")
    p.set_defaults(func=_papel)
