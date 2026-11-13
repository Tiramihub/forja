"""`forja cartera-fondeo --perfil perfil.json (--campana <carpeta> | <validación>...)`: varias
estrategias validadas en la misma cuenta del challenge (plan de la fase 12, §3)."""

import argparse
import json
import sys
from pathlib import Path

from cli.config import raiz_almacen
from core.data.almacen import Almacen
from core.flujos.cartera_fondeo import cartera_fondeo
from core.propfirm import PerfilProp
from core.trials.registro import Registro


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{100 * x:.1f} %"


def validaciones_de_campana(almacen: Almacen, carpeta: Path) -> list[Path]:
    """Las validaciones robustas o moderadas de una campaña."""
    datos = json.loads((carpeta / "campana.json").read_text(encoding="utf-8"))
    return [
        almacen.raiz / "resultados" / h["validacion"]["carpeta"]
        for h in datos["hipotesis"]
        if h.get("validacion", {}).get("candidata") and h["validacion"].get("carpeta")
    ]


def _cartera(args: argparse.Namespace) -> int:
    try:
        perfil = PerfilProp.model_validate(json.loads(Path(args.perfil).read_text("utf-8")))
    except (OSError, ValueError) as e:
        print(f"error: el perfil no se lee: {e}", file=sys.stderr)
        return 2
    almacen = Almacen(raiz_almacen())
    rutas = [Path(v) for v in args.validaciones]
    if args.campana:
        try:
            rutas += validaciones_de_campana(almacen, Path(args.campana))
        except (OSError, KeyError, ValueError) as e:
            print(f"error: la campaña no se lee: {e}", file=sys.stderr)
            return 2
    if len(rutas) < 2:
        print("hacen falta al menos dos estrategias validadas (robustas o moderadas) para una "
              "cartera")  # fmt: skip
        return 0
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        r = cartera_fondeo(rutas, perfil, almacen=almacen, registro=registro,
                           simulaciones=args.simulaciones, semilla=args.semilla)  # fmt: skip
    d = r.datos
    print(f"  {len(d['miembros'])} estrategias, {len(d['carteras'])} carteras con correlación "
          f"por debajo de {d['corr_max']}; {d['aptas']} aptas")  # fmt: skip
    for c in d["carteras"][:5]:
        x = c["confirmado"]
        marca = "APTA" if c["criterio"]["apta"] else "no apta"
        print(f"  {marca}: {', '.join(c['activos'])}: pasa el {_pct(x['p_pasar'])} con el riesgo "
              f"×{x['factor_riesgo']:g}")  # fmt: skip
    for aviso in d["avisos"][:5]:
        print(f"  aviso: {aviso}")
    print(f"  resultado: {r.carpeta / 'cartera.json'}")
    print("  Resultados sobre datos pasados.")
    return 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("cartera-fondeo", help="varias estrategias validadas en la misma cuenta")
    p.add_argument("validaciones", nargs="*", help="carpetas validacion-… de las estrategias")
    p.add_argument("--perfil", required=True, help="JSON con las reglas del challenge")
    p.add_argument("--campana", help="toma las validaciones robustas o moderadas de una campaña")
    p.add_argument("--simulaciones", type=int, default=5000)
    p.add_argument("--semilla", type=int, default=0)
    p.set_defaults(func=_cartera)
