"""Reportes HTML autocontenidos de la fase 2 (plan, §7).

- **Validación:** veredicto, embudo, cementerio del sobreajuste, walk-forward,
  sensibilidad, abanico de Monte Carlo, significación (azar, beta con el espejo, Deflated
  Sharpe y PBO), mapa de supervivencia, régimen y manifiesto.
- **Optimización:** el Top 5 con su meseta y los mapas de calor.
- **Lote:** el mapa de supervivencia estrategia × activo, con enlaces a cada validación.
- **Vision Lab:** el histórico, el abanico de los caminos y la distribución del EA sobre ellos.

ECharts va incrustado, como en el reporte de la fase 1. Nunca promete rentabilidad: el aviso
va arriba y abajo, y el preveredicto dice que el holdout aún no se ha abierto. Se imprime a
PDF desde el navegador (pregunta 10).
"""

import json
from importlib import resources
from typing import Any

from jinja2 import Environment, select_autoescape

import core
from core.reportes.html import _echarts, _numero

NOMBRES = {
    "robusto": "Robusta",
    "moderado": "Moderada",
    "fragil": "Frágil",
    "rechazado": "Rechazada",
}
ESTADOS = {
    "aprobado": "Aprobada",
    "advertencia": "Advertencia",
    "falla": "Falla",
    "no_aplica": "No aplica",
    "no_evaluada": "No evaluada",
}


def generar_validacion(datos: dict[str, Any], manifiesto: dict[str, Any]) -> str:
    plantilla = (
        resources.files("core.reportes")
        .joinpath("plantilla_validacion.html")
        .read_text(encoding="utf-8")
    )
    env = Environment(autoescape=select_autoescape(default=True, default_for_string=True))
    env.filters["num"] = _numero
    graficos = {
        "cementerio": datos.get("cementerio", []),
        "abanico": (datos.get("montecarlo") or {}).get("abanico", {}),
        "sensibilidad": (datos.get("sensibilidad") or {}).get("pct", {}),
    }
    return env.from_string(plantilla).render(
        d=datos,
        nombre=NOMBRES[datos["veredicto"]],
        estados=ESTADOS,
        manifiesto=json.dumps(manifiesto, indent=2, ensure_ascii=False),
        graficos=json.dumps(graficos),
        echarts=_echarts(),
        version=core.__version__,
        motor_version=core.MOTOR_VERSION,
    )


def generar_optimizacion(resultados: dict[str, Any], simbolo: str, tf: str) -> str:
    """El reporte de `forja optimizar`: el Top 5 diverso con su meseta y los mapas de calor."""
    plantilla = (
        resources.files("core.reportes")
        .joinpath("plantilla_optimizacion.html")
        .read_text(encoding="utf-8")
    )
    env = Environment(autoescape=select_autoescape(default=True, default_for_string=True))
    env.filters["num"] = _numero
    return env.from_string(plantilla).render(
        r=resultados,
        simbolo=simbolo,
        tf=tf,
        mapas=json.dumps(resultados.get("mapas", [])),
        echarts=_echarts(),
        version=core.__version__,
    )


def generar_lote(datos: dict[str, Any]) -> str:
    """El reporte de `forja validar-lote`: el mapa de supervivencia estrategia × activo."""
    plantilla = (
        resources.files("core.reportes").joinpath("plantilla_lote.html").read_text(encoding="utf-8")
    )
    env = Environment(autoescape=select_autoescape(default=True, default_for_string=True))
    celdas = {(p["estrategia"], p["simbolo"]): p for p in datos["parejas"]}
    return env.from_string(plantilla).render(d=datos, celdas=celdas, nombres=NOMBRES)


def generar_estres(datos: dict[str, Any]) -> str:
    """El reporte del Vision Lab: el histórico, el abanico de caminos y la distribución del EA
    sobre ellos. Siempre con «Escenarios simulados a partir del pasado. No es una predicción.»"""
    plantilla = (
        resources.files("core.reportes")
        .joinpath("plantilla_estres.html")
        .read_text(encoding="utf-8")
    )
    env = Environment(autoescape=select_autoescape(default=True, default_for_string=True))
    env.filters["num"] = _numero
    return env.from_string(plantilla).render(d=datos, datos=json.dumps(datos), echarts=_echarts())
