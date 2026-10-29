"""`forja datos importar | calidad | listar`."""

import argparse
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

from cli.config import raiz_almacen, raiz_dukascopy
from core.data.almacen import Almacen, DatasetExistente
from core.data.calidad import informe_calidad
from core.data.ficha import fichas_ejemplo
from core.data.formato import hash_contenido
from core.data.importar import Importado, binance, mt5
from core.data.importar.dukascopy import importar as importar_dukascopy
from core.data.importar.dukascopy import localizar
from core.data.remuestreo import TF_NS
from core.data.tiempo import Calendario
from core.flujos.backtest import asegurar_corte
from core.trials.registro import Registro


def _fecha(texto: str | None) -> datetime | None:
    return None if texto is None else datetime.fromisoformat(texto).replace(tzinfo=UTC)


def _leer_fuente(args: argparse.Namespace) -> tuple[Importado, str, str, str, str]:
    """(datos importados, símbolo, timeframe, fuente para el manifiesto, nota)."""
    if args.fuente == "dukascopy":
        if not args.simbolo:
            raise ValueError("--simbolo es obligatorio con Dukascopy")
        simbolo = args.simbolo.upper()
        carpeta, tf = localizar(raiz_dukascopy(), simbolo)
        r = importar_dukascopy(carpeta, simbolo, desde=_fecha(args.desde), hasta=_fecha(args.hasta))
        return r, simbolo, tf, "dukascopy", f"Importado de {carpeta}"
    if not args.fichero:
        raise ValueError(f"--fichero es obligatorio con {args.fuente}")
    ficheros = [Path(f) for f in args.fichero]
    if args.fuente == "mt5":
        meta = mt5.cabecera(ficheros[0])
        simbolo = (args.simbolo or meta.get("simbolo", "")).upper()
        tf = args.tf or meta.get("timeframe", "")
        if not simbolo or tf not in TF_NS:
            raise ValueError(
                "el CSV de MT5 no dice el símbolo o el timeframe: usa --simbolo y --tf"
            )
        r = mt5.importar(ficheros[0], zona_servidor=args.zona_servidor)
        servidor = re.sub(r"[^a-z0-9_.-]+", "-", meta.get("servidor", "desconocido").lower())
        return r, simbolo, tf, f"mt5:{servidor}", f"Exportado de MT5 ({args.zona_servidor})"
    if not args.simbolo or args.tf not in TF_NS:
        raise ValueError("Binance necesita --simbolo y --tf")
    r = binance.importar(ficheros)
    return r, args.simbolo.upper(), args.tf, "binance", "Klines públicos de Binance"


def importar(args: argparse.Namespace) -> int:
    try:
        r, simbolo, tf, fuente, nota = _leer_fuente(args)
    except (FileNotFoundError, ValueError) as e:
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
            fuente=fuente,
            origen=r.origen,
            calidad={f"{simbolo}/{tf}": calidad},
            nota=nota,
        )
    except DatasetExistente:
        ya = hash_contenido({(simbolo, tf): r.tabla})[:16]
        print(f"{simbolo} {tf}: ya está en el almacén como {ya}")
        return 0
    almacen.actualizar_catalogo()
    # El corte del holdout se fija al registrar el primer dataset del activo (ADR-0003).
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        corte = asegurar_corte(registro, simbolo, tf, r.tabla.column("ts").to_numpy())
    print(f"{simbolo} {tf}: dataset {m.dataset_id}, {m.filas} barras, {m.desde} a {m.hasta}")
    print(f"  holdout del activo desde {corte}")
    print(
        f"  relleno eliminado {calidad.get('barras_relleno_eliminadas', 0)}, "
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
    i.add_argument("--simbolo", help="obligatorio con Dukascopy y Binance")
    i.add_argument("--fichero", nargs="+", help="CSV de MT5, o CSV/ZIP de Binance")
    i.add_argument("--tf", help="timeframe (Binance; en MT5 sale del CSV)")
    i.add_argument(
        "--zona-servidor", default="ny+7", help="MT5: ny+7 (por defecto), eet o fijo:<horas>"
    )
    i.add_argument("--desde")
    i.add_argument("--hasta")
    i.set_defaults(func=importar)
    c = s.add_parser("calidad", help="muestra el reporte de calidad de un dataset")
    c.add_argument("dataset_id")
    c.set_defaults(func=calidad)
    s.add_parser("listar", help="lista los datasets del almacén").set_defaults(func=listar)
