# ruff: noqa: E501
"""Fase 23, paso 0: lo que dice el piloto (fichas de Sonnet revisadas por Opus) sobre las 1.097.

- Montables por plataforma, extrapoladas con pesos por estrato (las de dentro del triaje) e intervalo
  de Wilson.
- Piezas que faltan: las `PIEZA:` de `montable_spot.falta`, agrupadas; «desbloquea» = único bloqueo.
- Error del triaje: lo que el triaje sacó o dejó y la lectura del piloto contradice.
- Discrepancia de la revisión, «mira el futuro», tiempo y potencia.

Uso: uv run python docs/bots23/paso0.py
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
B = RAIZ / "docs" / "bots23"

# Grupos de piezas (por palabras clave, en este orden). «ya existe» son marcas equivocadas de la ficha.
GRUPOS = [
    (
        "ya existe en Forja (marca equivocada)",
        r"stop fijo en %|stop en %|bollinger sobre (el )?precio t[ií]pico|volumen frente a su media|media del volumen",
    ),
    ("ROI escalonado por tiempo", r"roi escalonado|escalonad[oa] por tiempo"),
    (
        "objetivo en % (ROI de un tramo)",
        r"roi de un (solo )?tramo|objetivo en %|objetivo fijo en %|roi [uú]nico",
    ),
    (
        "trailing en % o stop que sube",
        r"trailing|stop (personalizado|escalonado|que sube|din[aá]mico)|stop por tramos",
    ),
    (
        "salida personalizada por código",
        r"salida(s)? (por beneficio|personalizada|custom)|custom_exit|custom_sell",
    ),
    ("otra temporalidad o alineación", r"alinea|informativ|otra temporalidad|m3|h1 alineado"),
    (
        "indicador que no está",
        r"indicador|ewo|cti|rmi|pmax|cmf|crsi|momdiv|stochrsi de ta-lib|ssl|t3|vwma|zlema|heikin",
    ),
    ("valor o umbral sin resolver", r"valor del|umbral|periodo del"),
]


def grupo(p: str) -> str:
    low = p.lower()
    for nombre, pat in GRUPOS:
        if re.search(pat, low):
            return nombre
    return "otras"


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def main() -> int:
    piloto = json.loads((B / "piloto.json").read_text(encoding="utf-8"))["piloto"]
    triaje = {
        json.loads(x)["id"]: json.loads(x)
        for x in (B / "triaje.jsonl").read_text(encoding="utf-8").splitlines()
    }
    indice = json.loads((B / "fichas" / "_indice.json").read_text(encoding="utf-8"))
    fichas = {}
    for f in (B / "fichas").glob("*.json"):
        if f.name.startswith("_"):
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        fichas[d["id"]] = d
    revisiones = {}
    for f in (B / "revision").glob("*.json"):
        if f.name.startswith("_"):
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        revisiones[d["ficha_id"]] = d

    por_plat = defaultdict(lambda: Counter())
    piezas, unicas = Counter(), Counter()
    error = {"fuera_mal": [], "dentro_mal": []}
    futuro = Counter()
    filas = []
    for p in piloto:
        full = p["id"][len("bots:") :]
        owner, name, ruta = full.split("/", 2)
        clave = f"{owner}__{name}::{ruta}"
        ent = indice.get(clave, {})
        ids = ent.get("fichas") or []
        fs = [fichas[i] for i in ids if i in fichas]
        tr = triaje.get(p["id"], {})
        regla = tr.get("regla_triaje")
        plat = p["plataforma"]
        por_plat[plat]["leidos"] += 1
        estrategia_direccional = False
        for d in fs:
            ms = d.get("montable_spot") or {}
            prop = ms.get("propuesta") or "no"
            marcas_raras = any(
                (d.get(k) or {}).get("valor") == "si"
                for k in ("rejilla", "martingala", "arbitraje", "usa_ticks")
            )
            if not marcas_raras:
                estrategia_direccional = True
            pz = [x.strip() for x in (ms.get("falta") or "").split("PIEZA:")[1:]]
            grupos = sorted({grupo(x) for x in pz} - {"ya existe en Forja (marca equivocada)"})
            for gname in {grupo(x) for x in pz}:
                piezas[gname] += 1
            amb = d.get("ambiguedades") or []
            if prop != "si" and len(grupos) == 1 and not amb:
                unicas[grupos[0]] += 1
            fut = (d.get("repinta") or {}).get("valor") or "—"
            futuro[fut] += 1
            rev = revisiones.get(d["id"])
            disc = bool(
                rev
                and (
                    any(c["resultado"] == "discrepancia" for c in rev["comprobaciones"])
                    or rev.get("otras_discrepancias")
                )
            )
            por_plat[plat]["fichas"] += 1
            por_plat[plat][f"montable_{prop}"] += 1
            filas.append({"id": d["id"], "fichero": p["id"], "plataforma": plat, "montable_spot": prop,
                          "grupos_de_piezas": grupos, "ambiguedades": len(amb), "mira_futuro": fut,
                          "revisada": rev is not None, "discrepancia": disc, "regla_triaje": regla})  # fmt: skip
        if not fs:
            por_plat[plat]["sin_fichas"] += 1
        # error del triaje: T6, T7 y T8 sacan por contenido aunque sea una estrategia; no cuentan
        if regla and regla not in ("T6", "T7", "T8") and estrategia_direccional:
            error["fuera_mal"].append({"fichero": p["id"], "regla": regla})
        if not regla and not estrategia_direccional:
            error["dentro_mal"].append(
                {
                    "fichero": p["id"],
                    "motivo": ent.get("motivo_sin_fichas")
                    or "solo marcas de rejilla/arbitraje/martingala/ticks",
                }
            )

    # extrapolación por estratos (las que quedan dentro del triaje)
    dentro = Counter(t["plataforma"] for t in triaje.values() if not t["regla_triaje"])
    est, var = 0.0, 0.0
    tabla = []
    for plat, c in sorted(por_plat.items()):
        n = c["leidos"]
        k = sum(1 for f in filas if f["plataforma"] == plat and f["montable_spot"] == "si")
        kd = sum(
            1 for f in filas if f["plataforma"] == plat and f["montable_spot"] in ("si", "duda")
        )
        w = dentro.get(plat, 0)
        ratio = k / n if n else 0
        est += w * ratio
        var += (w**2) * ratio * (1 - ratio) / max(n, 1)
        lo, hi = wilson(k, n)
        tabla.append({"plataforma": plat, "leidos": n, "fichas": c["fichas"], "sin_fichas": c["sin_fichas"],
                      "montables": k, "montables_o_duda": kd, "dentro_del_triaje": w,
                      "estimadas_montables": round(w * ratio, 1), "intervalo": [round(w * lo, 1), round(w * hi, 1)]})  # fmt: skip
    disc = [f for f in filas if f["revisada"]]
    res = {
        "piloto": len(piloto), "fichas": len(filas),
        "por_plataforma": tabla,
        "estimadas_montables_total": round(est, 1),
        "intervalo_total_aprox": [round(max(0.0, est - 1.96 * math.sqrt(var)), 1), round(est + 1.96 * math.sqrt(var), 1)],
        "piezas_que_aparecen": dict(piezas.most_common()),
        "piezas_unico_bloqueo": dict(unicas.most_common()),
        "error_triaje": {"fuera_mal": error["fuera_mal"], "dentro_mal": error["dentro_mal"],
                         "tasa_fuera_mal": f"{len(error['fuera_mal'])} de {sum(1 for p in piloto if triaje.get(p['id'], {}).get('regla_triaje'))}",
                         "tasa_dentro_mal": f"{len(error['dentro_mal'])} de {sum(1 for p in piloto if not triaje.get(p['id'], {}).get('regla_triaje'))}"},
        "mira_futuro": dict(futuro),
        "revision": {"revisadas": len(disc), "con_discrepancia": sum(1 for f in disc if f["discrepancia"])},
        "filas": filas,
    }  # fmt: skip
    (B / "paso0.json").write_text(
        json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in res.items() if k != "filas"}, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
