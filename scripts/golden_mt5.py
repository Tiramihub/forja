"""Genera los valores golden de los indicadores con MetaTrader 5 (plan de la Fase 1, §7).

1. Exporta las velas (XAUUSD H1 2023-2024 del almacén) a `Common\\Files\\Forja\\`.
2. Copia `mql/export_scripts/exportar_indicadores.mq5` a `MQL5\\Scripts\\Forja\\` del terminal
   y lo compila con MetaEditor.
3. Lanza `terminal64.exe` con un `.ini` de arranque que ejecuta el script y cierra el
   terminal al terminar.
4. Copia velas y valores, comprimidos, a `tests/golden/datos/`.

Uso: `uv run python -m scripts.golden_mt5 [--dataset ID]`
"""

import argparse
import gzip
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from cli.config import raiz_almacen
from core.data.almacen import Almacen
from core.data.remuestreo import remuestrear
from core.data.tiempo import Calendario
from core.flujos.descarga import PREFIJO_NOTA

MT5 = Path(r"C:\Program Files\MetaTrader 5")
RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "tests" / "golden" / "datos"


def carpeta_terminal() -> Path:
    base = Path(os.environ["APPDATA"]) / "MetaQuotes" / "Terminal"
    for d in base.iterdir():
        origen = d / "origin.txt"
        if origen.is_file():
            texto = origen.read_bytes().decode("utf-16", errors="ignore").strip("\ufeff\x00 \r\n")
            if Path(texto) == MT5:
                return d
    raise FileNotFoundError("no se encuentra la carpeta de datos del terminal de MT5")


def exportar_velas(almacen: Almacen, dataset: str | None, comun: Path) -> Path:
    candidatos = [m for m in almacen.listar() if "XAUUSD" in m.simbolos]
    m = next((c for c in candidatos if c.dataset_id == dataset), None) if dataset else None
    # Por defecto, la base M15 importada del vault, no un dataset descargado después en M1.
    del_vault = [c for c in candidatos if not (c.nota or "").startswith(PREFIJO_NOTA)]
    m = m or max(del_vault, key=lambda c: (c.creado, c.dataset_id))
    base = almacen.leer(m.dataset_id, "XAUUSD", "M15")
    h1 = remuestrear(base, "M15", "H1", Calendario()).tabla
    ts = h1.column("ts").to_numpy()
    desde = int(datetime(2023, 1, 1, tzinfo=UTC).timestamp()) * 10**9
    hasta = int(datetime(2025, 1, 1, tzinfo=UTC).timestamp()) * 10**9
    sel = (ts >= desde) & (ts < hasta)
    col = {k: h1.column(k).to_numpy()[sel] for k in ("open", "high", "low", "close", "tick_volume")}
    lineas = [
        f"{int(t) // 10**9},{float(o)!r},{float(h)!r},{float(lo)!r},{float(c)!r},{int(v)}"
        for t, o, h, lo, c, v in zip(
            ts[sel],
            col["open"],
            col["high"],
            col["low"],
            col["close"],
            np.round(col["tick_volume"] * 1000),
            strict=True,
        )
    ]
    (comun / "Forja").mkdir(parents=True, exist_ok=True)
    ruta = comun / "Forja" / "golden_velas.csv"
    ruta.write_text("\n".join(lineas) + "\n", encoding="ascii")
    print(f"velas: {len(lineas)} barras H1 de XAUUSD (dataset {m.dataset_id})")
    return ruta


def compilar(terminal: Path) -> None:
    destino = terminal / "MQL5" / "Scripts" / "Forja"
    destino.mkdir(parents=True, exist_ok=True)
    fuente = RAIZ / "mql" / "export_scripts" / "exportar_indicadores.mq5"
    mq5 = destino / fuente.name
    # MetaEditor trabaja en UTF-16 con BOM.
    mq5.write_text(fuente.read_text(encoding="utf-8"), encoding="utf-16")
    log = destino / "compilacion.log"
    subprocess.run([str(MT5 / "MetaEditor64.exe"), f"/compile:{mq5}", f"/log:{log}"], check=False)
    texto = log.read_bytes().decode("utf-16", errors="ignore")
    print(texto.strip().splitlines()[-1] if texto.strip() else "(sin log)")
    if "0 errors" not in texto and " 0 error" not in texto:
        sys.exit(f"la compilación falló:\n{texto}")


def ejecutar(terminal: Path) -> None:
    ini = terminal / "forja_golden.ini"
    ini.write_text(
        "[StartUp]\nScript=Forja\\exportar_indicadores\nSymbol=EURUSD\nPeriod=H1\n"
        "ShutdownTerminal=1\n",
        encoding="utf-16",
    )
    subprocess.run([str(MT5 / "terminal64.exe"), f"/config:{ini}"], check=False, timeout=900)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset")
    args = parser.parse_args()
    terminal = carpeta_terminal()
    comun = terminal.parent / "Common" / "Files"
    salida = comun / "Forja" / "golden_valores.csv"
    salida.unlink(missing_ok=True)
    velas = exportar_velas(Almacen(raiz_almacen()), args.dataset, comun)
    compilar(terminal)
    ejecutar(terminal)
    if not salida.exists():
        sys.exit("MT5 no escribió golden_valores.csv; revisa la pestaña Expertos del terminal")
    DESTINO.mkdir(parents=True, exist_ok=True)
    for origen in (velas, salida):
        with origen.open("rb") as f, gzip.open(DESTINO / f"{origen.name}.gz", "wb", 9) as g:
            shutil.copyfileobj(f, g)
    print(f"golden copiados a {DESTINO}")


if __name__ == "__main__":
    main()
