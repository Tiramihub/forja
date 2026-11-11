"""`forja worker`: un worker remoto de la cola con Redis (plan de la fase 7, §6; ADR-0052).

Toma de Redis los trabajos de los tipos que escucha y los corre de uno en uno, con su propio
almacén (`FORJA_DATA_STORE`). Por defecto escucha los de cálculo (optimizaciones, validaciones,
GenomeLab, multi-régimen, el papel); MT5 y la paridad se quedan en el PC.
"""

import argparse
import os
import sys

from workers.cola_redis import REMOTAS, ColaRedis, trabajar
from workers.tareas import TAREAS


def _worker(args: argparse.Namespace) -> int:
    url = args.redis or os.environ.get("FORJA_REDIS_URL")
    if not url:
        print("error: falta --redis o FORJA_REDIS_URL", file=sys.stderr)
        return 1
    tipos = [t.strip() for t in args.tipos.split(",")] if args.tipos else sorted(REMOTAS)
    desconocidos = [t for t in tipos if t not in TAREAS]
    if desconocidos:
        print(f"error: tipos desconocidos: {', '.join(desconocidos)}", file=sys.stderr)
        return 1
    import redis

    cola = ColaRedis(redis.Redis.from_url(url), TAREAS)
    print(f"  worker escuchando: {', '.join(tipos)}", flush=True)
    trabajar(cola, tipos, vueltas=args.vueltas,
             al_tomar=lambda i, t: print(f"  {t} {i}", flush=True))  # fmt: skip
    return 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("worker", help="worker remoto de la cola con Redis")
    p.add_argument("--redis", help="URL de Redis (por defecto, FORJA_REDIS_URL)")
    p.add_argument(
        "--tipos", help="tipos de trabajo separados por comas (por defecto, los remotos)"
    )
    p.add_argument("--vueltas", type=int, help="parar tras N esperas (por defecto, nunca)")
    p.set_defaults(func=_worker)
