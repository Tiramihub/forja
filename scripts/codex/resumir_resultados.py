"""Resume en tablas markdown los resultados de las validaciones S03 y de las medidas hasta 2017."""
import glob
import json

print("S03 (validación completa, hasta el corte del holdout)")
print("| Activo | Periodo | Op. | PF | Sharpe | Neto % anual | DD % | Sharpe prueba | t beta | dif. fuera R | Veredicto |")
for p in sorted(glob.glob("data_store/resultados/validacion-*/informe.json")):
    d = json.load(open(p, encoding="utf-8"))
    if not d["estrategia"]["id"].startswith("codex-s03"):
        continue
    t, b = d["tramos"]["total"], d["beta"]
    print(f"| {d['simbolo']} | {t['desde']//10**18 and ''}{d['tramos']['total']['desde']} | {t['operaciones']} | {t['pf']:.2f} | {t['sharpe']:.2f} | {t['retorno_anual_pct']:.2f} | {t['max_dd_pct']:.1f} | {d['tramos']['prueba']['sharpe']:.2f} | {b['t']:.2f} | {b['diferencia_oos']:.3f} | {d['veredicto']} |")
print()
print("Hasta 2017-12-31")
print("| Regla | Activo | Desde | Op. | PF | Sharpe | t beta | media R real | media R ref |")
for p in sorted(glob.glob("docs/codex/resultados/*-hasta2017.json")):
    d = json.load(open(p, encoding="utf-8"))
    t, b = d["total"], d["beta"]
    print(f"| {p.split('/')[-1][:3]} | {d['simbolo']} | {d['desde']} | {t['operaciones']} | {t['pf']:.2f} | {t['sharpe']:.2f} | {b['t']:.2f} | {b['media_real_R']:.3f} | {b['media_referencia_R']:.3f} |")
