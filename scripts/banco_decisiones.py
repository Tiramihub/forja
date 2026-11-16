"""Aplica a las fichas las decisiones de `docs/banco/decisiones.json` (quién decide si una ficha
dudosa o ambigua se monta en binarias). Las decide el modelo que coordina, nunca un modelo pequeño
solo, y quedan escritas antes de medir nada.

Una decisión `si` sobre una ficha con ambigüedades las pasa a `ambiguedades_resueltas`, con la
resolución al lado. Se puede repetir: da el mismo resultado.

Uso: uv run python -m scripts.banco_decisiones
"""

import json
from pathlib import Path

from core.banco.ficha import validar_ficha

RAIZ = Path(__file__).resolve().parents[1]
BANCO = RAIZ / "docs" / "banco"


def aplicar(banco: Path = BANCO) -> dict[str, int]:
    d = json.loads((banco / "decisiones.json").read_text(encoding="utf-8"))
    quien = d["decidido_por"]
    cuenta = {"si": 0, "no": 0}
    for fid, dec in sorted(d["fichas"].items()):
        ruta = banco / "fichas" / f"{fid}.json"
        f = json.loads(ruta.read_text(encoding="utf-8"))
        f["montable_binaria"] |= {"decision": dec["decision"], "decidido_por": quien}
        if dec["decision"] == "si" and f["ambiguedades"]:
            f["ambiguedades_resueltas"] = [f"{a} → {dec['motivo']}" for a in f["ambiguedades"]]
            f["ambiguedades"] = []
        ficha = validar_ficha(f)
        ruta.write_text(
            json.dumps(ficha.model_dump(mode="json"), ensure_ascii=False, indent=1),
            encoding="utf-8",
        )
        cuenta[dec["decision"]] += 1
    return cuenta


if __name__ == "__main__":
    print(aplicar())
