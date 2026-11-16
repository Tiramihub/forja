"""`forja banco-campana`: la campaña binaria sobre los grafos del banco (plan de la fase 15, §5).

- `matriz`: cuenta, solo con las señales, los contratos de cada combinación y escribe
  `docs/banco/matriz.json`. No mide nada. Se lanza aparte y antes de medir.
- `medir`: descubrimiento, corrección, hipótesis registradas, confirmación y candidatas. Reanudable.
- `tiempos`: cuánto tarda una regla en un activo con N reglas.
- `informe`: `docs/banco/campana-binaria.md` de la última campaña (o de `--carpeta`).
"""

import argparse
import sys
from pathlib import Path

from cli.config import raiz_almacen
from core.banco.campana import ErrorBanco
from core.data.almacen import Almacen
from core.flujos import banco_campana as fb
from core.trials.registro import Registro


def _comun(args: argparse.Namespace) -> dict[str, object]:
    return {
        "indice": Path(args.indice),
        "raiz": Path(args.raiz) if args.raiz else None,
        "activos": [a.upper() for a in args.activos] if args.activos else None,
    }


def _matriz(args: argparse.Namespace) -> int:
    almacen = Almacen(raiz_almacen())
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        mz = fb.matriz(almacen=almacen, registro=registro, salida=Path(args.salida),
                       workers=args.workers, **_comun(args))  # type: ignore[arg-type]  # fmt: skip
    medidas = mz["pruebas"]
    print(
        f"  {len(mz['filas'])} combinaciones, {medidas} se miden (mínimo {mz['minimo']} contratos)"
    )
    print(f"  huella {mz['huella'][:16]}; matriz: {args.salida}")
    return 0


def _medir(args: argparse.Namespace) -> int:
    almacen = Almacen(raiz_almacen())
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        r = fb.campana(almacen=almacen, registro=registro, matriz_ruta=Path(args.matriz),
                       workers=args.workers, **_comun(args))  # type: ignore[arg-type]  # fmt: skip
    for aviso in r.avisos:
        print(f"aviso: {aviso}")
    e = r.datos["embudo"]
    nombres = {
        "pruebas": "pruebas medidas",
        "hipotesis": "hipótesis",
        "confirmadas": "confirmadas",
        "contaminadas": "contaminadas",
        "candidatas": "candidatas",
        "solo_seguimiento": "solo seguimiento",
    }
    for k, nombre in nombres.items():
        print(f"  {e[k]:6d}  {nombre}")
    for h in r.datos["candidatas"]:
        c = h["confirmacion"]
        print(f"  {h['regla']} {h['simbolo']} {h['tf']} a {h['vencimiento']} barras "
              f"({h['estado']}): "
              f"{c['n']} contratos")  # fmt: skip
    print(f"  resultado: {r.carpeta / 'campana.json'}")
    print(f"  {fb.NOTA}")
    return 0


def _tiempos(args: argparse.Namespace) -> int:
    almacen = Almacen(raiz_almacen())
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        t = fb.tiempos(almacen=almacen, registro=registro, indice=Path(args.indice),
                       raiz=Path(args.raiz) if args.raiz else None, activo=args.activo.upper(),
                       n_reglas=args.reglas, salida=Path(args.salida))  # fmt: skip
    s = t["segundos"]
    print(
        f"  {t['reglas']} reglas en {t['activo']}: {s['total']:.1f} s "
        f"({s['por_regla']:.2f} s por regla)"
    )
    print(f"  escrito en {args.salida}")
    return 0


def _informe(args: argparse.Namespace) -> int:
    if args.carpeta:
        carpeta = Path(args.carpeta)
    else:
        hechas = sorted(
            (raiz_almacen() / "resultados").glob("banco-*/campana.json"),
            key=lambda p: p.stat().st_mtime,
        )
        if not hechas:
            raise ErrorBanco("no hay ninguna campaña del banco terminada")
        carpeta = hechas[-1].parent
    ruta = fb.escribir_informe(carpeta, Path(args.salida), Path(args.recuento),
                               Path(args.calibracion))  # fmt: skip
    print(f"  informe: {ruta}")
    return 0


def _calibrar(args: argparse.Namespace) -> int:
    from core.flujos import banco_calibracion as fc

    almacen = Almacen(raiz_almacen())
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        if args.tipo == "azar":
            az = fc.calibrar_azar(
                almacen=almacen, registro=registro, indice=Path(args.indice),
                raiz=Path(args.raiz) if args.raiz else None, matriz_ruta=Path(args.matriz),
                salida=Path(args.salida),
                activos=[a.upper() for a in args.activos] if args.activos else None,
                semillas=args.semillas, muestra=args.muestra, workers=args.workers,
            )  # fmt: skip
            print(f"  {az['pasadas_con_alguna']} de {az['semillas']} pasadas con alguna hipótesis "
                  f"confirmada o candidata (como mucho {az['maximo']}): "
                  f"{'se cumple' if az['cumple'] else 'NO se cumple'}")  # fmt: skip
        else:
            pl = fc.calibrar_plantada(
                almacen=almacen, registro=registro, matriz_ruta=Path(args.matriz),
                salida=Path(args.salida), activo=args.activo, tf=args.tf, hora=args.hora,
                repeticiones=args.repeticiones,
            )  # fmt: skip
            for f in pl["filas"]:
                print(f"  plantado {f['acierto_objetivo']:.0%} con {f['contratos']} contratos: "
                      f"{f['detectadas']} de {f['repeticiones']}")  # fmt: skip
    print(f"  escrito en {args.salida}")
    return 0


def _despachar(args: argparse.Namespace) -> int:
    try:
        return {"matriz": _matriz, "medir": _medir, "tiempos": _tiempos, "informe": _informe,
                "calibrar": _calibrar}[args.accion](args)  # fmt: skip
    except (ErrorBanco, OSError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("banco-campana", help="campaña binaria sobre los grafos del banco")
    acciones = p.add_subparsers(dest="accion", required=True)

    def comun(q: argparse.ArgumentParser, grafos: bool = True) -> None:
        q.add_argument(
            "--indice", default=str(fb.RUTA_INDICE), help="docs/banco/grafos/_indice.json"
        )
        q.add_argument("--raiz", help="carpeta a la que se refieren las rutas del índice")
        if grafos:
            q.add_argument("--activos", nargs="*", help="símbolos (por defecto, forex y oro)")
            q.add_argument("--workers", type=int, default=1, help="procesos, uno por activo")

    q = acciones.add_parser("matriz", help="fija la matriz de pruebas, sin medir")
    comun(q)
    q.add_argument("--salida", default=str(fb.RUTA_MATRIZ))
    q = acciones.add_parser("medir", help="descubrimiento, confirmación y candidatas")
    comun(q)
    q.add_argument("--matriz", default=str(fb.RUTA_MATRIZ))
    q = acciones.add_parser("tiempos", help="cuánto tarda una regla en un activo")
    comun(q, grafos=False)
    q.add_argument("--activo", required=True)
    q.add_argument("--reglas", type=int, default=20, help="número de reglas (20)")
    q.add_argument("--salida", default=str(fb.RUTA_TIEMPOS))
    q = acciones.add_parser("calibrar", help="calibración: señales al azar o ventaja plantada")
    q.add_argument("tipo", choices=["azar", "plantada"])
    comun(q)
    q.add_argument("--matriz", default=str(fb.RUTA_MATRIZ))
    q.add_argument("--salida", default=str(fb.RUTA_CALIBRACION))
    q.add_argument("--semillas", type=int, default=20, help="azar: semillas (20)")
    q.add_argument("--muestra", type=int, help="azar: filas de la matriz (por defecto, todas)")
    q.add_argument("--activo", help="plantada: activo (por defecto, el primero de la matriz)")
    q.add_argument("--tf", default="M5", help="plantada: temporalidad (M5)")
    q.add_argument("--hora", type=int, default=10, help="plantada: hora del servidor (10)")
    q.add_argument("--repeticiones", type=int, default=10, help="plantada: por celda (10)")
    q = acciones.add_parser("informe", help="escribe docs/banco/campana-binaria.md")
    q.add_argument("--carpeta", help="resultados/banco-<huella> (por defecto, la última)")
    q.add_argument("--salida", default=str(fb.RUTA_INFORME))
    q.add_argument("--recuento", default=str(fb.RUTA_RECUENTO))
    q.add_argument("--calibracion", default=str(fb.RUTA_CALIBRACION))
    p.set_defaults(func=_despachar)
