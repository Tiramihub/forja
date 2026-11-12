"""El informe de la campaña (plan de la fase 9, §7): el embudo, las hipótesis con su
descubrimiento y su confirmación, los grupos coherentes entre activos y las candidatas al examen.
Una nota dice que es sobre datos pasados (ADR-0042)."""

from importlib import resources
from typing import Any

from jinja2 import Environment, select_autoescape

from core.reportes.validacion import NOMBRES

ETAPAS = (
    ("mirados", "Patrones mirados"),
    ("significativos", "Significativos tras Benjamini-Hochberg (toda la campaña)"),
    ("hipotesis", "Hipótesis: significativos y estables en los tres tercios"),
    ("confirmadas", "Confirmadas en el tramo siguiente"),
    ("cubren_coste", "Cubren 1,5 veces el coste"),
    ("validadas", "Validadas con la suite completa"),
    ("candidatas", "Candidatas al examen (robusta o moderada)"),
)


def _pct(x: Any) -> str:
    return "—" if x is None else f"{100 * float(x):+.4f} %"


def _num(x: Any, dec: int = 3) -> str:
    return "—" if x is None else f"{float(x):.{dec}f}"


def generar_campana(datos: dict[str, Any]) -> str:
    plantilla = (
        resources.files("core.reportes")
        .joinpath("plantilla_campana.html")
        .read_text(encoding="utf-8")
    )
    env = Environment(autoescape=select_autoescape(default=True, default_for_string=True))
    env.filters["pct"] = _pct
    env.filters["num"] = _num
    return env.from_string(plantilla).render(d=datos, etapas=ETAPAS, nombres=NOMBRES)
