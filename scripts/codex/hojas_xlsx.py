"""Lista hojas y dimensiones de uno o varios .xlsx (solo lectura)."""

import sys

import openpyxl

for ruta in sys.argv[1:]:
    wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    print("##", ruta.split("Codex")[-1])
    for ws in wb.worksheets:
        print("  ", ws.title, ws.max_row, ws.max_column)
