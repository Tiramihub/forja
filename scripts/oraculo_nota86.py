"""Genera el oráculo de la nota 86 (ADR-0011): las operaciones de T12, T13 y T34 tal como
las calcula `nota86/techain.py`.

`techain.py` se lee de su rama con `git show`, sin tocar el vault, y se ejecuta en un
entorno aparte con pandas (el núcleo de Forja no lo usa):

    uv run --no-project --with pandas==3.0.* --with numpy python scripts/oraculo_nota86.py

Escribe `tests/fixtures/oraculo/<regla>.csv.gz`, con estas columnas: ts de entrada (ns UTC),
dirección, precio de entrada, ts de salida, precio de salida, motivo (0 tiempo, 1 stop,
2 objetivo), % neto por unidad y noches.
"""

import gzip
import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

RAMA = "claude/techain-trading-bots-97a7b8"
FUENTE = "Claude/backtest/nota86/techain.py"
VAULT = Path(r"D:\Cerebro")
DESTINO = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "oraculo"


def cargar_techain():  # type: ignore[no-untyped-def]
    codigo = subprocess.check_output(["git", "-C", str(VAULT), "show", f"{RAMA}:{FUENTE}"])
    tmp = Path(tempfile.mkdtemp()) / "techain.py"
    tmp.write_bytes(codigo)
    spec = importlib.util.spec_from_file_location("techain", tmp)
    assert spec and spec.loader
    modulo = importlib.util.module_from_spec(spec)
    sys.modules["techain"] = modulo
    spec.loader.exec_module(modulo)
    return modulo


def volcar(nombre: str, tc, B, sym: str, ops: list[dict]) -> None:  # type: ignore[no-untyped-def]
    ent = np.array([o["ent"] for o in ops], np.int64)
    d = np.array([o["d"] for o in ops], float)
    px = np.array([o["px"] for o in ops], float)
    sl = np.array([o["sl"] for o in ops], float)
    tp = np.array([o["tp"] for o in ops], float)
    ex = np.array([o["ex"] for o in ops], np.int64)
    sf = np.array([o["sf"] for o in ops], bool)
    xp, xi, mot = tc.simular(B, ent, d, px, sl, tp, ex, sf, None, bloque=480)
    pct, _r, noches = tc.resultado(B, sym, ent, d, px, xp, xi, sl, mot)
    DESTINO.mkdir(parents=True, exist_ok=True)
    with gzip.open(DESTINO / f"{nombre}.csv.gz", "wt", encoding="ascii") as f:
        f.write("ent_ts,dir,px,sal_ts,xp,motivo,pct,noches\n")
        for k in range(len(ent)):
            f.write(
                f"{int(B.ui[ent[k]])},{int(d[k])},{float(px[k])!r},{int(B.ui[xi[k]])},{float(xp[k])!r},"
                f"{int(mot[k])},{float(pct[k])!r},{int(noches[k])}\n"
            )
    print(f"{nombre}: {len(ent)} operaciones")


def main() -> None:
    tc = cargar_techain()
    d, _ = tc.cargar("XAUUSD", "data_m15_otros")
    B = tc.Base(d, "XAUUSD", 15)
    ops, info = tc.regla_T12(B)
    volcar("T12_XAUUSD", tc, B, "XAUUSD", ops)
    print("  ambiguas en la misma vela:", info)
    H1 = tc.agregar(B, 60)
    ops, _ = tc.regla_T34(B, H1, 1)
    volcar("T34_XAUUSD", tc, B, "XAUUSD", ops)
    d, _ = tc.cargar("EURUSD", "data_m15")
    B = tc.Base(d, "EURUSD", 15)
    ops, info = tc.regla_T13(B)
    volcar("T13_EURUSD", tc, B, "EURUSD", ops)
    print("  ambiguas en la misma vela:", info)


if __name__ == "__main__":
    main()
