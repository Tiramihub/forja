"""Ejecuta `mql/export_scripts/exportar_datos.mq5` en el terminal de MT5 del PC.

Compila el script con MetaEditor, lanza el terminal con un `.ini` que lo ejecuta sobre el
símbolo y el periodo pedidos, y deja el CSV en `Common\\Files\\Forja\\`. Ese CSV se importa
después con `forja datos importar --fuente mt5 --fichero ...`.

Uso: `uv run python -m scripts.exportar_mt5 EURUSD M15 [--barras 20000]`
"""

import argparse
import subprocess
import sys

from scripts.golden_mt5 import MT5, RAIZ, carpeta_terminal


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("simbolo")
    parser.add_argument("periodo")
    parser.add_argument("--barras", type=int, default=20_000)
    args = parser.parse_args()
    terminal = carpeta_terminal()
    destino = terminal / "MQL5" / "Scripts" / "Forja"
    destino.mkdir(parents=True, exist_ok=True)
    fuente = RAIZ / "mql" / "export_scripts" / "exportar_datos.mq5"
    texto = fuente.read_text(encoding="utf-8").replace(
        "input int  InpBarras = 100000;", f"input int  InpBarras = {args.barras};"
    )
    mq5 = destino / fuente.name
    mq5.write_text(texto, encoding="utf-16")
    log = destino / "compilacion_datos.log"
    subprocess.run([str(MT5 / "MetaEditor64.exe"), f"/compile:{mq5}", f"/log:{log}"], check=False)
    registro = log.read_bytes().decode("utf-16", errors="ignore")
    if " 0 error" not in registro:
        sys.exit(f"la compilación falló:\n{registro}")
    ini = terminal / "forja_datos.ini"
    ini.write_text(
        f"[StartUp]\nScript=Forja\\exportar_datos\nSymbol={args.simbolo}\n"
        f"Period={args.periodo}\nShutdownTerminal=1\n",
        encoding="utf-16",
    )
    subprocess.run([str(MT5 / "terminal64.exe"), f"/config:{ini}"], check=False, timeout=900)
    salida = terminal.parent / "Common" / "Files" / "Forja" / f"{args.simbolo}_{args.periodo}.csv"
    if not salida.exists():
        sys.exit("MT5 no escribió el CSV; revisa la pestaña Expertos del terminal")
    print(salida)


if __name__ == "__main__":
    main()
