"""Vuelca un .xlsx a texto (solo lectura; no ejecuta nada del fichero)."""

import sys

import openpyxl

ruta = sys.argv[1]
maxf = int(sys.argv[2]) if len(sys.argv) > 2 else 60
solo = sys.argv[3] if len(sys.argv) > 3 else None
wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
for ws in wb.worksheets:
    if solo and ws.title != solo:
        continue
    print(f"=== HOJA {ws.title} ({ws.max_row}x{ws.max_column})")
    for i, fila in enumerate(ws.iter_rows(values_only=True)):
        if i >= maxf:
            print("...")
            break
        v = ["" if c is None else str(c)[:70] for c in fila]
        while v and v[-1] == "":
            v.pop()
        if v:
            print(" | ".join(v))
