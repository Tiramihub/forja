"""Capa 7 de la suite (§9): el resultado por régimen de mercado.

Clasificador **provisional** por reglas (pregunta 4 del plan de la fase 2), hasta el de 7
estados de la fase 5:
- **tendencia** si el ADX(14) supera 25, si no **rango**;
- **volatilidad alta** si el ATR(14) supera su mediana del último año, si no **baja**.

Es causal: el régimen de una barra solo usa esa barra y las anteriores. Cada operación toma
el régimen de la última barra cerrada antes de su entrada. Avisa (no falla) si casi todo el
beneficio de un eje viene de un solo régimen.
"""

from dataclasses import dataclass, field

import numpy as np
import polars as pl

from core.engine.mercado import Mercado
from core.indicators.tendencia import adx
from core.indicators.volatilidad import atr
from core.optimize.espacio import Indice
from core.validate.config import ConfigRegimen
from core.validate.contexto import Contexto

EJES = (("tendencia", "rango"), ("vol_alta", "vol_baja"))
MIN_BARRAS_MEDIANA = 100  # la mediana del ATR necesita algo de historia


@dataclass(frozen=True)
class Regimenes:
    """Por barra de la estrategia."""

    tendencia: np.ndarray
    vol_alta: np.ndarray
    valido: np.ndarray  # hay ADX y mediana del ATR; si no, la barra no tiene régimen


def clasificar(m: Mercado, cfg: ConfigRegimen) -> Regimenes:
    b = m.barra
    _, _, a = adx(b.h, b.lo, b.c, cfg.adx_periodo)
    v = atr(b.h, b.lo, b.c, cfg.atr_periodo)
    mediana = (
        pl.DataFrame({"ts": pl.Series(b.ts).cast(pl.Datetime("ns")), "atr": v})
        .select(
            pl.col("atr")
            .fill_nan(None)
            .rolling_median_by(
                "ts", window_size=f"{cfg.ventana_dias}d", min_samples=MIN_BARRAS_MEDIANA
            )
        )
        .to_series()
        .to_numpy()
        .astype(np.float64)
    )
    calentado = np.arange(b.n) >= 2 * cfg.adx_periodo
    valido = calentado & np.isfinite(a) & np.isfinite(v) & np.isfinite(mediana)
    return Regimenes(
        tendencia=valido & (np.nan_to_num(a) > cfg.adx_umbral),
        vol_alta=valido & (np.nan_to_num(v) > np.nan_to_num(mediana)),
        valido=valido,
    )


@dataclass(frozen=True)
class Celda:
    operaciones: int
    neto: float
    pf: float | None
    r_medio: float | None


def concentracion(netos: dict[str, float], pct: float) -> str | None:
    """El régimen de un eje que da al menos `pct` % del neto del eje, si el eje gana."""
    total = sum(netos.values())
    if total <= 0:
        return None
    for nombre, neto in netos.items():
        if neto >= pct / 100 * total:
            return nombre
    return None


@dataclass
class ResultadoRegimen:
    celdas: dict[str, Celda]
    avisos: list[str] = field(default_factory=list)  # regímenes donde se concentra el neto


def _celda(neto: np.ndarray, r: np.ndarray) -> Celda:
    g, p = neto[neto > 0].sum(), -neto[neto < 0].sum()
    pf = float(g / p) if p > 0 else (None if g == 0 else float("inf"))
    r = r[np.isfinite(r)]
    return Celda(len(neto), float(neto.sum()), pf, float(r.mean()) if len(r) else None)


def regimen(ctx: Contexto, idx: Indice, cfg: ConfigRegimen) -> ResultadoRegimen:
    """La estrategia elegida sobre el tramo anterior al corte, partida por régimen."""
    m, res = ctx.ejecutar_motor(ctx.grafo_de(idx), ctx.desde, ctx.fin)
    reg = clasificar(m, cfg)
    ops = res.operaciones
    k = ops.column("k_entrada").to_numpy() if ops.num_rows else np.array([], np.int64)
    neto = ops.column("neto").to_numpy() if ops.num_rows else np.array([])
    r = ops.column("r").to_numpy() if ops.num_rows else np.array([])
    # La última barra de la estrategia cerrada antes de la entrada.
    j = np.searchsorted(m.i0, k, side="right") - 2
    ok = j >= 0
    jj = np.maximum(j, 0)
    valido = ok & reg.valido[jj]
    marcas = {
        "tendencia": valido & reg.tendencia[jj],
        "rango": valido & ~reg.tendencia[jj],
        "vol_alta": valido & reg.vol_alta[jj],
        "vol_baja": valido & ~reg.vol_alta[jj],
        "sin_dato": ~valido,
    }
    celdas = {nombre: _celda(neto[sel], r[sel]) for nombre, sel in marcas.items()}
    avisos = [
        c
        for eje in EJES
        if (c := concentracion({x: celdas[x].neto for x in eje}, cfg.concentracion_pct))
    ]
    return ResultadoRegimen(celdas, avisos)
