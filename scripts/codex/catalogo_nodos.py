"""Imprime la firma de unos tipos de nodo del catálogo (solo lectura)."""
import sys
sys.path.insert(0, ".")
from core.graph.catalogo import CATALOGO  # noqa: E402

for t in sys.argv[1:]:
    n = CATALOGO.obtener(t)
    print(t, "| entradas", list(n.entradas), "| salidas", list(n.salidas))
    for k, v in n.params.items():
        print("    ", k, v)
