# ruff: noqa: E501
"""Rescate (fase 19): las binarias que ya pasaron un descubrimiento, medidas otra vez con ejecución
degradada (1 min de retraso y medio diferencial en contra, ADR-0066).

Fuentes: las hipótesis de las dos campañas binarias (`resultados/binarias-*`, contrato 3) y las del
banco de la fase 15 (`resultados/banco-60f124b4a7df72cd`, contrato 4). Cada una se mide con
`binaria_regla`, siempre **antes del corte** de su activo (tramo ya visto, el holdout no se toca).
Cada medida queda en el registro como una prueba más. Determinista.

Uso: uv run python docs/fase19/rescate.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from cli.config import raiz_almacen  # noqa: E402
from core.binarias import equilibrio  # noqa: E402
from core.campana.patrones import grafo, juntar, patrones  # noqa: E402
from core.data.almacen import Almacen  # noqa: E402
from core.flujos.binarias import binaria_regla  # noqa: E402
from core.trials.registro import Registro  # noqa: E402

CAMPANAS = ["binarias-13a1d38e470ab2df", "binarias-e43b2aba3a9152b9"]
BANCO = "banco-60f124b4a7df72cd"
DIR = RAIZ / "docs" / "fase19"


def hipotesis(almacen: Almacen) -> list[dict]:
    out: dict[tuple, dict] = {}
    for c in CAMPANAS:
        d = json.loads((almacen.raiz / "resultados" / c / "binarias.json").read_text(encoding="utf-8"))
        for h in d["hipotesis"]:
            clave = (h["simbolo"], h["tf"], tuple(h["claves"]), h["direccion"], h["vencimiento"], "3")
            out.setdefault(clave, {"origen": c, "simbolo": h["simbolo"], "tf": h["tf"],
                                   "nombre": h["patron"], "claves": h["claves"],
                                   "direccion": h["direccion"], "vencimiento": h["vencimiento"],
                                   "contrato": "3", "confirmada": h.get("confirmada", False)})  # fmt: skip
            out[clave]["confirmada"] |= bool(h.get("confirmada"))
    b = json.loads((almacen.raiz / "resultados" / BANCO / "campana.json").read_text(encoding="utf-8"))
    for h in b["hipotesis"]:
        clave = (h["simbolo"], h["tf"], (h["regla"],), h["direccion"], h["vencimiento"], "4")
        out.setdefault(clave, {"origen": BANCO, "simbolo": h["simbolo"], "tf": h["tf"],
                               "nombre": h["regla"], "regla": h["regla"], "direccion": h["direccion"],
                               "vencimiento": h["vencimiento"], "contrato": "4",
                               "confirmada": h.get("candidata", False)})  # fmt: skip
    return list(out.values())


def ruta_grafo(h: dict, tmp: Path, i: int) -> Path:
    if "regla" in h:
        return RAIZ / "docs" / "banco" / "grafos" / f"{h['regla']}.json"
    pats = {p.clave: p for p in patrones(h["tf"])}
    lado = "largo" if h["direccion"] > 0 else "corto"
    g = grafo(juntar([pats[c] for c in h["claves"]]), lado, h["tf"], simbolo=h["simbolo"])
    r = tmp / f"h{i}.json"
    r.write_text(g.model_dump_json(exclude_none=True), encoding="utf-8")
    return r


def main() -> int:
    almacen = Almacen(raiz_almacen())
    hs = hipotesis(almacen)
    print(f"{len(hs)} hipótesis", flush=True)
    filas = []
    with tempfile.TemporaryDirectory() as t, Registro(almacen.raiz / "forja.sqlite") as reg:
        for i, h in enumerate(hs):
            r = binaria_regla(ruta_grafo(h, Path(t), i), h["simbolo"], h["tf"], almacen=almacen,
                              registro=reg, vencimiento=h["vencimiento"], contrato=h["contrato"])  # fmt: skip
            d = r.datos
            fila = {k: h[k] for k in ("origen", "simbolo", "tf", "nombre", "direccion", "vencimiento",
                                      "contrato", "confirmada")} | {"carpeta": r.carpeta.name}  # fmt: skip
            for tramo in ("descubrimiento", "confirmacion", "todo"):
                x = d["medidas"][tramo]
                fila[tramo] = {"n": x["n"], "acierto": x["acierto"], "exigido": x["exigido"]}
                if "degradada" in d:
                    y = d["degradada"]["medidas"][tramo]
                    fila[tramo] |= {"degradada": y["acierto"], "degradada_n": y["n"], "degradada_p": y["p"]}
            filas.append(fila)
            print(f"  {i + 1}/{len(hs)} {h['simbolo']} {h['tf']} {h['nombre'][:40]}: "
                  f"{fila['todo']['acierto']:.3f} -> {fila['todo'].get('degradada', float('nan')):.3f}", flush=True)  # fmt: skip
    eq = equilibrio(0.8)
    sobreviven = [f for f in filas if all((f[t].get("degradada") or 0) > max(eq, f[t]["exigido"]) for t in ("descubrimiento", "confirmacion"))]
    (DIR / "rescate.json").write_text(json.dumps({"equilibrio": eq, "hipotesis": len(filas),
                                                  "sobreviven": len(sobreviven), "filas": filas},
                                                 indent=1, ensure_ascii=False), encoding="utf-8")  # fmt: skip
    print(f"sobreviven con ejecución degradada en descubrimiento y confirmación: {len(sobreviven)} de {len(filas)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
