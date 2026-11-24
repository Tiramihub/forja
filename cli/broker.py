"""`forja broker importar <historial.csv> --mapa <mapa.json>`: el historial de operaciones del
bróker de binarias frente a Dukascopy (plan de la fase 11, §4). Forja solo lee el fichero."""

import argparse
import sys
from pathlib import Path

from cli.config import raiz_almacen
from core.data.almacen import Almacen
from core.flujos import broker as br
from core.flujos.seguimiento import fuente_dukascopy


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{100 * x:.1f} %"


def _pb(x: float | None) -> str:
    return "—" if x is None else f"{x:.2f} pb"


def _importar(args: argparse.Namespace) -> int:
    almacen = Almacen(raiz_almacen())
    fuente = None if args.sin_descargar else fuente_dukascopy(almacen.raiz)
    try:
        carpeta, d = br.importar_historial(
            Path(args.historial),
            Path(args.mapa),
            almacen=almacen,
            fuente=fuente,
            regla=Path(args.regla) if args.regla else None,
        )
    except (br.MapaInvalido, OSError, ValueError, TypeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    c, r, a, p = d["cotizacion"], d["resultado"], d["acierto"], d["pago"]
    print(
        f"  {d['operaciones']} operaciones ({d['otc']} OTC, sin referencia), "
        f"{d['con_referencia']} con Dukascopy"
    )
    print(
        f"  cotización: desviación mediana {_pb(c['desviacion_mediana_pb'])}, absoluta "
        f"{_pb(c['desviacion_abs_mediana_pb'])} (el 95 % por debajo de "
        f"{_pb(c['desviacion_p95_pb'])}); {_pct(c['dentro_del_minuto'])} dentro del minuto"
    )
    print(f"  resultados que coinciden con Dukascopy: {_pct(r['coinciden'])} de {r['comparables']}")
    print(
        f"  pago mediano {_pct(p['mediano'])}; tu acierto {_pct(a['acierto'])} en {a['n']} "
        f"operaciones frente al {_pct(a['exigido'])} exigido (p {a['p']:.3g})"
    )
    if g := d.get("regla"):
        rs, pe, ac = g["retraso_s"], g["precio_ejercicio"], g["acierto"]
        print(
            f"  regla {g['medida']} ({g['simbolo']}, {g['vencimiento_min']} min): "
            f"{g['casadas']} de {g['senales']} señales operadas, {g['sin_casar']} operaciones "
            f"que no son de la regla"
        )
        if g["casadas"]:
            print(
                f"    retraso: mediana {rs['mediana']:.0f} s, el 90 % por debajo de "
                f"{rs['p90']:.0f} s; duración de la regla en el {_pct(g['duracion_igual'])}"
            )
        if pe["n"]:
            print(
                f"    precio de ejercicio en contra: mediana {pe['en_contra_pips_mediana']:.2f} "
                f"pips (medio diferencial de Dukascopy: {pe['medio_diferencial_pips_mediana']:.2f})"
            )
        if ac["n"]:
            print(f"    acierto en el bróker: {_pct(ac['acierto'])} en {ac['n']}")
    for aviso in d["avisos"][:5]:
        print(f"  aviso: {aviso}")
    print(f"  resultado: {carpeta / 'broker.json'}")
    print("  Resultados sobre datos pasados.")
    return 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("broker", help="compara el historial del bróker de binarias con Dukascopy")
    s = p.add_subparsers(dest="accion", required=True)
    i = s.add_parser("importar", help="lee un historial exportado (CSV) con su mapa de columnas")
    i.add_argument("historial", help="el CSV que exporta el bróker")
    i.add_argument("--mapa", required=True, help="JSON con el nombre de cada columna")
    i.add_argument(
        "--sin-descargar",
        action="store_true",
        help="no pide a Dukascopy los días que no están en el almacén",
    )
    i.add_argument(
        "--regla",
        help="carpeta de la medida de una binaria: cómo se ejecuta esa regla en el bróker",
    )
    i.set_defaults(func=_importar)
