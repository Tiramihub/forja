"""Capa 6 de la suite (§9): la estrategia, **sin reoptimizar**, en otros activos y en los
timeframes vecinos. Sobrevive donde pasa el embudo (sin el walk-forward, que es de la
estrategia en su activo). Cada activo usa su propio corte: tampoco aquí se ve un holdout.

El umbral se mide en los activos relacionados (misma clase, mismo timeframe): al menos el
50 %. El mapa completo activo × timeframe va al reporte.
"""

from dataclasses import dataclass, field
from typing import Any

from core.data.ficha import FichaSimbolo
from core.engine.mercado import ErrorMercado, SerieConversion
from core.optimize.espacio import Indice
from core.validate.config import Umbrales
from core.validate.contexto import Contexto
from core.validate.embudo import embudo

ORDEN_TF = ("M1", "M5", "M15", "M30", "H1", "H4", "D1")


def timeframes_vecinos(tf: str, tf_base: str) -> list[str]:
    """El timeframe y sus vecinos, sin bajar del de la serie base."""
    i = ORDEN_TF.index(tf)
    minimo = ORDEN_TF.index(tf_base)
    return [t for t in ORDEN_TF[max(0, i - 1) : i + 2] if ORDEN_TF.index(t) >= minimo]


@dataclass(frozen=True)
class Activo:
    simbolo: str
    tabla: Any  # pa.Table de la base, ya cortada en el corte de su holdout
    ficha: FichaSimbolo
    tf_base: str
    corte_ns: int
    dataset_id: str
    conversion: SerieConversion | None = None


@dataclass(frozen=True)
class Celda:
    pasa: bool
    primer_fallo: str | None
    sharpe_oos: float | None
    neto: float
    operaciones: int


@dataclass
class ResultadoMultiactivo:
    celdas: dict[tuple[str, str], Celda] = field(default_factory=dict)
    relacionados: list[str] = field(default_factory=list)
    pct_relacionados: float | None = None  # None: no hay activos relacionados


def multiactivo(
    ctx: Contexto, idx: Indice, activos: list[Activo], umbrales: Umbrales
) -> ResultadoMultiactivo:
    g = ctx.grafo_de(idx)
    propio = Activo(
        ctx.simbolo, ctx.tabla, ctx.ficha, ctx.tf_base, ctx.corte_ns, ctx.dataset_id, ctx.conversion
    )
    res = ResultadoMultiactivo()
    pruebas = []
    for a in [propio, *activos]:
        if a.tabla.num_rows == 0:  # todo lo que tiene cae dentro de su holdout
            continue
        for tf in timeframes_vecinos(ctx.tf, a.tf_base):
            if a is propio and tf == ctx.tf:
                continue  # es la propia estrategia
            sub = Contexto(
                grafo=g,
                tabla=a.tabla,
                simbolo=a.simbolo,
                ficha=a.ficha,
                tf_base=a.tf_base,
                tf=tf,
                registro=ctx.registro,
                raiz=ctx.raiz,
                corte_ns=a.corte_ns,
                dataset_id=a.dataset_id,
                motor=ctx.motor,
                objetivo=ctx.objetivo,
                manifiesto_ruta=ctx.manifiesto_ruta,
                conversion=a.conversion,
            )
            try:
                is_, oos, total = sub.tramos(sub.ejecutar(None, sub.desde, sub.fin))
            except ErrorMercado:  # sin datos con los que convertir en ese periodo: no se mide
                continue
            e = embudo(is_, oos, total, None, umbrales)
            res.celdas[(a.simbolo, tf)] = Celda(
                e.superado, e.primer_fallo, oos.sharpe, total.neto, total.operaciones
            )
            pruebas.append(sub.prueba(g, "backtest", total, seleccion=False))
    ctx.registro.registrar_varias(pruebas)
    # Un relacionado con la base mayor que el timeframe no se puede medir en él: no cuenta.
    res.relacionados = [
        a.simbolo
        for a in activos
        if a.ficha.clase == ctx.ficha.clase
        and a.simbolo != ctx.simbolo
        and (a.simbolo, ctx.tf) in res.celdas
    ]
    if res.relacionados:
        pasan = sum(res.celdas[(s, ctx.tf)].pasa for s in res.relacionados)
        res.pct_relacionados = 100.0 * pasan / len(res.relacionados)
    return res
