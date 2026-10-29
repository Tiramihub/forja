"""`forja datos importar | calidad | listar`."""

import argparse
import json
import sys
from datetime import UTC, datetime

from cli.config import raiz_almacen, raiz_dukascopy
from core.data.almacen import Almacen, DatasetExistente
from core.data.calidad import informe_calidad
from core.data.ficha import fichas_ejemplo
from core.data.formato import hash_contenido
from core.data.importar.dukascopy import importar as importar_dukascopy
from core.data.importar.dukascopy import localizar
from core.data.remuestreo import TF_NS
from core.data.tiempo import Calendario


def _fecha(texto: str | None) -> datetime | None:
    return None if texto is None else datetime.fromisoformat(texto).replace(tzinfo=UTC)


def importar(args: argparse.Namespace) -> int:
    if args.fuente != "dukascopy":
        print(f"error: la fuente {args.fuente} se importa desde la fase 2", file=sys.stderr)
        return 2
    simbolo = args.simbolo.upper()
    try:
        carpeta, tf = localizar(raiz_dukascopy(), simbolo)
        r = importar_dukascopy(carpeta, simbolo, desde=_fecha(args.desde), hasta=_fecha(args.hasta))
    except FileNotFoundError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    ficha = fichas_ejemplo().get(simbolo)
    cal = Calendario(ficha.zona_sesion, ficha.cierre_diario) if ficha else Calendario()
    calidad = informe_calidad(
        r.tabla, paso_ns=TF_NS[tf], calendario=cal, punto=ficha.punto if ficha else None
    )
    calidad.update(r.informe)
    almacen = Almacen(raiz_almacen())
    try:
        m = almacen.escribir(
            {(simbolo, tf): r.tabla},
            fuente="dukascopy",
            origen=r.origen,
            calidad={f"{simbolo}/{tf}": calidad},
            nota=f"Importado de {carpeta}",
        )
    except DatasetExistente:
        ya = hash_contenido({(simbolo, tf): r.tabla})[:16]
        print(f"{simbolo} {tf}: ya está en el almacén como {ya}")
        return 0
    almacen.actualizar_catalogo()
    print(f"{simbolo} {tf}: dataset {m.dataset_id}, {m.filas} barras, {m.desde} a {m.hasta}")
    print(
        f"  relleno eliminado {calidad['barras_relleno_eliminadas']}, "
        f"huecos {calidad['huecos']['numero']}, cobertura {calidad['cobertura_pct']} %"
    )
    return 0


def calidad(args: argparse.Namespace) -> int:
    almacen = Almacen(raiz_almacen())
    if not almacen.existe(args.dataset_id):
        print(f"error: no existe el dataset {args.dataset_id}", file=sys.stderr)
        return 2
    print(json.dumps(almacen.calidad(args.dataset_id), indent=2, ensure_ascii=False))
    return 0


def listar(_: argparse.Namespace) -> int:
    for m in Almacen(raiz_almacen()).listar():
        simbolos = ",".join(m.simbolos)
        tfs = ",".join(m.timeframes)
        rango = f"{m.desde} a {m.hasta}"
        print(f"{m.dataset_id}  {m.fuente:10s} {simbolos:12s} {tfs:6s} {rango}  {m.filas}")
    return 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("datos", help="importar y revisar datos")
    s = p.add_subparsers(dest="accion", required=True)
    i = s.add_parser("importar", help="importa un símbolo al almacén")
    i.add_argument("--fuente", required=True, choices=["dukascopy", "mt5", "binance"])
    i.add_argument("--simbolo", required=True)
    i.add_argument("--desde")
    i.add_argument("--hasta")
    i.set_defaults(func=importar)
    c = s.add_parser("calidad", help="muestra el reporte de calidad de un dataset")
    c.add_argument("dataset_id")
    c.set_defaults(func=calidad)
    s.add_parser("listar", help="lista los datasets del almacén").set_defaults(func=listar)
