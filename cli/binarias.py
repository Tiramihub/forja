"""Opciones binarias (plan de la fase 10, ADR-0056). Forja las mide; nunca las ejecuta.

- `forja binarias`: la campaña binaria sobre los pares de forex y el oro del almacén.
- `forja binaria <estrategia.json> --data EURUSD --tf M5 --vencimiento 3`: una regla propia como
  contrato, con los datos hasta el corte; `--examen <carpeta>` abre su holdout, una vez.
"""

import argparse
import sys
from pathlib import Path

from cli.config import raiz_almacen
from cli.quantlab import ERRORES
from core.binarias import PAGO, VENCIMIENTOS
from core.data.almacen import Almacen
from core.flujos.binarias import (
    CONTRATO,
    TFS,
    ExamenBinarioNoPermitido,
    ResultadoBinarias,
    binaria_regla,
    campana_binaria,
    examen_binario,
)
from core.progreso import Progreso
from core.reportes.binarias import ETAPAS
from core.trials.registro import FamiliaVetada, HoldoutYaAbierto, Registro


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{100 * x:.1f} %"


def lanzar_binarias(
    args: argparse.Namespace, progreso: Progreso | None = None
) -> ResultadoBinarias:
    almacen = Almacen(raiz_almacen())
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        return campana_binaria(
            almacen=almacen,
            registro=registro,
            activos=[a.upper() for a in args.activos] if args.activos else None,
            tfs=args.tf or list(TFS),
            vencimientos=tuple(args.vencimientos or VENCIMIENTOS),
            pago=args.pago,
            progreso=progreso,
            contrato=args.contrato,
        )


def _binarias(args: argparse.Namespace) -> int:
    try:
        r = lanzar_binarias(args)
    except (*ERRORES, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    for aviso in r.avisos:
        print(f"aviso: {aviso}")
    for k, nombre in ETAPAS:
        print(f"  {r.datos['embudo'][k]:6d}  {nombre.lower()}")
    for h in r.datos["hipotesis"]:
        if h["confirmada"]:
            c = h["confirmacion"]
            lado = "largo" if h["direccion"] > 0 else "corto"
            print(
                f"  {h['simbolo']} {h['tf']} {h['patron']} ({lado}, {h['vencimiento']} barras): "
                f"{_pct(c['acierto'])} frente a {_pct(c['exigido'])}"
            )
    print(f"  informe: {r.carpeta / 'informe.html'}")
    print("  Resultados sobre datos pasados.")
    return 0


def lanzar_binaria(args: argparse.Namespace, progreso: Progreso | None = None) -> ResultadoBinarias:
    almacen = Almacen(raiz_almacen())
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        if args.examen:
            return examen_binario(
                Path(args.examen), almacen=almacen, registro=registro,
                n_candidatas=args.candidatas,
            )  # fmt: skip
        return binaria_regla(
            Path(args.estrategia),
            args.data.upper(),
            args.tf,
            almacen=almacen,
            registro=registro,
            vencimiento=args.vencimiento,
            pago=args.pago,
            contrato=args.contrato,
        )


def _binaria(args: argparse.Namespace) -> int:
    if not args.examen and not (args.estrategia and args.data):
        print("error: hace falta la estrategia y --data (o --examen <carpeta>)", file=sys.stderr)
        return 2
    try:
        r = lanzar_binaria(args)
    except (*ERRORES, OSError, ExamenBinarioNoPermitido, HoldoutYaAbierto, FamiliaVetada) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    d = r.datos
    if not args.examen:
        for tramo, x in d["medidas"].items():
            print(
                f"  {tramo}: {_pct(x['acierto'])} en {x['n']} contratos frente a "
                f"{_pct(x['exigido'])} (p {x['p']:.3g}, rendimiento {_pct(x['rendimiento'])})"
            )
        if c := d.get("cotizacion"):
            x = c["medidas"]["todo"]
            marca = (
                "sospechosa: depende de la cotización" if c["sospechosa"] else "no depende de ellas"
            )
            print(
                f"  barras de spread anómalo: {_pct(c['anomalos'])} de los contratos ({marca}); "
                f"sin ellas, {_pct(x['acierto'])} en {x['n']} contratos (p {x['p']:.3g})"
            )
        if dg := d.get("degradada"):
            for tramo, x in dg["medidas"].items():
                print(
                    f"  {tramo}, con {dg['retraso_min']} min de retraso y medio diferencial: "
                    f"{_pct(x['acierto'])} en {x['n']} contratos frente a {_pct(x['exigido'])} "
                    f"(p {x['p']:.3g})"
                )
        if s := d.get("sensibilidad_pago"):
            minimo = _pct(s["minimo"]) if s["minimo"] is not None else "ninguno"
            print(
                f"  pago: equilibrio con el {_pct(s['equilibrio'])}; el mínimo con el que sigue "
                f"superando la prueba, {minimo}"
            )
    if "examen" in d:
        x = d["examen"]["medida"]
        print(
            f"  holdout: {d['examen']['veredicto']} ({_pct(x['acierto'])} en {x['n']} contratos "
            f"frente a {_pct(x['exigido'])})"
        )
        if dg := d["examen"].get("degradada"):
            x = dg["medida"]
            print(
                f"  holdout con {dg['retraso_min']} min de retraso y medio diferencial: "
                f"{_pct(x['acierto'])} en {x['n']} contratos frente a {_pct(x['exigido'])} "
                f"(p {x['p']:.3g}; descriptivo)"
            )
    print(f"  resultado: {r.carpeta / 'binaria.json'}")
    print("  Resultados sobre datos pasados.")
    return 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("binarias", help="campaña binaria: patrones como contratos, confirmados")
    p.add_argument("--activos", nargs="*", help="símbolos (por defecto, el forex y el oro)")
    p.add_argument("--tf", nargs="*", help="temporalidades (por defecto, M5 y M15)")
    p.add_argument("--vencimientos", nargs="*", type=int, help="en barras (por defecto, 1 3 5)")
    p.add_argument("--pago", type=float, default=PAGO, help="lo que paga un acierto (0,8 = 80 %%)")
    p.add_argument("--contrato", choices=["3", "4"], default=CONTRATO, help="versión del contrato")
    p.set_defaults(func=_binarias)

    p = sub.add_parser("binaria", help="mide una regla propia como opción binaria")
    p.add_argument("estrategia", nargs="?", help="grafo JSON con una orden de un lado")
    p.add_argument("--data", help="símbolo, p. ej. EURUSD")
    p.add_argument("--tf", help="temporalidad (por defecto, la del grafo)")
    p.add_argument("--vencimiento", type=int, default=1, help="en barras")
    p.add_argument("--pago", type=float, default=PAGO, help="lo que paga un acierto (0,8 = 80 %%)")
    p.add_argument("--examen", help="carpeta de una medida: abre su holdout, una vez")
    p.add_argument(
        "--candidatas",
        type=int,
        default=1,
        help="con --examen: candidatas examinadas; el umbral 0,05 se divide entre ellas",
    )
    p.add_argument(
        "--contrato",
        choices=["3", "4"],
        default="3",
        help="versión del contrato (3: la de siempre; 4: fase 15, ADR-0061)",
    )
    p.set_defaults(func=_binaria)
