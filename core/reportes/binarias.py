"""El informe de la campaña binaria (plan de la fase 10, §6): el embudo y cada contrato frente al
punto de equilibrio. Una nota dice que es sobre datos pasados (ADR-0042)."""

from importlib import resources
from typing import Any

from jinja2 import Environment, select_autoescape

from core.reportes.campana import _num, _pct

ETAPAS = (
    ("mirados", "Contratos mirados (patrón × vencimiento × dirección)"),
    ("hipotesis", "Hipótesis: por encima de lo exigido, tras Benjamini-Hochberg y estables"),
    ("parejas", "Parejas de hipótesis medidas"),
    ("hipotesis_parejas", "Parejas que son hipótesis"),
    ("confirmadas", "Confirmadas en el tramo siguiente"),
    ("rentables", "Confirmadas con rendimiento esperado positivo"),
)


def generar_binarias(datos: dict[str, Any]) -> str:
    plantilla = (
        resources.files("core.reportes")
        .joinpath("plantilla_binarias.html")
        .read_text(encoding="utf-8")
    )
    env = Environment(autoescape=select_autoescape(default=True, default_for_string=True))
    env.filters["pct"] = _pct
    env.filters["num"] = _num
    return env.from_string(plantilla).render(d=datos, etapas=ETAPAS)
