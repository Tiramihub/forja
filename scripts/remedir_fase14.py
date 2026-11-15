"""Repite, con la medida válida (fase 14, ADR-0060), las 26 parejas de estrategia y activo de la
fase 13 y de la Code Base. Mismos grafos, mismos márgenes y el mismo perfil con que se midieron;
todas, tuvieran o no descartes. No abre ningún holdout. Cada medida va al registro.

Deja `docs/fondeo/remedida-fase14.json`, del que sale `docs/fondeo/diagnostico.md`
(`scripts/diagnostico_fase14.py`). Se puede parar y reanudar: una pareja ya medida se salta.

Uso: uv run python -m scripts.remedir_fase14 [--procesos 4]
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from cli.config import raiz_almacen
from core.data.almacen import Almacen
from core.flujos.fondeo import fondeo
from core.propfirm import PerfilProp
from core.trials.registro import Registro

RAIZ = Path(__file__).resolve().parents[1]
FONDEO = RAIZ / "docs" / "fondeo"
SALIDA = FONDEO / "remedida-fase14.json"
GENERICO = FONDEO / "perfil-generico-2-fases.json"
FTMO = FONDEO / "perfiles" / "ftmo-2-step-100k.json"

# (carpeta, estrategia, activos, perfil): las de la fase 13 se midieron con el perfil genérico;
# las de la Code Base, con el de FTMO 2-Step.
PAREJAS: list[tuple[str, str, tuple[str, ...], Path]] = [
    ("estrategias", "orb-indices-eeuu", ("USA30.IDX", "NQ", "ES"), GENERICO),
    ("estrategias", "orb-indices-europa", ("GDAXI", "EUS.IDX"), GENERICO),
    ("estrategias", "rsi2-indices",
     ("ES", "NQ", "USA30.IDX", "GDAXI", "EUS.IDX", "FRA.IDX", "CHE.IDX"), GENERICO),
    ("estrategias", "rango-asiatico-oro", ("XAUUSD",), GENERICO),
    ("estrategias", "deriva-nocturna", ("ES", "NQ", "USA30.IDX"), GENERICO),
    ("estrategias", "cambio-de-mes", ("ES", "NQ", "USA30.IDX", "GDAXI"), GENERICO),
    ("codebase", "78343-lunes-ibs", ("ES", "GBR.IDX"), FTMO),
    ("codebase", "78293-ruptura-londres", ("XAUUSD",), FTMO),
    ("codebase", "68082-falsa-ruptura", ("XAUUSD", "ES"), FTMO),
    ("codebase", "74135-cruce-ema", ("EURUSD",), FTMO),
]  # fmt: skip


def _fila(r: Any, almacen: Almacen) -> dict[str, Any]:
    d = r.datos
    informe = json.loads(
        (almacen.raiz / d["validacion"]["carpeta"] / "informe.json").read_text(encoding="utf-8")
    )
    return {
        "carpeta": r.carpeta.relative_to(almacen.raiz).as_posix(),
        "validacion": d["validacion"]["carpeta"],
        "veredicto": d["validacion"]["veredicto"],
        "motivos": informe["motivos"],
        "explicacion": informe["explicacion"],
        "capas": [{k: c[k] for k in ("clave", "estado")} for c in informe["capas"]],
        "tramos": {
            t: {k: informe["tramos"][t].get(k) for k in ("operaciones", "neto", "pf", "sharpe")}
            for t in ("entrenamiento", "prueba", "total")
        },
        "descartes": d["validacion"]["descartes"],
        "criterio": d["criterio"],
        "operabilidad": (d["prop"] or {}).get("operabilidad"),
        "confirmado": (d["prop"] or {}).get("confirmado"),
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--procesos", type=int, default=4)
    args = p.parse_args()
    filas: dict[str, Any] = json.loads(SALIDA.read_text("utf-8")) if SALIDA.exists() else {}
    almacen = Almacen(raiz_almacen())
    for carpeta, nombre, activos, perfil_ruta in PAREJAS:
        perfil = PerfilProp.model_validate(json.loads(perfil_ruta.read_text("utf-8")))
        for simbolo in activos:
            clave = f"{nombre}|{simbolo}"
            if clave in filas:
                continue
            with Registro(almacen.raiz / "forja.sqlite") as registro:
                r = fondeo(FONDEO / carpeta / f"{nombre}.json", simbolo, perfil, almacen=almacen,
                           registro=registro, procesos=args.procesos)  # fmt: skip
            filas[clave] = _fila(r, almacen) | {"perfil": perfil_ruta.name}
            SALIDA.write_text(
                json.dumps(filas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            f = filas[clave]
            print(clave, f["veredicto"], f["motivos"], f["descartes"])
            sys.stdout.flush()
    print(f"{len(filas)} parejas en {SALIDA}")


if __name__ == "__main__":
    main()
