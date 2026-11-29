# ruff: noqa
"""Fase 23, paso 0.3: sortea el piloto de 60 estrategias de las 1.097 únicas, ANTES del triaje, con
semilla fija y reparto proporcional por plataforma (al menos una por plataforma con estrategias). Las
20 de berlinguyinca de la fase 21 no entran: se reutilizan.

Uso: uv run python docs/bots-abiertos/scripts/piloto.py
"""

import json
import random
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
EXTRAIDO = RAIZ / "docs" / "bots-abiertos" / "extraido"
SEMILLA = 20261129
N = 60

filas = []
for f in sorted(EXTRAIDO.glob("*.jsonl")):
    for linea in f.read_text(encoding="utf-8").splitlines():
        r = json.loads(linea)
        if r["tipo"] in ("apoyo", "demo de la librería", "descripción") or r.get("duplicado_de") or r.get("mismo_nombre_que"):
            continue
        if "berlinguyinca" in r["ruta"]:
            continue
        filas.append(f"bots:{r['fuente']}/{r['ruta']}|{r['plataforma']}")
por = defaultdict(list)
for x in sorted(filas):
    por[x.split("|")[1]].append(x.split("|")[0])
total = sum(len(v) for v in por.values())
cuota = {p: max(1, round(N * len(v) / total)) for p, v in por.items()}
while sum(cuota.values()) > N:
    p = max(cuota, key=lambda k: cuota[k])
    cuota[p] -= 1
while sum(cuota.values()) < N:
    p = max(por, key=lambda k: len(por[k]) / cuota[k])
    cuota[p] += 1
rng = random.Random(SEMILLA)
piloto = []
for p in sorted(por):
    piloto += [{"id": i, "plataforma": p} for i in rng.sample(por[p], cuota[p])]
salida = RAIZ / "docs" / "bots23" / "piloto.json"
salida.write_text(json.dumps({"semilla": SEMILLA, "universo": total, "cuotas": cuota, "piloto": piloto},
                             indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print(total, cuota)
