"""Vuelca cada hoja de cada .xlsx a un .txt en un directorio de salida (solo lectura)."""

import os
import re
import sys

import openpyxl

salida = sys.argv[1]
os.makedirs(salida, exist_ok=True)
for ruta in sys.argv[2:]:
    base = re.sub(r"\W+", "_", os.path.basename(ruta))[:40]
    wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    for ws in wb.worksheets:
        nom = re.sub(r"\W+", "_", ws.title)
        with open(os.path.join(salida, f"{base}__{nom}.txt"), "w", encoding="utf-8") as f:
            for fila in ws.iter_rows(values_only=True):
                v = ["" if c is None else str(c).replace("\n", " / ") for c in fila]
                while v and v[-1] == "":
                    v.pop()
                if v:
                    f.write(" | ".join(v) + "\n")
