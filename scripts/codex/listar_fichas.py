"""Lista columnas elegidas de un volcado .txt (separador ' | ')."""
import sys
ruta, cols, ini = sys.argv[1], [int(c) for c in sys.argv[2].split(",")], int(sys.argv[3])
ancho = int(sys.argv[4]) if len(sys.argv) > 4 else 90
for i, l in enumerate(open(ruta, encoding="utf-8")):
    if i < ini:
        continue
    p = l.rstrip("\n").split(" | ")
    print(" | ".join((p[c] if c < len(p) else "")[:ancho] for c in cols))
