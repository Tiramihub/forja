"""Capa 5 de la suite (§9): Monte Carlo en sus seis familias.

Sobre la secuencia de operaciones (tramo anterior al corte):
1. **Reordenar.** No cambia el beneficio final; da el drawdown y las rachas posibles. El
   DD al percentil 95 se compara con el histórico.
2. **Bootstrap**, simple y por bloques. Da el beneficio final, la probabilidad de pérdida y
   la de ruina (la cuenta cae por debajo de −50 %).
3. **Omitir** al azar entre el 5 % y el 10 % de las operaciones.

Reejecutando la estrategia entera:
4. **Costes peores:** spread ×1,5 y ×2, slippage aleatorio y comisión ×1,5.
5. **Ruido en los precios:** N(0; 0,1·ATR) en cada precio, con la barra rehecha para que siga
   siendo coherente.
6. **Retrasos:** una barra más tarde, y la fecha de inicio desplazada.

Todo es determinista con la semilla, y las reejecuciones quedan en el registro como pruebas
de robustez (no suman a la N).
"""

from dataclasses import dataclass, field, replace

import numpy as np
import pyarrow as pa

from core.data.tiempo import DIA_NS
from core.optimize.espacio import Indice
from core.trials.registro import Prueba
from core.validate.config import ConfigMontecarlo
from core.validate.contexto import Contexto


def curva(neto: np.ndarray, capital: float) -> np.ndarray:
    eq: np.ndarray = capital + np.r_[0.0, np.cumsum(neto)]
    return eq


def max_dd_pct(eq: np.ndarray) -> float:
    pico = np.maximum.accumulate(eq)
    with np.errstate(divide="ignore", invalid="ignore"):
        dd = np.where(pico > 0, (pico - eq) / pico, 1.0)
    return float(dd.max()) * 100 if len(eq) else 0.0


def _dd_filas(eq: np.ndarray) -> np.ndarray:
    pico = np.maximum.accumulate(eq, axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        dd: np.ndarray = np.where(pico > 0, (pico - eq) / pico, 1.0)
    return np.asarray(dd.max(axis=1) * 100)


def _racha(perdida: np.ndarray) -> int:
    mejor = actual = 0
    for p in perdida:
        actual = actual + 1 if p else 0
        mejor = max(mejor, actual)
    return mejor


@dataclass(frozen=True)
class Distribucion:
    finales: np.ndarray  # beneficio final de cada simulación

    def p(self, q: float) -> float:
        return float(np.percentile(self.finales, q)) if len(self.finales) else float("nan")

    @property
    def prob_perdida_pct(self) -> float:
        return float(np.mean(self.finales < 0)) * 100 if len(self.finales) else float("nan")


@dataclass(frozen=True)
class Reorden:
    dd_pct: np.ndarray
    rachas: np.ndarray
    final_constante: bool


@dataclass(frozen=True)
class Escenario:
    nombre: str
    neto: float
    pf: float | None
    sharpe: float | None
    operaciones: int


@dataclass
class ResultadoMC:
    neto_base: float
    dd_historico_pct: float
    reorden: Reorden
    bootstrap: Distribucion
    bloques: Distribucion
    omitir: Distribucion
    ruina_pct: float
    costes: list[Escenario] = field(default_factory=list)
    retraso: Escenario | None = None
    desplazado: Distribucion = field(default_factory=lambda: Distribucion(np.array([])))
    ruido: Distribucion = field(default_factory=lambda: Distribucion(np.array([])))
    # Abanico del bootstrap simple para el reporte: operación → percentiles 5, 25, 50, 75, 95.
    abanico: dict[str, list[float]] = field(default_factory=dict)
    dd_p95_pct: float = 0.0
    aprueba_dd: bool = False
    aprueba_ruina: bool = False


def ruido(tabla: pa.Table, k: float, rng: np.random.Generator) -> pa.Table:
    """Cada precio OHLC del bid recibe N(0; k·ATR14); la barra se rehace (máximo y mínimo
    los extremos de los cuatro) y el ask se mueve con el bid, con su spread original."""
    x = {c: tabla.column(c).to_numpy() for c in ("open", "high", "low", "close")}
    prev = np.r_[x["close"][0], x["close"][:-1]]
    tr = np.maximum(x["high"], prev) - np.minimum(x["low"], prev)
    acum = np.cumsum(tr)
    n = np.arange(1, len(tr) + 1)
    atr = np.where(n < 14, acum / n, (acum - np.r_[np.zeros(14), acum[:-14]]) / 14)
    nuevos = {c: v + rng.normal(0.0, 1.0, len(v)) * k * atr for c, v in x.items()}
    hi = np.maximum.reduce(list(nuevos.values()))
    lo = np.minimum.reduce(list(nuevos.values()))
    nuevos["high"], nuevos["low"] = hi, lo
    cols = {"ts": tabla.column("ts")}
    for c in ("open", "high", "low", "close"):
        cols[c] = pa.array(nuevos[c])
        ask = f"ask_{c}"
        if ask in tabla.column_names:
            v = nuevos[c] + (tabla.column(ask).to_numpy() - x[c])
            cols[ask] = pa.array(v, pa.float64(), mask=~np.isfinite(v))  # sin ask sigue sin ask
    for c in tabla.column_names:
        if c not in cols:
            cols[c] = tabla.column(c)
    return pa.table(cols)


def montecarlo(ctx: Contexto, idx: Indice, cfg: ConfigMontecarlo, semilla: int) -> ResultadoMC:
    rng = np.random.default_rng([semilla, 5])
    g = ctx.grafo_de(idx)
    capital = ctx.motor.capital
    base = ctx.ejecutar_grafo(g, ctx.desde, ctx.fin)
    _, _, total = ctx.tramos(base)
    neto = base.operaciones.column("neto").to_numpy() if base.operaciones.num_rows else np.array([])
    n, S = len(neto), cfg.simulaciones
    dd_hist = max_dd_pct(curva(neto, capital))

    # 1. Reordenar.
    if n:
        perm = np.argsort(rng.random((S, n)), axis=1)
        caminos = neto[perm]
        eq = capital + np.c_[np.zeros(S), np.cumsum(caminos, axis=1)]
        reorden = Reorden(
            _dd_filas(eq),
            np.array([_racha(f < 0) for f in caminos]),
            bool(np.allclose(eq[:, -1], capital + neto.sum())),
        )
    else:
        reorden = Reorden(np.zeros(1), np.zeros(1, np.int64), True)

    # 2. Bootstrap simple y por bloques; 3. omitir.
    def final_de(muestras: np.ndarray) -> np.ndarray:
        return np.asarray(muestras.sum(axis=1))

    if n:
        simple = neto[rng.integers(0, n, (S, n))]
        eq = capital + np.cumsum(simple, axis=1)
        suelo = capital * (1 - cfg.ruina_pct / 100)
        ruina = float(np.mean((eq <= suelo).any(axis=1))) * 100
        b = min(cfg.bloque, n)
        inicios = rng.integers(0, n - b + 1, (S, -(-n // b)))
        bloques = neto[(inicios[:, :, None] + np.arange(b)).reshape(S, -1)[:, :n]]
        omitidos = []
        for _ in range(S):
            k = round(n * rng.uniform(*cfg.omitir_pct) / 100)
            quita = rng.choice(n, size=k, replace=False)
            omitidos.append(neto.sum() - neto[quita].sum())
        res = ResultadoMC(
            total.neto,
            dd_hist,
            reorden,
            Distribucion(final_de(simple)),
            Distribucion(final_de(bloques)),
            Distribucion(np.array(omitidos)),
            ruina,
        )
        pasos = np.unique(np.linspace(0, n - 1, min(n, 200)).astype(np.int64))
        res.abanico = {"operacion": (pasos + 1).tolist()} | {
            f"p{q}": np.percentile(eq[:, pasos], q, axis=0).round(2).tolist()
            for q in (5, 25, 50, 75, 95)
        }
    else:
        vacia = Distribucion(np.zeros(1))
        res = ResultadoMC(total.neto, dd_hist, reorden, vacia, vacia, vacia, 0.0)

    pruebas: list[Prueba] = [
        ctx.prueba(g, "montecarlo", total, extra={"montecarlo.familia": f}, semilla=semilla)
        for f in ("reordenar", "bootstrap", "bloques", "omitir")
    ]

    # 4. Costes peores.
    m0 = ctx.motor
    escenarios = {
        "spread ×1,5": replace(m0, spread_mult=1.5),
        "spread ×2": replace(m0, spread_mult=2.0),
        "slippage aleatorio": replace(
            m0,
            slippage="aleatorio",
            slippage_valor=max(2 * m0.slippage_valor, 1.0),
            semilla=semilla,
        ),
        "comisión ×1,5": replace(m0, comision_mult=1.5),
        "retraso de una barra": replace(m0, retraso_barras=1),
    }
    for nombre, motor in escenarios.items():
        _, _, t = ctx.tramos(ctx.ejecutar_grafo(g, ctx.desde, ctx.fin, motor=motor))
        esc = Escenario(nombre, t.neto, t.pf, t.sharpe, t.operaciones)
        if motor.retraso_barras:
            res.retraso = esc
            pruebas.append(
                ctx.prueba(g, "montecarlo", t, motor=motor, extra={"motor.retraso_barras": 1})
            )
        else:
            res.costes.append(esc)
            pruebas.append(ctx.prueba(g, "montecarlo", t, motor=motor))

    # 6. Fecha de inicio desplazada.
    finales = []
    for _ in range(cfg.desplazamientos):
        desde = ctx.desde + int(rng.integers(1, cfg.desplazamiento_max_dias + 1)) * DIA_NS
        _, _, t = ctx.tramos(ctx.ejecutar_grafo(g, desde, ctx.fin))
        finales.append(t.neto)
        pruebas.append(ctx.prueba(g, "montecarlo", t, desde=desde))
    res.desplazado = Distribucion(np.array(finales))

    # 5. Ruido en los precios.
    precios = ctx.recorte(ctx.desde, ctx.fin)
    finales = []
    for i in range(cfg.reejecuciones):
        ruidosa = ruido(precios, cfg.ruido_atr, np.random.default_rng([semilla, 6, i]))
        _, _, t = ctx.tramos(ctx.ejecutar_grafo(g, ctx.desde, ctx.fin, tabla=ruidosa))
        finales.append(t.neto)
        pruebas.append(
            ctx.prueba(g, "montecarlo", t, extra={"montecarlo.ruido_atr": cfg.ruido_atr}, semilla=i)
        )
    res.ruido = Distribucion(np.array(finales))
    ctx.registro.registrar_varias(pruebas)

    res.dd_p95_pct = float(np.percentile(reorden.dd_pct, 95))
    res.aprueba_dd = (
        res.dd_p95_pct <= cfg.dd_p95_max * dd_hist if dd_hist > 0 else res.dd_p95_pct == 0
    )
    res.aprueba_ruina = res.ruina_pct < cfg.ruina_max_pct
    return res
