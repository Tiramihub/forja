"""`forja campana`: del hallazgo a la estrategia sobre los activos del almacén (plan de la fase 9).

Radiografía en el primer tramo de cada activo, corrección sobre toda la campaña, confirmación en el
tramo siguiente, costes, estrategias mínimas y su validación. Reanudable: relanzarla con lo mismo
sigue por donde iba. No abre el holdout.
"""

import argparse
import sys

from cli.config import raiz_almacen
from cli.quantlab import ERRORES
from core.data.almacen import Almacen
from core.flujos.campana import TFS, ResultadoCampana, campana
from core.progreso import Progreso
from core.trials.registro import Registro

ETAPAS = (
    ("mirados", "patrones mirados"),
    ("significativos", "significativos (toda la campaña)"),
    ("hipotesis", "hipótesis (significativas y estables)"),
    ("confirmadas", "confirmadas"),
    ("cubren_coste", "cubren el coste"),
    ("validadas", "validadas"),
    ("candidatas", "candidatas al examen"),
)


def lanzar_campana(args: argparse.Namespace, progreso: Progreso | None = None) -> ResultadoCampana:
    almacen = Almacen(raiz_almacen())
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        return campana(
            almacen=almacen,
            registro=registro,
            activos=[a.upper() for a in args.activos] if args.activos else None,
            tfs=args.tf or list(TFS),
            validar=not args.sin_validar,
            procesos=args.procesos,
            progreso=progreso,
        )


def _campana(args: argparse.Namespace) -> int:
    try:
        r = lanzar_campana(args)
    except (*ERRORES, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    for aviso in r.avisos:
        print(f"aviso: {aviso}")
    for k, nombre in ETAPAS:
        print(f"  {r.datos['embudo'][k]:6d}  {nombre}")
    for h in r.datos["hipotesis"]:
        v = (h.get("validacion") or {}).get("veredicto")
        if h["confirmada"] and h["cubre_coste"]:
            lado = "largo" if h["direccion"] > 0 else "corto"
            que = f"{h['simbolo']} {h['tf']} {h['seccion']}: {h['patron']} ({lado})"
            print(f"  {que} -> {v or '-'}")
    print(f"  informe: {r.carpeta / 'informe.html'}")
    print("  Resultados sobre datos pasados.")
    return 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("campana", help="busca ineficiencias en todo el almacén y las valida")
    p.add_argument("--activos", nargs="*", help="símbolos (por defecto, todos los del almacén)")
    p.add_argument("--tf", nargs="*", help="temporalidades (por defecto, H1 y H4)")
    p.add_argument("--procesos", type=int, default=1, help="procesos de cada validación")
    p.add_argument("--sin-validar", action="store_true", dest="sin_validar",
                   help="se para antes de validar las estrategias")  # fmt: skip
    p.set_defaults(func=_campana)
