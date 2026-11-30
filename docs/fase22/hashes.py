"""Fase 22: los tres hashes de cada grafo, antes y después de los nodos nuevos (ADR-0070).

Recorre los grafos del repo (docs, tests) y los `estrategia.json` del almacén (los congelados y los
registrados). `--guardar` escribe la referencia; sin él, compara con ella y sale con 1 si algún
hash cambia.

Uso: uv run python docs/fase22/hashes.py [--guardar]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from cli.config import raiz_almacen  # noqa: E402
from core.graph.hash import hash_completo, hash_familia, hash_logica  # noqa: E402
from core.graph.migrar import cargar_fichero  # noqa: E402

REPO = RAIZ / "tests" / "fixtures" / "hashes_fase22.json"
ALMACEN = RAIZ / "docs" / "fase22" / "hashes_almacen.json"


def _grafos(base: Path, patrones: list[str]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for pat in patrones:
        for f in sorted(base.glob(pat)):
            try:
                g = cargar_fichero(f)
            except Exception:  # no es un grafo (o no se carga): no cuenta
                continue
            out[f.relative_to(base).as_posix()] = [
                hash_logica(g),
                hash_familia(g),
                hash_completo(g),
            ]
    return out


def repo() -> dict[str, list[str]]:
    return _grafos(RAIZ, ["docs/**/*.json", "tests/fixtures/**/*.json", "tests/paridad/**/*.json"])


def almacen() -> dict[str, list[str]]:
    return _grafos(Path(raiz_almacen()), ["resultados/*/estrategia.json"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--guardar", action="store_true")
    args = ap.parse_args()
    actual = {"repo": repo(), "almacen": almacen()}
    if args.guardar:
        REPO.write_text(
            json.dumps(actual["repo"], indent=0, sort_keys=True) + "\n", encoding="utf-8"
        )
        ALMACEN.write_text(
            json.dumps(actual["almacen"], indent=0, sort_keys=True) + "\n", encoding="utf-8"
        )
        print(f"repo: {len(actual['repo'])} grafos; almacén: {len(actual['almacen'])}")
        return 0
    malos = 0
    for nombre, ruta in (("repo", REPO), ("almacen", ALMACEN)):
        antes = json.loads(ruta.read_text(encoding="utf-8"))
        for k, v in antes.items():
            if k in actual[nombre] and actual[nombre][k] != v:
                malos += 1
                print(f"CAMBIA {nombre}: {k}")
        faltan = [k for k in antes if k not in actual[nombre]]
        malos += len(faltan)  # ADR-0072: un grafo que ya no se carga también es un cambio
        print(f"{nombre}: {len(antes)} en la referencia, {len(faltan)} ya no se cargan")
    print("iguales" if not malos else f"{malos} cambian")
    return 1 if malos else 0


if __name__ == "__main__":
    raise SystemExit(main())
