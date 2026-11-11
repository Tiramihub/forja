"""`forja importar-ea <fichero.mq5|mq4>`: un EA → grafo (§11; plan de la fase 7, §3).

La vuelta completa si el EA es de Forja; si no, los patrones de un EA simple. Lo que no entiende
sale con su línea; para eso está el Copilot (en el lienzo, «Abrir un EA»). Con `--comparar`, el EA
original y el generado pasan por el tester de MT5 y se comparan sus beneficios netos.
"""

import argparse
import sys
from datetime import date
from pathlib import Path

from core.mql.importar import importar_ea


def _leer(ruta: Path) -> str:
    datos = ruta.read_bytes()
    if datos[:2] in (b"\xff\xfe", b"\xfe\xff"):  # MetaEditor guarda a veces en UTF-16
        return datos.decode("utf-16", errors="replace")
    return datos.decode("utf-8", errors="replace")


def _importar(args: argparse.Namespace) -> int:
    ruta = Path(args.fichero)
    try:
        texto = _leer(ruta)
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    r = importar_ea(texto, ruta.stem)
    for aviso in r.avisos:
        print(f"aviso: {aviso}")
    for x in r.no_entendido:
        print(f"  línea {x.numero}: {x.motivo}: {x.texto}")
    if r.grafo is None:
        print("no sale ningún grafo", file=sys.stderr)
        return 2
    salida = Path(args.salida) if args.salida else ruta.with_suffix(".json")
    texto_grafo = r.grafo.model_dump_json(indent=2, exclude_none=True) + "\n"
    salida.write_text(texto_grafo, encoding="utf-8")
    print(f"  {r.origen}: {len(r.grafo.nodos)} nodos → {salida}")
    if not args.comparar:
        return 0
    if not (args.data and args.desde and args.hasta):
        print("error: --comparar pide --data, --desde y --hasta", file=sys.stderr)
        return 1
    from cli.config import raiz_almacen
    from core.flujos.importar import equivalencia_ea
    from core.mql.tester import ErrorTerminal

    try:
        e = equivalencia_ea(
            texto,
            r.grafo,
            args.data.upper(),
            date.fromisoformat(args.desde),
            date.fromisoformat(args.hasta),
            raiz=raiz_almacen(),
        )
    except ErrorTerminal as x:
        print(f"error: {x}", file=sys.stderr)
        return 1
    veredicto = {True: "equivalentes", False: "NO equivalentes", None: "sin informe"}
    print(
        f"  tester: original {e.neto_original}, generado {e.neto_generado} "
        f"({e.operaciones_generado} operaciones): {veredicto[e.equivalentes]}"
    )
    return 0 if e.equivalentes else 3


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("importar-ea", help="un EA .mq5/.mq4 → grafo de Forja")
    p.add_argument("fichero", help="el .mq5 o .mq4")
    p.add_argument("--salida", help="dónde escribir el grafo (por defecto, junto al EA)")
    p.add_argument(
        "--comparar", action="store_true", help="el original y el generado en el tester de MT5"
    )
    p.add_argument("--data", help="símbolo del tester (con --comparar)")
    p.add_argument("--desde", help="AAAA-MM-DD (con --comparar)")
    p.add_argument("--hasta", help="AAAA-MM-DD (con --comparar)")
    p.set_defaults(func=_importar)
