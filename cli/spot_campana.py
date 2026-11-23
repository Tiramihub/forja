"""`forja spot-campana`: la campaña spot de la fase 17 (plan §5 a §7, ADR-0063).

- `matriz`: fija las 416 combinaciones, los tramos, lo «ya mirado» y los parámetros del registro
  previo en `docs/spot/matriz.json`. No mide nada. Se commitea antes de medir. Con `--rehacer`, y
  solo si la fijada es de una versión anterior del método de medida, la guarda en `anteriores/`.
- `tiempos`: mide 20 combinaciones y extrapola (`docs/spot/tiempos.json`).
- `calibrar`: el nulo barajado y el efecto plantado sobre el descubrimiento partido
  (`docs/spot/calibracion.json`); `--repeticion` es la vuelta única con semillas nuevas.
- `descubrir`: las 416 en el descubrimiento, filtros, Benjamini-Hochberg, propuesta de cartera e
  informe para elegir (`docs/spot/descubrimiento.{json,md}`).
- `elegir`: la lista de Adrián (o `propuesta`) en `docs/spot/eleccion.json`, que hay que commitear.
- `confirmar`: una sola vez; se niega sin la elección commiteada o si ya hay un resultado.
- `informe`: `docs/spot/campana-spot.md`.

Con `--fase 18` (por defecto 17) son los mismos pasos de la segunda campaña, en D1: siete carteras
(una por hipótesis) en `docs/spot18/`. `matriz` lee `docs/spot18/numeros.json` (lo «ya mirado» y el
inicio fiable); `elegir` admite una sola hipótesis (`H3`) o `ninguna`; `confirmar` mide la cartera
con el swap de la ficha y con swap cero. Una matriz de la fase 18 ya lo dice: los demás pasos
leen la fase de ella.

Todo reanudable. Nada abre el holdout.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from cli.config import raiz_almacen
from core.banco.campana_spot import ErrorSpot
from core.data.almacen import Almacen
from core.flujos import spot_campana as fs
from core.trials.registro import Registro

ERRORES = (ErrorSpot, OSError, KeyError)

# Para cada acción, qué opción es qué fichero de `fs.RUTAS[fase]`: se rellena si no se dio.
RUTAS_DE_ACCION: dict[str, dict[str, str]] = {
    "matriz": {"salida": "matriz"},
    "tiempos": {"matriz": "matriz", "salida": "tiempos"},
    "calibrar": {"matriz": "matriz", "salida": "calibracion"},
    "descubrir": {
        "matriz": "matriz", "salida": "descubrimiento", "salida_md": "descubrimiento_md",
    },
    "elegir": {
        "matriz": "matriz", "descubrimiento": "descubrimiento", "salida": "eleccion",
        "confirmacion": "confirmacion",
    },
    "confirmar": {
        "matriz": "matriz", "descubrimiento": "descubrimiento", "eleccion": "eleccion",
        "salida": "confirmacion",
    },
    "informe": {"matriz": "matriz", "salida": "informe"},
}  # fmt: skip


def _rutas_por_defecto(args: argparse.Namespace) -> None:
    for opcion, clave in RUTAS_DE_ACCION.get(args.accion, {}).items():
        if getattr(args, opcion, None) is None:
            setattr(args, opcion, str(fs.RUTAS[int(args.fase)][clave]))


def _matriz(args: argparse.Namespace) -> int:
    almacen = Almacen(raiz_almacen())
    inicios = dict(x.split("=", 1) for x in (args.inicio or []))
    parametros = json.loads(Path(args.parametros).read_text("utf-8")) if args.parametros else None
    avisos: list[str] = []
    if args.fase == 18:
        return _matriz_d1(args, almacen, inicios, parametros, avisos)
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        mz = fs.matriz(
            almacen=almacen, registro=registro, salida=Path(args.salida),
            activos=args.activos, inicios={k.upper(): v for k, v in inicios.items()},
            parametros=parametros, entradas=args.entradas,
            confirmacion_desde=args.confirmacion_desde, rehacer=args.rehacer, avisos=avisos,
        )  # fmt: skip
    for a in avisos:
        print(f"  AVISO: {a}")
    t = mz["totales"]
    print(f"  {t['combinaciones']} combinaciones, {t['ya_miradas']} «ya mirada»")
    for a, x in mz["tramos"].items():
        antes = x["inicio"] < x["primer_ts"][:10]
        aviso = " (el inicio es anterior al primer dato)" if antes else ""
        print(f"  {a}: {x['inicio']} a {x['confirmacion']['desde']} (descubrimiento), "
              f"hasta {x['confirmacion']['hasta']} (confirmación){aviso}")  # fmt: skip
    print(f"  hash {mz['hash'][:16]}; matriz: {args.salida}")
    print("  Commitea la matriz antes de medir.")
    return 0


def _matriz_d1(
    args: argparse.Namespace,
    almacen: Almacen,
    inicios: dict[str, str],
    parametros: dict[str, Any] | None,
    avisos: list[str],
) -> int:
    from core.flujos import spot_d1

    with Registro(almacen.raiz / "forja.sqlite") as registro:
        mz = spot_d1.matriz_d1(
            almacen=almacen, registro=registro, salida=Path(args.salida), activos=args.activos,
            inicios={k.upper(): v for k, v in inicios.items()}, parametros=parametros,
            hipotesis=args.hipotesis, confirmacion_desde=args.confirmacion_desde,
            numeros_ruta=Path(args.numeros) if args.numeros else None,
            exigir_numeros=args.exigir_numeros, avisos=avisos,
        )  # fmt: skip
    for a in avisos:
        print(f"  AVISO: {a}")
    t = mz["totales"]
    print(f"  {t['pruebas']} carteras, {t['combinaciones']} combinaciones, "
          f"{t['ya_miradas']} «ya mirada», {t['poco_fiables']} poco fiables, "
          f"{t['sin_descubrimiento']} sin descubrimiento")  # fmt: skip
    for a, x in mz["tramos"].items():
        d = x["descubrimiento"]
        tramo = "sin descubrimiento" if d is None else f"{d['desde']} a {d['hasta']}"
        print(f"  {a}: {tramo} (descubrimiento), {x['confirmacion']['desde']} a "
              f"{x['confirmacion']['hasta']} (confirmación)")  # fmt: skip
    print(f"  hash {mz['hash'][:16]}; matriz: {args.salida}")
    print("  Commitea la matriz antes de medir.")
    return 0


def _tiempos(args: argparse.Namespace) -> int:
    r = fs.tiempos(almacen=Almacen(raiz_almacen()), matriz_ruta=Path(args.matriz),
                   salida=Path(args.salida), workers=args.workers)  # fmt: skip
    s, e = r["segundos_por_combinacion"], r["descubrimiento_estimado_s"]
    print(f"  {r['combinaciones_medidas']} combinaciones: {s['media']:.1f} s de media")
    print(f"  descubrimiento estimado: {e['secuencial'] / 3600:.1f} h secuencial, "
          f"{e['8_trabajadores'] / 3600:.1f} h con 8; calibración: "
          f"{r['calibracion_estimada_s'] / 3600:.1f} h")  # fmt: skip
    print(f"  escrito en {args.salida}")
    return 0


def _calibrar(args: argparse.Namespace) -> int:
    r = fs.calibrar(almacen=Almacen(raiz_almacen()), matriz_ruta=Path(args.matriz),
                    salida=Path(args.salida), workers=args.workers,
                    repeticion=args.repeticion)  # fmt: skip
    it = r["intentos"][-1]
    if r.get("fase") == 18:
        for h, x in it["hipotesis"].items():
            ruido = "; ruido: pocos datos" if x["ruido_por_pocos_datos"] else ""
            print(f"  {h}: rechazo a 0,01 {x['rechazo_001']:.1%}, a 0,05 {x['rechazo_005']:.1%}, "
                  f"KS p = {x['ks_p']:.3f} ({'pasa' if x['pasa'] else 'NO'}){ruido}")  # fmt: skip
        print(f"  estado: {r['estado']}")
        print(f"  escrito en {args.salida}")
        return 0
    sv = it["sin_ventaja"]
    print(f"  sin ventaja: KS p = {sv['ks_p']:.3f} ({'pasa' if sv['pasa'] else 'NO pasa'}); "
          f"estado: {r['estado']}")  # fmt: skip
    for f in it["con_ventaja"]:
        print(f"  efecto {f['efecto']:g}: elige {f['elegidas_medias']:.1f}, Sharpe de la cartera "
              f"{f['sharpe_medio']:.2f}, detecta {f['detecta']:.0%}")  # fmt: skip
    print(f"  escrito en {args.salida}")
    return 0


def _descubrir(args: argparse.Namespace) -> int:
    d = fs.descubrir(almacen=Almacen(raiz_almacen()), matriz_ruta=Path(args.matriz),
                     salida=Path(args.salida), salida_md=Path(args.salida_md),
                     workers=args.workers)  # fmt: skip
    e = d["embudo"]
    if d.get("fase") == 18:
        print(f"  {e['carteras']} carteras, {e['spread_x15']} candidatas")
    else:
        print(f"  {e['combinaciones']} combinaciones, {e['spread_x15']} candidatas; propuesta: "
              f"{len(d['propuesta']['ids'])} componentes")  # fmt: skip
    print(f"  informe para elegir: {args.salida_md}")
    return 0


def _elegir(args: argparse.Namespace) -> int:
    el = fs.elegir(almacen=Almacen(raiz_almacen()), matriz_ruta=Path(args.matriz),
                   componentes=args.componentes, descubrimiento_ruta=Path(args.descubrimiento),
                   salida=Path(args.salida), confirmacion_ruta=Path(args.confirmacion))  # fmt: skip
    if el.get("fase") == 18:
        print(f"  hipótesis elegida: {el['hipotesis'] or 'ninguna'}")
    for c in el["componentes"]:
        marca = "  (ya mirada)" if c["ya_mirada"] else ""
        print(f"  {c['id']}  factor {c['factor_riesgo']:.3f}{marca}")
    for a in el["avisos"]:
        print(f"  aviso: {a['texto']}")
    print(f"  elección: {args.salida} (hash {el['hash'][:16]}). Commitéala antes de confirmar.")
    return 0


def _confirmar(args: argparse.Namespace) -> int:
    almacen = Almacen(raiz_almacen())
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        c = fs.confirmar(
            almacen=almacen, registro=registro, matriz_ruta=Path(args.matriz),
            descubrimiento_ruta=Path(args.descubrimiento), eleccion_ruta=Path(args.eleccion),
            salida=Path(args.salida), repo=Path(args.repo), segundo_uso=args.segundo_uso,
            workers=args.workers,
        )  # fmt: skip
    pu = c["puertas"]
    print(f"  contraste (puerta): p = {c['p_contraste_p1a']:.4f}; "
          f"Sharpe {c['sharpe_confirmacion']:.2f}")  # fmt: skip
    print(f"  P1-a: {'sí' if pu['p1a'] else 'no'}; P1-b: {'sí' if pu['p1b'] else 'no'} "
          f"({pu['estado']})")  # fmt: skip
    print(f"  resultado: {args.salida}")
    print("  Resultados sobre datos pasados.")
    return 0


def _informe(args: argparse.Namespace) -> int:
    r = fs.RUTAS[int(args.fase)]  # los demás ficheros, los de la fase
    ruta = fs.escribir_informe(
        matriz_ruta=Path(args.matriz),
        salida=Path(args.salida),
        tiempos_ruta=r["tiempos"],
        calibracion_ruta=r["calibracion"],
        descubrimiento_ruta=r["descubrimiento"],
        eleccion_ruta=r["eleccion"],
        confirmacion_ruta=r["confirmacion"],
    )
    print(f"  informe: {ruta}")
    return 0


def _despachar(args: argparse.Namespace) -> int:
    try:
        _rutas_por_defecto(args)
        return {"matriz": _matriz, "tiempos": _tiempos, "calibrar": _calibrar,
                "descubrir": _descubrir, "elegir": _elegir, "confirmar": _confirmar,
                "informe": _informe}[args.accion](args)  # fmt: skip
    except ERRORES as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("spot-campana", help="campaña spot de la fase 17 (cartera como una cuenta)")
    acciones = p.add_subparsers(dest="accion", required=True)

    def comun(q: argparse.ArgumentParser, workers: bool = True) -> None:
        q.add_argument("--matriz", default=None)
        q.add_argument("--fase", type=int, choices=(17, 18), default=17)
        if workers:
            q.add_argument("--workers", type=int, default=1, help="procesos, uno por activo")

    q = acciones.add_parser("matriz", help="fija la matriz y los parámetros, sin medir")
    q.add_argument("--fase", type=int, choices=(17, 18), default=17)
    q.add_argument("--salida", default=None)
    q.add_argument("--hipotesis", nargs="*", help="fase 18, solo para pruebas: H1..H7")
    q.add_argument("--numeros", help="fase 18: numeros.json (por defecto docs/spot18/numeros.json)")
    q.add_argument("--exigir-numeros", action="store_true", help="fase 18: sin numeros.json, no")
    q.add_argument("--activos", nargs="*", help="símbolos (por defecto, los 8 del plan)")
    q.add_argument("--inicio", action="append", metavar="ACTIVO=AAAA-MM-DD",
                   help="inicio fiable de un activo (por defecto, el del plan)")  # fmt: skip
    q.add_argument("--confirmacion-desde", default="2018-01-01")
    q.add_argument("--parametros", help="JSON con los parámetros que cambian los de por defecto")
    q.add_argument("--entradas", nargs="*", help="solo para pruebas: nombres de entrada")
    q.add_argument(
        "--rehacer",
        action="store_true",
        help="solo si la matriz fijada es de una versión anterior del método de medida: la "
        "guarda en anteriores/ y escribe la nueva (otra huella)",
    )
    q = acciones.add_parser("tiempos", help="mide 20 combinaciones y extrapola")
    comun(q)
    q.add_argument("--salida", default=None)
    q = acciones.add_parser("calibrar", help="nulo barajado y efecto plantado")
    comun(q)
    q.add_argument("--salida", default=None)
    q.add_argument("--repeticion", action="store_true", help="la vuelta única con semillas nuevas")
    q = acciones.add_parser("descubrir", help="las 416 en el descubrimiento, filtros y propuesta")
    comun(q)
    q.add_argument("--salida", default=None)
    q.add_argument("--salida-md", default=None)
    q = acciones.add_parser("elegir", help="la cartera elegida (o «propuesta»), con su sello")
    comun(q, workers=False)
    q.add_argument(
        "componentes",
        nargs="+",
        help="ids de combinación o «propuesta» (17); una hipótesis «H3» o «ninguna» (18)",
    )
    q.add_argument("--descubrimiento", default=None)
    q.add_argument("--salida", default=None)
    q.add_argument("--confirmacion", default=None)
    q = acciones.add_parser("confirmar", help="la confirmación, una sola vez")
    comun(q)
    q.add_argument("--descubrimiento", default=None)
    q.add_argument("--eleccion", default=None)
    q.add_argument("--salida", default=None)
    q.add_argument("--repo", default=str(fs.RAIZ_REPO),
                   help="repositorio donde se comprueba el commit")  # fmt: skip
    q.add_argument(
        "--segundo-uso",
        action="store_true",
        help="repite una confirmación hecha: queda marcada, se publican las dos",
    )
    q = acciones.add_parser("informe", help="escribe docs/spot/campana-spot.md")
    comun(q, workers=False)
    q.add_argument("--salida", default=None)
    p.set_defaults(func=_despachar)
