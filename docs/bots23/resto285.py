# ruff: noqa: E501
"""Fase 23, parte B (plan §3.2, aprobado por Adrián el 2026-11-30): las 285 de freqtrade de dentro del
triaje, fuera del piloto y de la fase 21. Las 40 de la muestra ya están leídas; este script escribe la
lista de las 245 que faltan, antes de leerlas. Mismo universo que `muestra40.py`.

Uso: uv run python docs/bots23/resto285.py
"""

import json
from pathlib import Path

B = Path(__file__).resolve().parent


def main() -> int:
    piloto = {p["id"] for p in json.loads((B / "piloto.json").read_text(encoding="utf-8"))["piloto"]}
    muestra = set(json.loads((B / "muestra40.json").read_text(encoding="utf-8"))["muestra"])
    triaje = [json.loads(x) for x in (B / "triaje.jsonl").read_text(encoding="utf-8").splitlines()]
    universo = sorted(
        t["id"]
        for t in triaje
        if t["plataforma"] == "freqtrade"
        and not t["regla_triaje"]
        and t["id"] not in piloto
        and "berlinguyinca" not in t["id"]
    )
    resto = [i for i in universo if i not in muestra]
    candidatos = []
    for i in resto:
        owner, name, ruta = i[len("bots:") :].split("/", 2)
        candidatos.append({"repo_id": f"{owner}__{name}", "ruta": ruta})
    (B / "resto285.json").write_text(
        json.dumps({"universo": len(universo), "ya_leidas": len(muestra), "resto": resto}, indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (B / "candidatos-resto285.json").write_text(
        json.dumps({"nota": "Las 245 de freqtrade que faltan de las 285 (resto285.json), esquema 2.", "candidatos": candidatos}, indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(len(universo), "en el universo;", len(resto), "por leer")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
