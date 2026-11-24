"""Resume en tablas markdown los resultados de las validaciones S03 y de las medidas hasta 2017."""

import glob
import json
from pathlib import Path


def fila(celdas: list[object]) -> str:
    return "| " + " | ".join(str(c) for c in celdas) + " |"


print("S03 (validación completa, hasta el corte del holdout)")
print(fila(["Activo", "Periodo", "Op.", "PF", "Sharpe", "Neto % anual", "DD %",
            "Sharpe prueba", "t beta", "dif. fuera R", "Veredicto"]))  # fmt: skip
for p in sorted(glob.glob("data_store/resultados/validacion-*/informe.json")):
    d = json.loads(Path(p).read_text(encoding="utf-8"))
    if not d["estrategia"]["id"].startswith("codex-s03"):
        continue
    t, b = d["tramos"]["total"], d["beta"]
    print(fila([d["simbolo"], t["desde"], t["operaciones"], f"{t['pf']:.2f}",
                f"{t['sharpe']:.2f}", f"{t['retorno_anual_pct']:.2f}", f"{t['max_dd_pct']:.1f}",
                f"{d['tramos']['prueba']['sharpe']:.2f}", f"{b['t']:.2f}",
                f"{b['diferencia_oos']:.3f}", d["veredicto"]]))  # fmt: skip
print()
print("Hasta 2017-12-31")
print(fila(["Regla", "Activo", "Desde", "Op.", "PF", "Sharpe", "t beta", "media R real",
            "media R ref"]))  # fmt: skip
for p in sorted(glob.glob("docs/codex/resultados/*-hasta2017.json")):
    d = json.loads(Path(p).read_text(encoding="utf-8"))
    t, b = d["total"], d["beta"]
    print(fila([Path(p).name[:3], d["simbolo"], d["desde"], t["operaciones"], f"{t['pf']:.2f}",
                f"{t['sharpe']:.2f}", f"{b['t']:.2f}", f"{b['media_real_R']:.3f}",
                f"{b['media_referencia_R']:.3f}"]))  # fmt: skip
