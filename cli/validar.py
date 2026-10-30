"""`forja validar <estrategia.json> --data SIMBOLO --tf TF` (capas 1-8 y el preveredicto) y
`forja examen <carpeta de la validación>` (el holdout, una sola vez)."""

import argparse
import json
import os
import sys
from pathlib import Path

from cli.config import raiz_almacen
from core.data.almacen import Almacen
from core.engine.compilar import ErrorCompilacion
from core.engine.mercado import ErrorMercado
from core.engine.motor import Config
from core.flujos.backtest import ErrorBacktest
from core.flujos.validar import examinar_en_almacen, validar_en_almacen
from core.graph.migrar import GrafoInvalido
from core.trials.registro import HoldoutNoAbierto, HoldoutYaAbierto, Registro
from core.validate.config import ConfigValidacion
from core.validate.examen import ExamenNoPermitido
from core.validate.veredicto import NOMBRES

ERRORES = (
    ErrorBacktest,
    ErrorCompilacion,
    ErrorMercado,
    GrafoInvalido,
    ExamenNoPermitido,
    HoldoutNoAbierto,
    HoldoutYaAbierto,
    ValueError,
)


def _config(ruta: str | None, rapida: bool) -> ConfigValidacion:
    if ruta:
        return ConfigValidacion.model_validate(json.loads(Path(ruta).read_text(encoding="utf-8")))
    return ConfigValidacion.rapida() if rapida else ConfigValidacion()


def validar(args: argparse.Namespace) -> int:
    ruta = Path(args.estrategia)
    if not ruta.is_file():
        print(f"error: {ruta} no existe", file=sys.stderr)
        return 2
    almacen = Almacen(raiz_almacen())
    comando = ["forja", "validar", args.estrategia, "--data", args.data]
    for opcion in ("tf", "dataset", "config", "activos"):
        if getattr(args, opcion) is not None:
            comando += [f"--{opcion}", str(getattr(args, opcion))]
    comando += ["--semilla", str(args.semilla)] + (["--rapida"] if args.rapida else [])
    try:
        with Registro(almacen.raiz / "forja.sqlite") as registro:
            v = validar_en_almacen(
                ruta,
                args.data.upper(),
                args.tf,
                almacen=almacen,
                registro=registro,
                config=_config(args.config, args.rapida),
                motor=Config(),
                semilla=args.semilla,
                procesos=args.procesos or max(1, (os.cpu_count() or 2) // 2),
                dataset_id=args.dataset,
                activos=[a.strip().upper() for a in args.activos.split(",")]
                if args.activos
                else None,
                comando=comando,
            )
    except ERRORES as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    for aviso in v.avisos:
        print(f"aviso: {aviso}")
    inf = v.informe
    print(f"Preveredicto: {NOMBRES[inf.veredicto]}")
    for c in inf.capas:
        print(f"  {c.nombre:<17} {c.estado:<12} {c.explicacion}")
    print(f"\n{inf.explicacion}")
    print(f"  reporte: {v.carpeta / 'reporte.html'}")
    if inf.veredicto != "rechazado":
        print(f"  examen (una sola vez): forja examen {v.carpeta}")
    return 0


def examinar(args: argparse.Namespace) -> int:
    carpeta = Path(args.validacion)
    if not (carpeta / "informe.json").is_file():
        print(f"error: {carpeta} no es una carpeta de validación", file=sys.stderr)
        return 2
    almacen = Almacen(raiz_almacen())
    try:
        with Registro(almacen.raiz / "forja.sqlite") as registro:
            ex = examinar_en_almacen(carpeta, almacen=almacen, registro=registro, motor=Config())
    except ERRORES as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    r = ex.resultado
    print(f"Holdout abierto (apertura {r.aperturas} del activo).")
    for c in r.criterios:
        print(f"  {c.nombre:<28} {c.estado:<9} {c.explicacion}")
    print(f"Veredicto final: {NOMBRES[r.veredicto]}")
    print(f"\n{r.explicacion}")
    print(f"  resultado: {carpeta / 'examen.json'}")
    return 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("validar", help="suite de validación (capas 1-8): deja un preveredicto")
    p.add_argument("estrategia", help="grafo JSON")
    p.add_argument("--data", required=True, help="símbolo, p. ej. XAUUSD")
    p.add_argument("--tf", help="timeframe (por defecto, el del grafo)")
    p.add_argument("--dataset", help="dataset_id (por defecto, el más reciente del símbolo)")
    p.add_argument("--config", help="JSON con la ConfigValidacion (umbrales y tamaños)")
    p.add_argument(
        "--activos",
        help="activos del multiactivo, separados por comas (por defecto, los de su clase en "
        "el almacén)",
    )
    p.add_argument(
        "--rapida", action="store_true", help="configuración reducida: para probar, no para decidir"
    )
    p.add_argument("--semilla", type=int, default=0)
    p.add_argument(
        "--procesos", type=int, help="por defecto, los núcleos físicos (la mitad de los lógicos)"
    )
    p.set_defaults(func=validar)
    e = sub.add_parser("examen", help="abre el holdout una sola vez y da el veredicto final")
    e.add_argument("validacion", help="carpeta de resultados de `forja validar`")
    e.set_defaults(func=examinar)
