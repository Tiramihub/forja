"""Lista columnas elegidas de un volcado .txt (separador ' | ')."""

import sys
from pathlib import Path

ruta, cols, ini = sys.argv[1], [int(c) for c in sys.argv[2].split(",")], int(sys.argv[3])
ancho = int(sys.argv[4]) if len(sys.argv) > 4 else 90
for i, linea in enumerate(Path(ruta).read_text(encoding="utf-8").splitlines()):
    if i < ini:
        continue
    p = linea.split(" | ")
    print(" | ".join((p[c] if c < len(p) else "")[:ancho] for c in cols))
