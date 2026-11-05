"""Compara lo que baja el descargador de Dukascopy con los datasets del vault (docs/datos.md).

Para cada uno de los 7 mercados del almacén baja un mes en M1 (bid y ask), lo remuestrea a
M15 (los M15 del vault; ES y NQ ya son M1) y lo compara barra a barra con el dataset
importado del vault. Los costes son pocas peticiones: unos 1.300 ficheros por mes y lado.

Uso: `uv run python -m scripts.comparar_descarga [--almacen RUTA] [--cache RUTA]
[--meses 2024-03 2015-06]`
"""

import argparse
import sys
from datetime import date
from pathlib import Path

import polars as pl

from core.data.almacen import Almacen
from core.data.descargar.catalogo import buscar, cargar
from core.data.descargar.comparar import Comparacion, a_marco, comparar_barras, remuestrear_utc
from core.data.descargar.dukascopy import Descargador, Opciones

SIETE = ["EURUSD", "GBPUSD", "USDJPY", "XAUUSD", "GDAXI", "ES", "NQ"]


def dataset_vault(almacen: Almacen, simbolo: str) -> tuple[str, str]:
    """(dataset_id, timeframe) del dataset importado del vault para este símbolo."""
    candidatos = [
        m
        for m in almacen.listar()
        if m.simbolos == [simbolo]
        and m.fuente == "dukascopy"
        and (m.nota or "").startswith("Importado")
    ]
    if not candidatos:
        raise SystemExit(f"el almacén no tiene el dataset importado de {simbolo}")
    m = max(candidatos, key=lambda m: m.creado)
    return m.dataset_id, almacen.tf_base(m, simbolo)


def comparar_mes(simbolo: str, mes: date, almacen: Almacen, cache: Path) -> tuple[Comparacion, str]:
    mercado = buscar(cargar(), simbolo, "dukascopy")
    fin = date(mes.year + (mes.month == 12), mes.month % 12 + 1, 1)
    d = Descargador(
        mercado.codigo,
        cache,
        escala_esperada=mercado.escala,
        opciones=Opciones(hilos=4, intervalo_s=0.1, minimo_disco_bytes=5 * 10**9),
    )
    bajado = a_marco(d.descargar(mes, fin).tabla)
    dataset_id, tf = dataset_vault(almacen, simbolo)
    ref = a_marco(almacen.leer(dataset_id, simbolo, tf))
    t0 = int(pl.Series([mes]).cast(pl.Datetime("ns")).cast(pl.Int64).item())
    t1 = int(pl.Series([fin]).cast(pl.Datetime("ns")).cast(pl.Int64).item())
    ref = ref.filter((pl.col("ts") >= t0) & (pl.col("ts") < t1))
    if tf == "M15":
        bajado = remuestrear_utc(bajado, 15)
    return comparar_barras(bajado, ref, simbolo=simbolo, punto=10.0 ** -(mercado.escala or 5)), tf


def imprimir(c: Comparacion, tf: str, mes: date) -> None:
    print(
        f"{c.simbolo:7s} {mes:%Y-%m} {tf:3s} comunes {c.comunes:6d} "
        f"solo-descarga {c.solo_descargadas:5d} solo-vault {c.solo_referencia:5d} "
        f"iguales>={c.pct_iguales:7.3f} % peor {c.peor_diferencia_puntos:8.1f} pts"
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--almacen", type=Path, default=Path(r"D:\forja\data_store"))
    ap.add_argument("--cache", type=Path, default=Path("data_store/descargas"))
    ap.add_argument("--meses", nargs="+", default=["2024-03", "2015-06"])
    ap.add_argument("--simbolos", nargs="+", default=SIETE)
    args = ap.parse_args(argv)
    almacen = Almacen(args.almacen)
    for texto in args.meses:
        anio, mes = (int(x) for x in texto.split("-"))
        for simbolo in args.simbolos:
            c, tf = comparar_mes(simbolo, date(anio, mes, 1), almacen, args.cache)
            imprimir(c, tf, date(anio, mes, 1))
            for col, v in c.por_columna.items():
                print(
                    f"    {col:10s} iguales {v['pct_iguales']:8.3f} %  "
                    f"p99 {v['p99_puntos']:6.1f}  máx {v['maximo_puntos']:8.1f} pts"
                )
    return 0


if __name__ == "__main__":
    sys.exit(main())
