"""`forja paridad <estrategia.json> --data SIMBOLO --desde AAAA-MM-DD --hasta AAAA-MM-DD`: el EA
generado en el Strategy Tester, comparado con el motor (§11). Necesita el terminal de MT5."""

import argparse
import sys
from datetime import date
from pathlib import Path

from cli.config import raiz_almacen
from core.engine.compilar import ErrorCompilacion
from core.engine.mercado import ErrorMercado
from core.flujos.backtest import ErrorBacktest
from core.flujos.paridad import paridad_estrategia
from core.graph.migrar import GrafoInvalido, cargar_fichero
from core.mql.generador import ErrorExportacion
from core.mql.terminal import ErrorCompilacionMql
from core.mql.tester import ErrorTerminal
from core.trials.registro import Registro


def ejecutar(args: argparse.Namespace) -> int:
    ruta = Path(args.estrategia)
    if not ruta.is_file():
        print(f"error: {ruta} no existe", file=sys.stderr)
        return 2
    raiz = Path(raiz_almacen())
    try:
        grafo = cargar_fichero(ruta)
        simbolo = (args.data or grafo.simbolo_por_defecto or "").upper()
        if not simbolo:
            print("error: di el símbolo con --data", file=sys.stderr)
            return 2
        with Registro(raiz / "forja.sqlite") as registro:
            p = paridad_estrategia(
                grafo,
                simbolo,
                date.fromisoformat(args.desde),
                date.fromisoformat(args.hasta),
                raiz=raiz,
                registro=registro,
                modelo=args.modelo,
                zona=args.zona_servidor,
            )
    except (
        ErrorBacktest,
        ErrorCompilacion,
        ErrorCompilacionMql,
        ErrorExportacion,
        ErrorMercado,
        ErrorTerminal,
        FileNotFoundError,
        GrafoInvalido,
        ValueError,
    ) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    for aviso in p.avisos:
        print(f"aviso: {aviso}")
    r = p.resultado
    dif = "sin referencia" if r.dif_neto_pct is None else f"{r.dif_neto_pct:.2f} %"
    print(f"Motor: {r.n_motor} posiciones. MT5: {r.n_mt5}. Coinciden: {r.coincidentes}.")
    print(f"Coincidencia: {r.pct_coincidencia:.1f} % (mínimo 95 %).")
    print(f"Neto: motor {r.neto_motor:.2f}, MT5 {r.neto_mt5:.2f}. Diferencia: {dif} (máximo 5 %).")
    print("Paridad: " + ("cumple" if r.pasa else "NO cumple"))
    if r.primera_divergencia:
        print(f"Primera divergencia: {r.primera_divergencia}")
    print(f"  resultados: {p.carpeta / 'paridad.json'}")
    print("  La paridad dice que el EA hace lo mismo que el motor. No promete rentabilidad.")
    return 0 if r.pasa else 1


def registrar(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser("paridad", help="compara el EA en el Strategy Tester con el motor")
    p.add_argument("estrategia", help="grafo JSON")
    p.add_argument("--data", help="símbolo (por defecto, el del grafo)")
    p.add_argument("--desde", required=True, help="AAAA-MM-DD")
    p.add_argument("--hasta", required=True, help="AAAA-MM-DD")
    p.add_argument("--modelo", choices=["1m_ohlc", "ticks_reales"], default="1m_ohlc")
    p.add_argument("--zona-servidor", default="eet", help="eet (MetaQuotes-Demo) o ny+7")
    p.set_defaults(func=ejecutar)
