"""Capa 3 de la suite (§9): el embudo de filtros. La estrategia muere en el primer filtro que
falla; los siguientes no se evalúan. Las advertencias no matan, pero quedan en el veredicto.

El orden es el de la tabla "Umbrales por defecto" de §9.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, Protocol

from core.validate.config import Umbrales
from core.validate.tramos import MetricasTramo

Estado = Literal["aprobado", "advertencia", "falla", "no_aplica"]


class WalkForward(Protocol):
    @property
    def wfe(self) -> float | None: ...

    @property
    def pct_rentables(self) -> float: ...


@dataclass(frozen=True)
class Filtro:
    clave: str
    nombre: str
    estado: Estado
    explicacion: str


@dataclass(frozen=True)
class Embudo:
    filtros: list[Filtro]

    @property
    def superado(self) -> bool:
        return all(f.estado != "falla" for f in self.filtros)

    @property
    def primer_fallo(self) -> str | None:
        return next((f.clave for f in self.filtros if f.estado == "falla"), None)

    @property
    def advertencias(self) -> list[Filtro]:
        return [f for f in self.filtros if f.estado == "advertencia"]


def _n(x: float | None) -> str:
    return "—" if x is None else f"{x:.2f}"


def embudo(
    is_: MetricasTramo,
    oos: MetricasTramo,
    total: MetricasTramo,
    wf: Mapping[str, WalkForward] | None,
    u: Umbrales,
) -> Embudo:
    """`total` es entrenamiento + prueba (nunca el holdout). `wf`, los resultados del
    walk-forward por modo; sin él (p. ej., en una variante de sensibilidad) sus dos filtros
    no aplican."""
    filtros: list[Filtro] = []

    def poner(clave: str, nombre: str, estado: Estado, explicacion: str) -> bool:
        filtros.append(Filtro(clave, nombre, estado, explicacion))
        return estado == "falla"

    s_oos, s_is = oos.sharpe, is_.sharpe
    if poner(
        "rendimiento_oos",
        "Rendimiento fuera de muestra",
        "aprobado" if s_oos is not None and s_oos > u.sharpe_oos_min else "falla",
        f"Sharpe del tramo de prueba {_n(s_oos)} (mínimo {u.sharpe_oos_min}).",
    ):
        return Embudo(filtros)
    if poner(
        "riesgo",
        "Riesgo",
        "aprobado" if total.max_dd_pct < u.dd_max_pct else "falla",
        f"Drawdown máximo {total.max_dd_pct:.1f} % (máximo {u.dd_max_pct:g} %).",
    ):
        return Embudo(filtros)
    suerte = (
        s_oos is not None and s_oos > u.suerte_sharpe and oos.operaciones < u.suerte_operaciones
    )
    poner(
        "suerte",
        "Sospecha de suerte",
        "advertencia" if suerte else "aprobado",
        f"Sharpe fuera de muestra {_n(s_oos)} con {oos.operaciones} operaciones"
        + (": demasiado bueno para tan pocas." if suerte else "."),
    )
    ratio = s_oos / s_is if s_oos is not None and s_is is not None and s_is > 0 else None
    alto = ratio is not None and ratio > u.oos_is_max
    poner(
        "antisobreajuste_arriba",
        "Antisobreajuste (arriba)",
        "advertencia" if alto else "aprobado",
        f"Fuera / dentro de muestra (Sharpe): {_n(ratio)} (aviso por encima de {u.oos_is_max})."
        + (" Rinde mucho mejor fuera que dentro: sospechoso." if alto else ""),
    )
    if wf:
        peor = min(wf.items(), key=lambda kv: -1e9 if kv[1].wfe is None else kv[1].wfe)
        wfe = peor[1].wfe
        if poner(
            "antisobreajuste_abajo",
            "Antisobreajuste (abajo)",
            "aprobado" if wfe is not None and wfe >= u.wfe_min else "falla",
            f"Eficiencia walk-forward ({peor[0]}) {_n(wfe)} (mínimo {u.wfe_min}).",
        ):
            return Embudo(filtros)
    else:
        poner("antisobreajuste_abajo", "Antisobreajuste (abajo)", "no_aplica", "Sin walk-forward.")
    muestra = oos.operaciones >= u.min_operaciones_oos and total.operaciones >= u.min_operaciones
    if poner(
        "muestra",
        "Tamaño de muestra",
        "aprobado" if muestra else "falla",
        f"{oos.operaciones} operaciones fuera de muestra (mínimo {u.min_operaciones_oos}) y "
        f"{total.operaciones} en total (mínimo {u.min_operaciones}).",
    ):
        return Embudo(filtros)
    if poner(
        "base",
        "Base",
        "aprobado" if s_is is not None and s_is > u.sharpe_is_min else "falla",
        f"Sharpe dentro de muestra {_n(s_is)} (debe ser mayor que {u.sharpe_is_min:g}).",
    ):
        return Embudo(filtros)
    if poner(
        "costes",
        "Costes",
        "aprobado" if total.pf is not None and total.pf >= u.pf_min else "falla",
        f"Profit factor con costes {_n(total.pf)} (mínimo {u.pf_min}).",
    ):
        return Embudo(filtros)
    concentrado = total.neto_sin_mejor_anio <= 0 or total.neto_sin_mejores_5pct <= 0
    if poner(
        "concentracion",
        "Concentración",
        "falla" if concentrado else "aprobado",
        f"Beneficio sin el mejor año {total.neto_sin_mejor_anio:.2f} y sin el 5 % de mejores "
        f"operaciones {total.neto_sin_mejores_5pct:.2f}: los dos deben seguir positivos.",
    ):
        return Embudo(filtros)
    if wf:
        peor_pct = min(wf.items(), key=lambda kv: kv[1].pct_rentables)
        pct = peor_pct[1].pct_rentables
        poner(
            "walkforward",
            "Walk-forward",
            "aprobado" if pct >= u.wf_rentables_min_pct else "falla",
            f"Ventanas de prueba rentables ({peor_pct[0]}): {pct:.0f} % "
            f"(mínimo {u.wf_rentables_min_pct:g} %).",
        )
    else:
        poner("walkforward", "Walk-forward", "no_aplica", "Sin walk-forward.")
    return Embudo(filtros)
