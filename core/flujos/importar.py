"""La equivalencia de un EA importado (§11; plan de la fase 7, §3): no se da por leer el código.

El EA original y el que genera Forja desde el grafo importado pasan por el tester de MT5 en el
mismo periodo; se comparan sus beneficios netos (los del informe del tester). Con un EA de Forja la
paridad completa ya la da `forja paridad`; esto es para los EAs de fuera.
"""

import json
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

from core.canonico import sha256_canonico
from core.graph.esquema import Grafo
from core.graph.hash import hash_logica
from core.mql.generador import generar
from core.mql.tester import ConfigTester, ejecutar

TOLERANCIA_RELATIVA = 0.01
TOLERANCIA_ABSOLUTA = 1.0


@dataclass
class Equivalencia:
    neto_original: float | None
    neto_generado: float | None
    operaciones_generado: int
    equivalentes: bool | None  # None: el informe de alguno no se pudo leer
    carpeta: str


def equivalencia_ea(
    original: str,
    grafo: Grafo,
    simbolo: str,
    desde: date,
    hasta: date,
    *,
    raiz: Path,
    deposito: float = 10_000.0,
) -> Equivalencia:
    clave = sha256_canonico({"original": sha256_canonico({"t": original}),
                             "grafo": hash_logica(grafo), "simbolo": simbolo,
                             "desde": desde.isoformat(), "hasta": hasta.isoformat()})  # fmt: skip
    rel = Path("resultados") / f"equivalencia-{clave[:16]}"
    carpeta = raiz / rel
    carpeta.mkdir(parents=True, exist_ok=True)
    cfg = ConfigTester(simbolo=simbolo, periodo=grafo.timeframe, desde=desde, hasta=hasta,
                       deposito=deposito)  # fmt: skip
    a = ejecutar(original, f"orig_{clave[:10]}", cfg, carpeta, ajeno=True)
    b = ejecutar(generar(grafo), f"{grafo.id}"[:40], cfg, carpeta)
    ops = max(0, len([x for x in b.volcado.splitlines() if ",in," in x]))
    iguales = None
    if a.neto_informe is not None and b.neto_informe is not None:
        margen = max(TOLERANCIA_RELATIVA * abs(a.neto_informe), TOLERANCIA_ABSOLUTA)
        iguales = abs(a.neto_informe - b.neto_informe) <= margen
    r = Equivalencia(a.neto_informe, b.neto_informe, ops, iguales, rel.as_posix())
    (carpeta / "equivalencia.json").write_text(
        json.dumps(asdict(r) | {"simbolo": simbolo, "desde": desde.isoformat(),
                                "hasta": hasta.isoformat(), "grafo": grafo.id},
                   ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )  # fmt: skip
    return r
