"""`forja paridad <estrategia.json> --data SIMBOLO --desde AAAA-MM-DD --hasta AAAA-MM-DD`: el EA
generado en el Strategy Tester, comparado con el motor (§11). Con `--suite`, las 20 estrategias
de referencia. Necesita el terminal de MT5."""

import argparse
import sys
from datetime import date
from pathlib import Path

from cli.config import raiz_almacen
from core.engine.compilar import ErrorCompilacion
from core.engine.mercado import ErrorMercado
from core.flujos.backtest import ErrorBacktest
from core.flujos.paridad import Paridad, paridad_estrategia
from core.graph.migrar import GrafoInvalido, cargar_fichero
from core.mql.generador import ErrorExportacion
from core.mql.terminal import ErrorCompilacionMql
from core.mql.tester import ErrorTerminal
from core.progreso import Progreso
from core.trials.registro import Registro

SUITE = Path(__file__).resolve().parents[1] / "tests" / "paridad" / "estrategias"
ERRORES = (
    ErrorBacktest,
    ErrorCompilacion,
    ErrorCompilacionMql,
    ErrorExportacion,
    ErrorMercado,
    ErrorTerminal,
    FileNotFoundError,
    GrafoInvalido,
    ValueError,
)


def _suite(args: argparse.Namespace) -> int:
    """Una línea por estrategia. Una que falla no para a las demás."""
    raiz = Path(raiz_almacen())
    fallos = 0
    with Registro(raiz / "forja.sqlite") as registro:
        for ruta in sorted(SUITE.glob("*.json")):
            try:
                grafo = cargar_fichero(ruta)
                r = paridad_estrategia(
                    grafo,
                    grafo.simbolo_por_defecto or "",
                    date.fromisoformat(args.desde),
                    date.fromisoformat(args.hasta),
                    raiz=raiz,
                    registro=registro,
                    modelo=args.modelo,
                    zona=args.zona_servidor,
                ).resultado
            except ERRORES as e:
                fallos += 1
                print(f"{ruta.stem:28} error: {e}")
                continue
            fallos += not r.pasa
            dif = "-" if r.dif_neto_pct is None else f"{r.dif_neto_pct:.2f} %"
            movido = "-" if r.dif_movido_pct is None else f"{r.dif_movido_pct:.2f} %"
            print(
                f"{ruta.stem:28} {'cumple' if r.pasa else 'NO cumple':10} "
                f"{r.coincidentes}/{max(r.n_motor, r.n_mt5)} ({r.pct_coincidencia:.1f} %), "
                f"neto {dif}, sobre lo movido {movido}"
            )
            if r.primera_divergencia:
                print(f"{'':28} {r.primera_divergencia}")
    print("  La paridad dice que el EA hace lo mismo que el motor. No promete rentabilidad.")
    return 1 if fallos else 0


def lanzar(args: argparse.Namespace, progreso: Progreso | None = None) -> Paridad:
    """La paridad de una estrategia (no la suite). La usan el comando y la API."""
    if not args.estrategia:
        raise ValueError("di la estrategia, o --suite")
    ruta = Path(args.estrategia)
    if not ruta.is_file():
        raise FileNotFoundError(f"{ruta} no existe")
    raiz = Path(raiz_almacen())
    grafo = cargar_fichero(ruta)
    simbolo = (args.data or grafo.simbolo_por_defecto or "").upper()
    if not simbolo:
        raise ValueError("di el símbolo con --data")
    with Registro(raiz / "forja.sqlite") as registro:
        return paridad_estrategia(
            grafo,
            simbolo,
            date.fromisoformat(args.desde),
            date.fromisoformat(args.hasta),
            raiz=raiz,
            registro=registro,
            modelo=args.modelo,
            zona=args.zona_servidor,
        )


def ejecutar(args: argparse.Namespace) -> int:
    if args.suite:
        return _suite(args)
    if not args.estrategia:
        print("error: di la estrategia, o --suite", file=sys.stderr)
        return 2
    ruta = Path(args.estrategia)
    if not ruta.is_file():
        print(f"error: {ruta} no existe", file=sys.stderr)
        return 2
    try:
        grafo = cargar_fichero(ruta)
    except ERRORES as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if not (args.data or grafo.simbolo_por_defecto):
        print("error: di el símbolo con --data", file=sys.stderr)
        return 2
    try:
        p = lanzar(args)
    except ERRORES as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    for aviso in p.avisos:
        print(f"aviso: {aviso}")
    r = p.resultado
    dif = "sin referencia" if r.dif_neto_pct is None else f"{r.dif_neto_pct:.2f} %"
    print(f"Motor: {r.n_motor} posiciones. MT5: {r.n_mt5}. Coinciden: {r.coincidentes}.")
    print(f"Coincidencia: {r.pct_coincidencia:.1f} % (mínimo 95 %).")
    print(f"Neto: motor {r.neto_motor:.2f}, MT5 {r.neto_mt5:.2f}. Diferencia: {dif} (máximo 5 %).")
    movido = "sin referencia" if r.dif_movido_pct is None else f"{r.dif_movido_pct:.2f} %"
    print(f"Sobre {r.dinero_movido:.2f} de dinero movido: {movido} (o, como mucho, 1 %).")
    print("Paridad: " + ("cumple" if r.pasa else "NO cumple"))
    if r.primera_divergencia:
        print(f"Primera divergencia: {r.primera_divergencia}")
    print(f"  resultados: {p.carpeta / 'paridad.json'}")
    print("  La paridad dice que el EA hace lo mismo que el motor. No promete rentabilidad.")
    return 0 if r.pasa else 1


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("paridad", help="compara el EA en el Strategy Tester con el motor")
    p.add_argument("estrategia", nargs="?", help="grafo JSON")
    p.add_argument("--suite", action="store_true", help="las 20 estrategias de referencia")
    p.add_argument("--data", help="símbolo (por defecto, el del grafo)")
    p.add_argument("--desde", required=True, help="AAAA-MM-DD")
    p.add_argument("--hasta", required=True, help="AAAA-MM-DD")
    p.add_argument("--modelo", choices=["1m_ohlc", "ticks_reales"], default="1m_ohlc")
    p.add_argument("--zona-servidor", default="eet", help="eet (MetaQuotes-Demo) o ny+7")
    p.set_defaults(func=ejecutar)
