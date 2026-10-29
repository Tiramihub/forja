"""Series sintéticas para calibrar la suite (§14).

El OHLC sale de un camino continuo submuestreado: la apertura es el cierre anterior y el
máximo y el mínimo son los extremos del camino dentro de la barra. Fabricar los extremos
aparte del camino crea una reversión falsa que una estrategia puede explotar (lección de
la nota 86 del vault).

Sobre el camino se pueden plantar una deriva (tendencia sin ventaja de la regla) y una
ventaja de tamaño conocido. La ventaja es condicional (a cierta hora, el precio sigue la
dirección de la barra anterior) y no solo horaria: una ventaja de "comprar a las H" sería
indistinguible de su propio control de beta, que entra cada día a la misma hora
(ADR-0005), y unas entradas al azar a esa hora también la cobrarían.
"""

from dataclasses import dataclass
from datetime import UTC, datetime

import numpy as np
import pyarrow as pa

from core.data.remuestreo import TF_NS
from core.data.tiempo import DIA_NS, Calendario

# Lunes 2015-01-05 a las 22:00 UTC: el inicio del día del bróker (17:00 de Nueva York).
INICIO = datetime(2015, 1, 4, 22, tzinfo=UTC)


@dataclass(frozen=True)
class Ventaja:
    """En las `barras` barras que empiezan a la `hora` del bróker, el log-precio se desplaza
    `delta` en total en la dirección de la barra anterior (la que cierra a esa hora)."""

    hora: int
    barras: int
    delta: float


def serie_sintetica(
    *,
    dias: int,
    semilla: int,
    tf: str = "H1",
    sub: int = 32,
    vol_diaria: float = 0.01,
    deriva_anual: float = 0.0,
    precio0: float = 100.0,
    spread: float = 0.02,
    ventaja: Ventaja | None = None,
    calendario: Calendario | None = None,
) -> pa.Table:
    """Barras bid/ask de `dias` días del bróker de lunes a viernes (formato canónico).

    `vol_diaria` y `deriva_anual` son del logaritmo del precio; el año tiene 260 días de
    negociación. El spread es fijo, en precio.
    """
    if dias <= 0 or sub < 2:
        raise ValueError("hacen falta días > 0 y al menos 2 subpasos por barra")
    cal = calendario or Calendario()
    paso = TF_NS[tf]
    if DIA_NS % paso:
        raise ValueError(f"el timeframe {tf} no divide el día")
    por_dia = DIA_NS // paso
    inicio = int(INICIO.timestamp()) * 10**9
    # Días naturales suficientes para `dias` días de lunes a viernes.
    ts = inicio + np.arange((dias * 7 // 5 + 7) * por_dia, dtype=np.int64) * paso
    ts = ts[~cal.fin_de_semana(ts)][: dias * por_dia]
    n = len(ts)

    rng = np.random.Generator(np.random.PCG64(semilla))
    dt = 1.0 / (por_dia * sub)  # en días de negociación
    mu = deriva_anual / 260.0
    pasos = rng.normal(mu * dt, vol_diaria * np.sqrt(dt), (n, sub))
    if ventaja is not None:
        hora = (cal.broker(ts) % DIA_NS) // (3600 * 10**9)
        empieza = np.flatnonzero(hora == ventaja.hora)
        empieza = empieza[empieza > 0]
        signo = np.sign(pasos[empieza - 1].sum(axis=1))
        for b in range(ventaja.barras):
            k = empieza + b
            dentro = k < n
            pasos[k[dentro]] += (signo[dentro] * ventaja.delta / ventaja.barras / sub)[:, None]
    # Camino del log-precio: subpasos acumulados, con el arranque de cada barra incluido.
    camino = np.log(precio0) + np.cumsum(pasos.ravel()).reshape(n, sub)
    apertura = np.r_[np.log(precio0), camino[:-1, -1]]
    lo = np.minimum(apertura, camino.min(axis=1))
    hi = np.maximum(apertura, camino.max(axis=1))
    o, h, l_, c = np.exp(apertura), np.exp(hi), np.exp(lo), np.exp(camino[:, -1])
    return pa.table(
        {
            "ts": pa.array(ts, pa.int64()),
            "open": o,
            "high": h,
            "low": l_,
            "close": c,
            "ask_open": o + spread,
            "ask_high": h + spread,
            "ask_low": l_ + spread,
            "ask_close": c + spread,
            "tick_volume": np.ones(n),
        }
    )
