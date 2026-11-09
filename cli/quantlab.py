"""`forja quantlab <grafo.json> --puerto NODO.PUERTO --data SIMBOLO` y `forja inversa ...`.

- `quantlab`: el estudio de una señal; con varios `--puerto`, el Fusionador (`--modo`, `--minimo`).
- `inversa`: los parámetros que dan señales más cerca de las barras marcadas (`--marca`, horas ISO
  de apertura de las barras, o `--marcas fichero` con una por línea).
"""

import argparse
import sys
from pathlib import Path

from cli.config import raiz_almacen
from core.data.almacen import Almacen
from core.engine.compilar import ErrorCompilacion
from core.engine.mercado import ErrorMercado
from core.flujos.backtest import ErrorBacktest
from core.flujos.quantlab import (
    ResultadoQuantLab,
    analisis_mercado,
    escaneo,
    estudio,
    inversa,
)
from core.graph.migrar import GrafoInvalido
from core.progreso import Progreso
from core.quantlab import HORIZONTES
from core.trials.registro import Registro

ERRORES = (ErrorBacktest, ErrorCompilacion, ErrorMercado, GrafoInvalido, ValueError)


def lanzar_estudio(args: argparse.Namespace, progreso: Progreso | None = None) -> ResultadoQuantLab:
    ruta = Path(args.estrategia)
    if not ruta.is_file():
        raise ErrorBacktest(f"{ruta} no existe")
    almacen = Almacen(raiz_almacen())
    horizontes = (
        tuple(int(x) for x in args.horizontes.split(",")) if args.horizontes else HORIZONTES
    )
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        return estudio(
            ruta,
            list(args.puerto),
            args.data.upper(),
            almacen=almacen,
            registro=registro,
            tf=args.tf,
            direccion=args.direccion,
            modo=args.modo,
            minimo=args.minimo,
            horizontes=horizontes,
            permutaciones=args.permutaciones,
            semilla=args.semilla,
            dataset_id=args.dataset,
            progreso=progreso,
        )


def lanzar_inversa(args: argparse.Namespace, progreso: Progreso | None = None) -> ResultadoQuantLab:
    ruta = Path(args.estrategia)
    if not ruta.is_file():
        raise ErrorBacktest(f"{ruta} no existe")
    marcas = list(args.marca or [])
    if args.marcas:
        marcas += [
            x.strip() for x in Path(args.marcas).read_text("utf-8").splitlines() if x.strip()
        ]
    if not marcas:
        raise ErrorBacktest("hace falta al menos una marca (--marca o --marcas)")
    almacen = Almacen(raiz_almacen())
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        return inversa(
            ruta,
            args.puerto,
            args.data.upper(),
            marcas,
            almacen=almacen,
            registro=registro,
            tf=args.tf,
            tolerancia=args.tolerancia,
            presupuesto=args.presupuesto,
            semilla=args.semilla,
            dataset_id=args.dataset,
            progreso=progreso,
        )


def lanzar_mercado(args: argparse.Namespace, progreso: Progreso | None = None) -> ResultadoQuantLab:
    almacen = Almacen(raiz_almacen())
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        return analisis_mercado(
            args.data.upper(),
            args.tf,
            almacen=almacen,
            registro=registro,
            dataset_id=args.dataset,
            progreso=progreso,
        )


def lanzar_escaner(args: argparse.Namespace, progreso: Progreso | None = None) -> ResultadoQuantLab:
    almacen = Almacen(raiz_almacen())
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        return escaneo(
            args.data.upper(),
            args.tf,
            almacen=almacen,
            registro=registro,
            barras=args.barras,
            dataset_id=args.dataset,
            progreso=progreso,
        )


def _escaner(args: argparse.Namespace) -> int:
    try:
        r = lanzar_escaner(args)
    except ERRORES as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    for aviso in r.avisos:
        print(f"aviso: {aviso}")
    for f in r.datos["familias"]:
        m = f["metricas"]
        marca = f" [{f['marca']}]" if f["marca"] else ""
        print(
            f"  {f['nombre']}{marca}: {m['numero']} operaciones, PF {m['profit_factor']}, "
            f"Sharpe {m['sharpe']}, DD {m['max_dd_pct']}"
        )
    print(f"  resultado: {r.carpeta / 'escaner.json'}")
    return 0


def _congelar(args: argparse.Namespace) -> int:
    """Congela los nodos de IA del grafo y escribe el grafo congelado, listo para exportar."""
    from core.flujos.ia import congelar_grafo
    from core.graph.migrar import cargar_fichero

    ruta = Path(args.estrategia)
    almacen = Almacen(raiz_almacen())
    try:
        with Registro(almacen.raiz / "forja.sqlite") as registro:
            g, resumen = congelar_grafo(
                cargar_fichero(ruta),
                args.data.upper(),
                almacen=almacen,
                registro=registro,
                tf=args.tf,
            )
    except ERRORES as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    salida = Path(args.salida) if args.salida else ruta.with_name(f"{ruta.stem}-congelado.json")
    salida.write_text(g.model_dump_json(indent=2, exclude_none=True) + chr(10), encoding="utf-8")
    for nodo, r in resumen.items():
        if isinstance(r, dict):
            print(f"  {nodo}: {r['tipo']} con {r['muestras']} muestras")
    print(f"  datos hasta el corte del holdout ({resumen['corte']}); grafo congelado: {salida}")
    return 0


def _mercado(args: argparse.Namespace) -> int:
    try:
        r = lanzar_mercado(args)
    except ERRORES as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    d = r.datos
    print(
        f"{d['patrones_mirados']} patrones mirados en {d['simbolo']} {d['timeframe']}: "
        f"{d['estables_y_significativos']} significativos y estables"
    )
    for s in d["secciones"]:
        print(f"  {s['titulo']}: {s['resumen']}")
    print(f"  resultado: {r.carpeta / 'mercado.json'}")
    return 0


def _estudio(args: argparse.Namespace) -> int:
    try:
        r = lanzar_estudio(args)
    except ERRORES as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    for aviso in r.avisos:
        print(f"aviso: {aviso}")
    e = r.datos["estudio"]
    print(
        f"prueba {r.prueba_ids[0]}: {e['contexto']['senales']} señales; veredicto {e['veredicto']}"
    )
    for h in e["horizontes"]:
        s = h["senal"]
        if not s["n"]:
            continue
        print(
            f"  {h['barras']:>3} barras: acierto {100 * s['acierto']:.1f} % (base "
            f"{100 * h['base_acierto']:.1f} %), ventaja {100 * h['ventaja']:+.3f} %, "
            f"p {h['p']:.3f}"
        )
    print(
        f"  p corregido {e['p_corregido']:.3f} con {e['n_variantes']} variantes; "
        f"Edge Score {e['edge_score']}"
    )
    for linea in e["explicacion"]:
        print(f"  {linea}")
    print(f"  resultado: {r.carpeta / 'estudio.json'}")
    return 0


def _inversa(args: argparse.Namespace) -> int:
    try:
        r = lanzar_inversa(args)
    except ERRORES as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    d = r.datos
    print(f"{d['probadas']} combinaciones probadas ({d['pruebas_en_familia']} en la familia)")
    for c in d["mejores"]:
        print(
            f"  F1 {c['f1']:.2f} (precisión {c['precision']:.2f}, exhaustividad "
            f"{c['exhaustividad']:.2f}, {c['senales']} señales): {c['params']}"
        )
    print(f"  resultado: {r.carpeta / 'inversa.json'}")
    return 0


def _comunes(p: argparse.ArgumentParser) -> None:
    p.add_argument("estrategia", help="grafo JSON con la señal")
    p.add_argument("--data", required=True, help="símbolo, p. ej. XAUUSD")
    p.add_argument("--tf", help="timeframe (por defecto, el del grafo)")
    p.add_argument("--dataset", help="dataset_id (por defecto, el más reciente del símbolo)")
    p.add_argument("--semilla", type=int, default=0)


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("quantlab", help="estudia qué pasa tras una señal, frente a la tasa base")
    _comunes(p)
    p.add_argument(
        "--puerto",
        action="append",
        required=True,
        help="nodo.puerto de la señal; varios para fusionarlas",
    )
    p.add_argument("--direccion", choices=["largo", "corto"], default="largo")
    p.add_argument("--modo", choices=["todas", "alguna", "votos"], default="todas")
    p.add_argument("--minimo", type=int, default=2, help="votos necesarios en el modo votos")
    p.add_argument("--horizontes", help="barras, separadas por comas (por defecto 1,5,10,20)")
    p.add_argument("--permutaciones", type=int, default=1000)
    p.set_defaults(func=_estudio)

    p = sub.add_parser("congelar", help="congela los nodos de IA de un grafo para exportarlo")
    p.add_argument("estrategia", help="grafo JSON con nodos de IA")
    p.add_argument("--data", required=True, help="símbolo con el que se entrena")
    p.add_argument("--tf", help="timeframe (por defecto, el del grafo)")
    p.add_argument("--salida", help="dónde escribir el grafo congelado")
    p.set_defaults(func=_congelar)

    p = sub.add_parser("escaner", help="las 8 familias de estrategia sobre las últimas barras")
    p.add_argument("--data", required=True, help="símbolo, p. ej. XAUUSD")
    p.add_argument("--tf", default="H1", help="timeframe (H1 por defecto)")
    p.add_argument("--barras", type=int, default=2000, help="últimas barras antes del corte")
    p.add_argument("--dataset", help="dataset_id (por defecto, el más reciente del símbolo)")
    p.set_defaults(func=_escaner)

    p = sub.add_parser("mercado", help="radiografía de un activo: dónde hay ineficiencias")
    p.add_argument("--data", required=True, help="símbolo, p. ej. XAUUSD")
    p.add_argument("--tf", default="H1", help="timeframe (H1 por defecto)")
    p.add_argument("--dataset", help="dataset_id (por defecto, el más reciente del símbolo)")
    p.set_defaults(func=_mercado)

    p = sub.add_parser(
        "inversa", help="busca los parámetros que dan señales en las barras marcadas"
    )
    _comunes(p)
    p.add_argument("--puerto", required=True, help="nodo.puerto de la señal")
    p.add_argument("--marca", action="append", help="hora ISO de apertura de una barra marcada")
    p.add_argument("--marcas", help="fichero con una marca por línea")
    p.add_argument("--tolerancia", type=int, default=2, help="barras de margen")
    p.add_argument("--presupuesto", type=int, default=200, help="combinaciones como máximo")
    p.set_defaults(func=_inversa)
