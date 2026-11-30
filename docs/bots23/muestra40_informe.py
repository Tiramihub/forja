# ruff: noqa: E501
"""Fase 23, parte B (plan §3.1): lo que dice la muestra nueva de 40 de freqtrade, leída con el esquema 2
(Sonnet escribe, Opus revisa), sobre las 285 de freqtrade de dentro del triaje que quedan por leer.

- **Montables** de dos formas: la propuesta del modelo (`montable_spot.propuesta`) y el veredicto
  determinista (`evaluar_ficha_spot`: algún lado montado con sus salidas). La cifra que cuenta es la
  determinista **y** sin discrepancia alta de la revisión.
- Estimación sobre el universo, con intervalo de Wilson.
- Las piezas que faltan (`PIEZA:`), las causas del generador y las salidas que usan las fichas.

Uso: uv run python docs/bots23/muestra40_informe.py [--todas]

Con `--todas`, las 285 (la muestra y las 245 restantes) en `informe285.json`.
"""

from __future__ import annotations

import json
import math
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from core.banco.ficha import validar_ficha  # noqa: E402
from core.banco.generador_autor import evaluar_ficha_spot  # noqa: E402

B = RAIZ / "docs" / "bots23"


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def discrepancia_alta(rev: dict | None) -> bool:
    if rev is None:
        return False
    if any(c["resultado"] == "discrepancia" for c in rev["comprobaciones"]):
        return True
    return any((o.get("gravedad") == "alta") for o in rev.get("otras_discrepancias") or [])


def main(argv: list[str] | None = None) -> int:
    todas = "--todas" in (sys.argv[1:] if argv is None else argv)
    m = json.loads((B / "muestra40.json").read_text(encoding="utf-8"))
    if todas:  # las 285 enteras (plan §3.2): un recuento, no una estimación
        m["muestra"] = sorted(m["muestra"] + json.loads((B / "resto285.json").read_text(encoding="utf-8"))["resto"])
        m["universo"] = len(m["muestra"])
    indice = json.loads((B / "fichas" / "_indice.json").read_text(encoding="utf-8"))
    fallos = json.loads((B / "fichas" / "_fallos.json").read_text(encoding="utf-8")) if (B / "fichas" / "_fallos.json").exists() else {}
    filas, causas, piezas, usos = [], Counter(), Counter(), Counter()
    leidos = sin_fichas = 0
    for i in m["muestra"]:
        owner, name, ruta = i[len("bots:") :].split("/", 2)
        clave = f"{owner}__{name}::{ruta}"
        ent = indice.get(clave)
        if ent is None:
            filas.append({"fichero": i, "estado": "sin leer", "motivo": fallos.get(clave)})
            continue
        leidos += 1
        ids = ent.get("fichas") or []
        if not ids:
            sin_fichas += 1
            filas.append({"fichero": i, "estado": "sin fichas", "motivo": ent.get("motivo_sin_fichas")})
            continue
        for fid in ids:
            f = validar_ficha(json.loads((B / "fichas" / f"{fid}.json").read_text(encoding="utf-8")))
            rp = B / "revision" / f"{fid}.json"
            rev = json.loads(rp.read_text(encoding="utf-8")) if rp.exists() else None
            ev = evaluar_ficha_spot(f)
            for c in ev.causas:
                causas[c] += 1
            for lado, mo in ev.lados.items():
                for x in mo.faltas:
                    causas[f"{lado}: {x}"] += 1
            for p in (f.montable_spot.falta or "").split("PIEZA:")[1:]:
                piezas[p.strip().rstrip(".").lower()[:80]] += 1
            s = f.salidas
            if s is not None:
                usos[f"stop {s.stop.tipo}"] += 1
                usos[f"objetivo {s.objetivo.tipo}"] += 1
                usos["trailing" if s.trailing else "sin trailing"] += 1
                usos["salida por señal" if s.salida_por_senal else "sin salida por señal"] += 1
                if s.otras:
                    usos["con otras"] += 1
            alta = discrepancia_alta(rev)
            filas.append({
                "fichero": i, "ficha": fid, "version": f.version_esquema,
                "propuesta": f.montable_spot.propuesta, "generador": ev.estado,
                "causas": ev.causas, "lados_montados": [lado for lado, mo in ev.lados.items() if mo.montado],
                "revisada": rev is not None, "discrepancia_alta": alta,
                "cuenta": ev.estado == "montable" and not alta,
            })  # fmt: skip
    # una estrategia (fichero) cuenta si alguna de sus fichas cuenta
    por_fichero: dict[str, bool] = {}
    for r in filas:
        por_fichero[r["fichero"]] = por_fichero.get(r["fichero"], False) or bool(r.get("cuenta"))
    n = len(m["muestra"])
    k = sum(por_fichero.values())
    k_prop = len({r["fichero"] for r in filas if r.get("propuesta") == "si"})
    k_gen = len({r["fichero"] for r in filas if r.get("generador") == "montable"})
    lo, hi = wilson(k, n)
    u = m["universo"]
    res = {
        "muestra": n, "leidos": leidos, "sin_fichas": sin_fichas,
        "fichas": sum(1 for r in filas if "ficha" in r),
        "montables_propuesta_modelo": k_prop,
        "montables_generador": k_gen,
        "montables_que_cuentan": k,
        "proporcion": round(k / n, 3), "intervalo_wilson": [round(lo, 3), round(hi, 3)],
        "universo": u, "estimadas_en_el_universo": round(u * k / n, 1),
        "intervalo_en_el_universo": [round(u * lo, 1), round(u * hi, 1)],
        "causas": dict(causas.most_common()), "piezas": dict(piezas.most_common(25)),
        "salidas_usadas": dict(usos.most_common()),
        "filas": filas,
    }  # fmt: skip
    (B / ("informe285.json" if todas else "muestra40-informe.json")).write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "filas"}, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
