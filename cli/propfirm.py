"""`forja propfirm <grafo.json> --data SIMBOLO --perfil perfil.json`: el estudio de prop firm.

El perfil es un JSON con las reglas del challenge (`core.propfirm.PerfilProp`), copiadas de la web
de la empresa. Simula el challenge con el tramo de prueba de la estrategia (o con todo lo anterior
al holdout, `--tramo todo`), ajusta el riesgo y lo confirma con el motor.
"""

import argparse
import json
import sys
from pathlib import Path

from cli.config import raiz_almacen
from cli.quantlab import ERRORES
from core.data.almacen import Almacen
from core.flujos.propfirm import ResultadoProp, estudio_prop
from core.graph.migrar import cargar_fichero
from core.progreso import Progreso, avisar
from core.propfirm import PerfilProp
from core.trials.registro import Registro


def lanzar_propfirm(args: argparse.Namespace, progreso: Progreso | None = None) -> ResultadoProp:
    perfil = PerfilProp.model_validate_json(Path(args.perfil).read_text(encoding="utf-8"))
    factores = [float(x) for x in args.factores.split(",")] if args.factores else None
    almacen = Almacen(raiz_almacen())
    avisar(progreso, "estudio", 1, 2)
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        r = estudio_prop(
            cargar_fichero(Path(args.estrategia)),
            args.data.upper(),
            perfil,
            almacen=almacen,
            registro=registro,
            tf=args.tf,
            tramo=args.tramo,
            factores=factores,
            simulaciones=args.simulaciones,
            semilla=args.semilla,
            dataset_id=args.dataset,
        )
    avisar(progreso, "listo", 2, 2)
    return r


def _pct(x: float) -> str:
    return f"{100 * x:.1f} %"


def _propfirm(args: argparse.Namespace) -> int:
    try:
        r = lanzar_propfirm(args)
    except (*ERRORES, json.JSONDecodeError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    d = r.datos
    for aviso in r.avisos:
        print(f"aviso: {aviso}")
    print(
        f"  {d['dias']} días ({d['dias_operados']} operados), {d['desde'][:10]} a {d['hasta'][:10]}"
    )
    for s in d["ajuste"]:
        print(
            f"  riesgo ×{s['factor_riesgo']:g}: pasa {_pct(s['p_pasar'])}, viola diaria "
            f"{_pct(s['p_violar']['diaria'])}, total {_pct(s['p_violar']['total'])}, "
            f"tiempo {_pct(s['p_violar']['tiempo'])}"
        )
    c = d["confirmado"]
    coste = f", coste por pase {c['coste_por_pase']:.0f}" if c["coste_por_pase"] else ""
    print(
        f"  confirmado con el motor (riesgo ×{c['factor_riesgo']:g}): pasa {_pct(c['p_pasar'])}"
        f"{coste}, primer pago medio {c['pago_medio']:.0f}"
    )
    print(f"  {d['nota']}")
    print(f"  resultado: {r.carpeta / 'propfirm.json'}")
    return 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("propfirm", help="simula un challenge de prop firm y ajusta el riesgo")
    p.add_argument("estrategia", help="grafo JSON")
    p.add_argument("--data", required=True, help="símbolo, p. ej. XAUUSD")
    p.add_argument("--perfil", required=True, help="JSON con las reglas del challenge")
    p.add_argument("--tf", help="timeframe (por defecto, el del grafo)")
    p.add_argument("--tramo", choices=["prueba", "todo"], default="prueba")
    p.add_argument("--factores", help="factores de riesgo, separados por comas")
    p.add_argument("--simulaciones", type=int, default=5000)
    p.add_argument("--semilla", type=int, default=0)
    p.add_argument("--dataset", help="dataset_id (por defecto, el más reciente del símbolo)")
    p.set_defaults(func=_propfirm)
