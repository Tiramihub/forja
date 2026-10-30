"""Capa 10 de la suite (§9): el veredicto global a partir del estado de cada capa.

- **Rechazado:** falla el embudo, el control de beta, el azar, el Deflated Sharpe, el PBO o
  el holdout; o hay menos de 100 operaciones (ADR-0006).
- **Frágil:** sin fallas, pero la sensibilidad a ±20 % es < 40 %, o falla el Monte Carlo o
  el multiactivo.
- **Moderado:** sin fallas ni condiciones de Frágil, con sensibilidad del 40-70 % o con
  advertencias; o con 100-299 operaciones, o menos de 60 fuera de muestra.
- **Robusto:** todo aprobado, sensibilidad ≥ 70 %, ≥ 300 operaciones y ≥ 60 fuera de
  muestra, y con el multiactivo evaluado: sin activos relacionados, el techo es Moderado
  (ADR-0027).

El veredicto explica cada falla y cada advertencia en lenguaje sencillo, y nunca promete
rentabilidad.
"""

from dataclasses import dataclass
from typing import Literal

from core.validate.config import ConfigValidacion

Estado = Literal["aprobado", "advertencia", "falla", "no_aplica", "no_evaluada"]
Veredicto = Literal["robusto", "moderado", "fragil", "rechazado"]

CAPAS_DE_RECHAZO = frozenset({"embudo", "beta", "azar", "dsr", "pbo", "holdout"})
CAPAS_DE_FRAGILIDAD = frozenset({"sensibilidad", "montecarlo", "multiactivo"})
AVISO = (
    "Es una evaluación sobre datos pasados: no promete rentabilidad ni dice cómo se "
    "comportará la estrategia en el futuro."
)
NOMBRES = {
    "robusto": "Robusta",
    "moderado": "Moderada",
    "fragil": "Frágil",
    "rechazado": "Rechazada",
}


@dataclass(frozen=True)
class Capa:
    clave: str
    nombre: str
    estado: Estado
    explicacion: str
    motivo: str | None = None  # la clave que se da en los motivos si falla o advierte


@dataclass(frozen=True)
class Decision:
    veredicto: Veredicto
    motivos: list[str]
    explicacion: str


def _motivos(cs: list[Capa]) -> list[str]:
    return [c.motivo or c.clave for c in cs]


def _texto(veredicto: Veredicto, razones: list[str], avisos: list[Capa]) -> str:
    partes = [f"{NOMBRES[veredicto]}."]
    partes += razones
    if avisos:
        partes.append("Advertencias: " + " ".join(c.explicacion for c in avisos))
    partes.append(AVISO)
    return " ".join(partes)


def decidir(
    capas: list[Capa],
    operaciones: int,
    operaciones_oos: int,
    sensibilidad_pct: float | None,
    cfg: ConfigValidacion,
) -> Decision:
    """`sensibilidad_pct`: el % de variantes a ±20 % que pasan el embudo (None si no hay
    parámetros que mover)."""
    u, v = cfg.umbrales, cfg.veredicto
    fallas = [c for c in capas if c.estado == "falla"]
    avisos = [c for c in capas if c.estado == "advertencia"]

    rechazo = [c for c in fallas if c.clave in CAPAS_DE_RECHAZO]
    if operaciones < u.min_operaciones or rechazo:
        motivos = _motivos(rechazo)
        razones = [c.explicacion for c in rechazo]
        if operaciones < u.min_operaciones and "muestra" not in motivos:  # ya lo dijo el embudo
            motivos.append("muestra")
            razones.append(
                f"Solo {operaciones} operaciones: hacen falta al menos {u.min_operaciones} "
                "para juzgar algo (ADR-0006)."
            )
        return Decision("rechazado", motivos, _texto("rechazado", razones, []))

    fragil = [c for c in fallas if c.clave in CAPAS_DE_FRAGILIDAD]
    baja = sensibilidad_pct is not None and sensibilidad_pct < cfg.sensibilidad.moderado_pct
    if fragil or baja:
        motivos = _motivos(fragil)
        razones = [c.explicacion for c in fragil]
        if baja and "sensibilidad" not in motivos:
            motivos.append("sensibilidad")
            razones.append(
                f"Solo el {sensibilidad_pct:.0f} % de las variantes a ±20 % sigue pasando el "
                "embudo."
            )
        return Decision("fragil", motivos + _motivos(avisos), _texto("fragil", razones, avisos))

    razones = []
    motivos = _motivos(avisos)
    if sensibilidad_pct is None:
        motivos.append("sin_sensibilidad")
        razones.append("No tiene parámetros que mover: no se pudo medir la sensibilidad.")
    elif sensibilidad_pct < cfg.sensibilidad.robusto_pct and "sensibilidad_moderada" not in motivos:
        motivos.append("sensibilidad_moderada")
        razones.append(
            f"El {sensibilidad_pct:.0f} % de las variantes a ±20 % pasa el embudo (Robusta "
            f"pide al menos el {cfg.sensibilidad.robusto_pct:g} %)."
        )
    if any(c.clave == "multiactivo" and c.estado == "no_aplica" for c in capas):
        motivos.append("sin_multiactivo")
        razones.append(
            "No hay activos relacionados con los que probarla: Robusta pide que sobreviva "
            "también en otros activos."
        )
    if operaciones < v.robusto_min_operaciones or operaciones_oos < v.robusto_min_oos:
        motivos.append("muestra_moderada")
        razones.append(
            f"{operaciones} operaciones en total y {operaciones_oos} fuera de muestra: Robusta "
            f"pide al menos {v.robusto_min_operaciones} y {v.robusto_min_oos} (ADR-0006)."
        )
    if motivos:
        return Decision("moderado", motivos, _texto("moderado", razones, avisos))
    return Decision("robusto", [], _texto("robusto", ["Todas las capas aprobadas."], []))
