"""`forja portafolio --validacion CARPETA ... [--estrategia RUTA:SIMBOLO[:TF] ...]`.

Cada `--validacion` es la carpeta de una validación (trae la estrategia elegida, el activo y el
veredicto); cada `--estrategia`, una estrategia sin validar con su activo (entra con aviso).
"""

import argparse
import sys
from pathlib import Path

from cli.config import raiz_almacen
from cli.quantlab import ERRORES
from core.data.almacen import Almacen
from core.data.remuestreo import TF_NS
from core.flujos.portafolio import (
    Miembro,
    ResultadoPortafolio,
    estudio_portafolio,
    miembro_de_estrategia,
    miembro_de_validacion,
)
from core.progreso import Progreso, avisar
from core.trials.registro import Registro


def _miembros(args: argparse.Namespace) -> list[Miembro]:
    raiz = raiz_almacen()
    out = []
    for c in args.validacion or []:
        carpeta = Path(c)
        out.append(miembro_de_validacion(carpeta if carpeta.is_absolute() else raiz / carpeta))
    for texto in args.estrategia or []:
        # RUTA:SIMBOLO o RUTA:SIMBOLO:TF (la ruta puede ser de Windows, con su C:).
        cabeza, _, ultimo = texto.rpartition(":")
        tf = None
        if ultimo.upper() in TF_NS:
            tf = ultimo.upper()
            cabeza, _, ultimo = cabeza.rpartition(":")
        # Sin símbolo, «C:ruta.json» se partiría por la unidad: la ruta sería «C».
        if not cabeza or len(cabeza) == 1 or "/" in ultimo or "\\" in ultimo:
            raise ValueError(f"--estrategia {texto}: falta el símbolo (RUTA:SIMBOLO)")
        out.append(miembro_de_estrategia(Path(cabeza), ultimo.upper(), tf))
    return out


KILL_SWITCH_DEFECTO = "8:riesgo_mitad,12:sin_nuevas,15:cerrar_todo,20:detener"


def _escalones(texto: str | None) -> list[tuple[float, str]] | None:
    """«8:riesgo_mitad,12:sin_nuevas,...» (o «defecto») → [(8.0, "riesgo_mitad"), ...]."""
    if not texto:
        return None
    if texto == "defecto":
        texto = KILL_SWITCH_DEFECTO
    out = []
    for parte in texto.split(","):
        umbral, _, accion = parte.partition(":")
        if accion not in ("riesgo_mitad", "sin_nuevas", "cerrar_todo", "detener"):
            raise ValueError(f"--kill-switch: acción desconocida «{accion}»")
        out.append((float(umbral), accion))
    return out


def lanzar_portafolio(
    args: argparse.Namespace, progreso: Progreso | None = None
) -> ResultadoPortafolio:
    almacen = Almacen(raiz_almacen())
    avisar(progreso, "estudio", 1, 2)
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        r = estudio_portafolio(
            _miembros(args),
            almacen=almacen,
            registro=registro,
            metodo=args.metodo,
            riesgo_total_pct=args.riesgo_total,
            simulaciones=args.simulaciones,
            semilla=args.semilla,
            supervisor=args.supervisor,
            kill_switch=_escalones(args.kill_switch),
        )
    avisar(progreso, "listo", 2, 2)
    return r


def _portafolio(args: argparse.Namespace) -> int:
    try:
        r = lanzar_portafolio(args)
    except (*ERRORES, OSError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    d = r.datos
    for aviso in r.avisos:
        print(f"aviso: {aviso}")
    print(f"  {d['dias']} días en común, {d['desde']} a {d['hasta']}")
    for nombre, w in d["pesos"].items():
        m = d["metricas"][nombre]
        print(f"  {nombre}: peso {w:.2f}, Sharpe {m['sharpe']:.2f}, DD {100 * m['max_dd']:.1f} %")
    c = d["metricas"]["conjunto"]
    print(f"  conjunto ({d['metodo']}): Sharpe {c['sharpe']:.2f}, DD {100 * c['max_dd']:.1f} %")
    wf = d["walk_forward"]
    if wf and wf["tramos"]:
        o, i = wf["optimizado"], wf["iguales"]
        print(
            f"  fuera de muestra ({len(wf['tramos'])} tramos): Sharpe {o['sharpe']:.2f} con "
            f"{d['metodo']}, {i['sharpe']:.2f} a partes iguales"
        )
    print(f"  resultado: {r.carpeta / 'portafolio.json'}")
    return 0


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser(
        "portafolio", help="combina estrategias validadas: correlación, riesgo y pesos"
    )
    p.add_argument("--validacion", action="append", help="carpeta de una validación")
    p.add_argument("--estrategia", action="append", help="RUTA:SIMBOLO[:TF], sin validar")
    p.add_argument(
        "--metodo",
        choices=["iguales", "paridad_riesgo", "minima_varianza"],
        default="paridad_riesgo",
    )
    p.add_argument(
        "--riesgo-total", type=float, help="riesgo total por operación, en %%, a repartir"
    )
    p.add_argument(
        "--supervisor", action="store_true", help="reparto por estilo y encendido por régimen"
    )
    p.add_argument("--kill-switch", help="UMBRAL:ACCION,... o «defecto» (8, 12, 15 y 20 %%)")
    p.add_argument("--simulaciones", type=int, default=2000)
    p.add_argument("--semilla", type=int, default=0)
    p.set_defaults(func=_portafolio)
