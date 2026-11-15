"""`forja fondeo <estrategia.json|EA.mq5> --data S --perfil perfil.json`: ¿apta para una cuenta
fondeada? (plan de la fase 12, §4). No abre el holdout."""

import argparse
import json
import os
import sys
from pathlib import Path

from cli.config import raiz_almacen
from cli.validar import ERRORES
from core.data.almacen import Almacen
from core.flujos.fondeo import EANoImportable, fondeo
from core.propfirm import PerfilProp
from core.trials.registro import Registro
from core.validate.config import ConfigValidacion


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{100 * x:.1f} %"


def _fondeo(args: argparse.Namespace) -> int:
    try:
        perfil = PerfilProp.model_validate(json.loads(Path(args.perfil).read_text("utf-8")))
    except (OSError, ValueError) as e:
        print(f"error: el perfil no se lee: {e}", file=sys.stderr)
        return 2
    almacen = Almacen(raiz_almacen())
    cfg = ConfigValidacion.rapida() if args.rapida else ConfigValidacion()
    try:
        with Registro(almacen.raiz / "forja.sqlite") as registro:
            r = fondeo(
                Path(args.estrategia), args.data.upper(), perfil, almacen=almacen,
                registro=registro, tf=args.tf, config=cfg, simulaciones=args.simulaciones,
                semilla=args.semilla, procesos=args.procesos or max(1, (os.cpu_count() or 2) // 2),
            )  # fmt: skip
    except (*ERRORES, EANoImportable, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    d = r.datos
    c = d["criterio"]
    print(f"  {d['simbolo']} {d['tf']} · perfil «{d['perfil']['nombre']}»")
    print(f"  ventaja (validación con lotes exactos): {d['validacion']['veredicto']}")
    if d["prop"]:
        x = d["prop"]["confirmado"]
        print(
            f"  challenge: pasa el {_pct(x['p_pasar'])} de las veces con el riesgo ×"
            f"{x['factor_riesgo']:g}; rompe la diaria el {_pct(x['p_violar']['diaria'])} y la "
            f"total el {_pct(x['p_violar']['total'])}"
        )
        coste = x.get("coste_por_pase")
        coste_txt = "—" if coste is None else f"{coste:.0f}"
        print(f"  coste esperado por pase {coste_txt}; primer pago esperado {x['pago_medio']:.0f}")
        o = d["prop"]["operabilidad"]
        print(
            f"  operabilidad (capital del perfil, lotes reales): "
            f"{'operable' if o['operable'] else 'NO operable'}; se pierde el "
            f"{_pct(o['fraccion_perdida'])} de las entradas por lote mínimo o margen"
        )
    print(f"  {'APTA' if c['apta'] else 'no apta'}" + (": " + "; ".join(c["explicacion"])
                                                        if c["explicacion"] else ""))  # fmt: skip
    for aviso in d["avisos"][:6]:
        print(f"  aviso: {aviso}")
    print(f"  resultado: {r.carpeta / 'fondeo.json'}")
    print("  Resultados sobre datos pasados.")
    return 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("fondeo", help="¿apta para una cuenta fondeada? (validación y challenge)")
    p.add_argument("estrategia", help="grafo JSON o EA (.mq5 / .mq4)")
    p.add_argument("--data", required=True, help="símbolo, p. ej. XAUUSD")
    p.add_argument("--perfil", required=True, help="JSON con las reglas del challenge")
    p.add_argument("--tf", help="timeframe (por defecto, el del grafo)")
    p.add_argument("--rapida", action="store_true", help="validación reducida: solo orienta")
    p.add_argument("--simulaciones", type=int, default=5000)
    p.add_argument("--semilla", type=int, default=0)
    p.add_argument("--procesos", type=int)
    p.set_defaults(func=_fondeo)
