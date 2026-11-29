# ruff: noqa  (herramienta de una vez de la búsqueda de bots abiertos; se lee como texto, no ejecuta nada descargado)
"""Clasifica cada registro extraído (estrategia o apoyo), marca duplicados por contenido y por
nombre, y escribe el catálogo en el repo: un JSONL por fuente (con el código de entrada y salida
cuando la licencia lo permite) y una tabla legible por fuente."""

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

extraido = Path(sys.argv[1])
repo_docs = Path(sys.argv[2])
(repo_docs / "extraido").mkdir(parents=True, exist_ok=True)
(repo_docs / "fuentes").mkdir(parents=True, exist_ok=True)


def tipo(r):
    lg = r.get("logica") or {}
    p, plat = r["ruta"], r["plataforma"]
    claves = set(lg)
    if plat == "freqtrade":
        return "estrategia" if claves & {"populate_entry_trend", "populate_buy_trend"} else "apoyo"
    if plat == "jesse":
        return "estrategia" if claves & {"should_long", "should_short"} else "apoyo"
    if plat == "octobot":
        if "/Mode/" in p:
            return "modo de trading" if not p.endswith("__init__.py") else "apoyo"
        return (
            "evaluador (señal)"
            if claves & {"eval_impl", "ohlcv_callback", "evaluate", "_trigger_evaluation"}
            else "apoyo"
        )
    if plat == "hummingbot":
        if claves & {
            "get_signal",
            "update_processed_data",
            "on_tick",
            "create_proposal",
            "determine_executor_actions",
            "create_actions_proposal",
        }:
            return "estrategia"
        return "apoyo"
    if plat == "superalgos":
        return (
            "sistema de trading"
            if r.get("estrategias_internas")
            or r.get("condiciones")
            or r.get("descripcion")
            or "Trading-Systems/" in p
            else "apoyo"
        )
    if plat == "zenbot":
        return "estrategia" if "onPeriod" in claves else "apoyo"
    if plat == "gekko":
        return "estrategia" if "check" in claves else "apoyo"
    if plat == "backtrader":
        cuerpo = " ".join(v for v in lg.values() if isinstance(v, str))
        return (
            "estrategia"
            if "next" in claves and re.search(r"\.(buy|sell|order_target|close)\(", cuerpo)
            else "demo de la librería"
        )
    if plat == "lumibot":
        return "estrategia" if "on_trading_iteration" in claves else "apoyo"
    if plat == "nautilus":
        return "estrategia" if p.endswith("README.md") else "apoyo"
    if plat == "crypto-trading-bot":
        return (
            "estrategia"
            if p.endswith(".ts") and claves & {"execute", "period"}
            else ("descripción" if p.endswith(".md") else "apoyo")
        )
    if plat == "wolfbot":
        return "estrategia" if claves & {"checkIndicators", "tick", "candleTick"} else "apoyo"
    if plat == "backtesting.py":
        return "estrategia" if "next" in claves else "apoyo"
    if plat == "opentrader":
        return (
            "estrategia"
            if re.search(r"templates?/[^/]+\.ts$", p) and not p.endswith(("index.ts", "types.ts"))
            else "apoyo"
        )
    if plat == "fastquant":
        return (
            "estrategia"
            if claves & {"buy_signal", "next"} and not p.endswith(("base.py", "__init__.py"))
            else "apoyo"
        )
    if plat == "crypto-signal":
        return "indicador (señal)" if "analyze" in claves else "apoyo"
    return "apoyo"


todos = []
orden = list(json.load(open(sys.argv[3], encoding="utf-8")))
for f in sorted(
    extraido.glob("*.jsonl"),
    key=lambda x: (
        orden.index(x.stem.replace("__", "/", 1)) if x.stem.replace("__", "/", 1) in orden else 99
    ),
):
    for linea in f.read_text(encoding="utf-8").splitlines():
        r = json.loads(linea)
        r["tipo"] = tipo(r)
        todos.append(r)

primero_nombre = {}
for r in todos:
    if r["tipo"] in ("apoyo", "demo de la librería", "descripción"):
        continue
    clave = (r["plataforma"], (r["nombre"] or "").lower())
    if clave in primero_nombre and not r["duplicado_de"]:
        r["mismo_nombre_que"] = primero_nombre[clave]
    primero_nombre.setdefault(clave, f"{r['fuente']}/{r['ruta']}")

por_fuente = defaultdict(list)
for r in todos:
    por_fuente[r["fuente"]].append(r)

resumen = []
for fuente, filas in por_fuente.items():
    nombre = fuente.replace("/", "__")
    with open(repo_docs / "extraido" / f"{nombre}.jsonl", "w", encoding="utf-8") as o:
        for r in filas:
            o.write(json.dumps(r, ensure_ascii=False) + "\n")
    est = [r for r in filas if r["tipo"] not in ("apoyo", "demo de la librería", "descripción")]
    unicas = [r for r in est if not r["duplicado_de"] and not r.get("mismo_nombre_que")]
    tipos = Counter(r["tipo"] for r in est)
    tf = Counter(r.get("temporalidad") or "—" for r in est)
    resumen.append(
        {
            "fuente": fuente,
            "plataforma": filas[0]["plataforma"],
            "licencia": filas[0]["licencia"],
            "ficheros": len(filas),
            "estrategias": len(est),
            "unicas": len(unicas),
            "tipos": dict(tipos),
            "temporalidades": dict(tf.most_common(6)),
        }
    )
    lineas = [
        f"# {fuente}",
        "",
        f"Plataforma: {filas[0]['plataforma']}. Licencia: {filas[0]['licencia']}. "
        f"Ficheros leídos: {len(filas)}; estrategias: {len(est)}; únicas: {len(unicas)}.",
        "",
    ]
    if filas[0]["licencia"] in ("sin licencia", "NOASSERTION"):
        lineas += [
            "**Sin licencia:** no se copia su código; solo el nombre, los indicadores y el enlace.",
            "",
        ]
    lineas += [
        "| Estrategia | Tipo | Temporalidad | Indicadores | Stop | Objetivo (ROI) | Duplicada | Enlace |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in sorted(est, key=lambda x: (x["nombre"] or "").lower()):
        roi = (r.get("minimal_roi") or "").replace("\n", " ").replace("|", "/")
        roi = (roi[:40] + "…") if len(roi) > 40 else roi
        dup = "sí" if r["duplicado_de"] else ("mismo nombre" if r.get("mismo_nombre_que") else "")
        ind = ", ".join(r.get("indicadores", [])[:8])
        lineas.append(
            f"| {r['nombre']} | {r['tipo']} | {r.get('temporalidad') or '—'} | {ind} | "
            f"{r.get('stoploss') or '—'} | {roi or '—'} | {dup} | [código]({r['url']}) |"
        )
    lineas += [
        "",
        "El código de entrada y salida de cada una (si la licencia lo permite) está en "
        f"`../extraido/{nombre}.jsonl`.",
        "",
    ]
    (repo_docs / "fuentes" / f"{nombre}.md").write_text("\n".join(lineas), encoding="utf-8")

json.dump(
    sorted(resumen, key=lambda x: -x["estrategias"]),
    open(repo_docs / "resumen.json", "w", encoding="utf-8"),
    indent=1,
    ensure_ascii=False,
)
tot = Counter()
for x in resumen:
    tot["ficheros"] += x["ficheros"]
    tot["estrategias"] += x["estrategias"]
    tot["unicas"] += x["unicas"]
print(dict(tot))
for x in sorted(resumen, key=lambda x: -x["estrategias"]):
    print(
        f"{x['fuente']:45s} {x['licencia']:12s} fich {x['ficheros']:4d} est {x['estrategias']:4d} unic {x['unicas']:4d} {x['tipos']}"
    )
