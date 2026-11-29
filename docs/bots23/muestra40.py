# ruff: noqa: E501
"""Fase 23, parte B (plan §3.1): sortea la muestra nueva de 40 estrategias de freqtrade, ANTES de leer
ninguna, con semilla fija. Salen de dentro del triaje (`regla_triaje` nula), fuera del piloto de 60 y
fuera de las 20 de berlinguyinca de la fase 21 (ya leídas). Se leen con el esquema 2.

Uso: uv run python docs/bots23/muestra40.py
"""

import json
import random
from pathlib import Path

B = Path(__file__).resolve().parent
SEMILLA = 20261130
N = 40


def main() -> int:
    piloto = {p["id"] for p in json.loads((B / "piloto.json").read_text(encoding="utf-8"))["piloto"]}
    triaje = [json.loads(x) for x in (B / "triaje.jsonl").read_text(encoding="utf-8").splitlines()]
    universo = sorted(
        t["id"]
        for t in triaje
        if t["plataforma"] == "freqtrade"
        and not t["regla_triaje"]
        and t["id"] not in piloto
        and "berlinguyinca" not in t["id"]
    )
    muestra = sorted(random.Random(SEMILLA).sample(universo, N))
    candidatos = []
    for i in muestra:
        owner, name, ruta = i[len("bots:") :].split("/", 2)
        candidatos.append({"repo_id": f"{owner}__{name}", "ruta": ruta})
    (B / "muestra40.json").write_text(
        json.dumps({"semilla": SEMILLA, "universo": len(universo), "muestra": muestra}, indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (B / "candidatos-muestra40.json").write_text(
        json.dumps({"nota": "La muestra nueva de 40 de freqtrade (muestra40.json), esquema 2.", "candidatos": candidatos}, indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(len(universo), "en el universo;", N, "sorteadas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
