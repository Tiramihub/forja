"""Ejecuta `mql/export_scripts/exportar_datos.mq5` en el terminal de MT5 del PC y deja el CSV en
`Common\\Files\\Forja\\`. Ese CSV se importa después con
`forja datos importar --fuente mt5 --fichero ...`.

Uso: `uv run python -m scripts.exportar_mt5 EURUSD M15 [--barras 20000]`
"""

import argparse

from core.mql.tester import exportar_barras


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("simbolo")
    parser.add_argument("periodo")
    parser.add_argument("--barras", type=int, default=20_000)
    args = parser.parse_args()
    print(exportar_barras(args.simbolo, args.periodo, args.barras))


if __name__ == "__main__":
    main()
