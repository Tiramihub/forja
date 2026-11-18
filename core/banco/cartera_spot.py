"""La cartera de la campaña spot: selección mecánica y riesgo igualado (fase 17, plan §4, ADR-0063).

Todo lo que hay aquí se escribe antes de medir y se aplica **solo con lo del descubrimiento**: las
series de una `Candidata` se cortan en `hasta_dia` al construirla (`Candidata.de_serie`), de modo
que ni el orden, ni las correlaciones, ni la volatilidad con que se iguala el riesgo pueden ver la
confirmación. Es determinista: sin azar, y los empates se rompen por el id.

**Lo que decide Adrián (ADR-0063, plan §4):**

- *La exposición neta a cada divisa no pasa de 3 componentes en el mismo sentido.* Se lee como
  exposición **neta**: (componentes largos de esa divisa) − (cortos) en valor absoluto ≤ 3. Los 8
  activos del plan llevan el dólar (EURUSD ... XAUUSD), así que la lectura estricta («como mucho 3
  largos y 3 cortos de dólar») dejaría la cartera en 6 componentes como máximo y el tope de 10
  sería inalcanzable. `max_divisa_neta` es parámetro por si se prefiere otra cosa.
- Una serie sin variación (que nunca opera) o con menos de 60 días comunes cuenta como correlación
  alta: es lo prudente (plan §4).
"""

from dataclasses import dataclass
from typing import Literal

import numpy as np

Lado = Literal["largo", "corto"]
DIAS_ANIO = 252
MAX_COMPONENTES = 10
CORR_MAX = 0.3
MAX_DIVISA_NETA = 3
MINIMO_DIAS_COMUNES = 60


def sharpe_anual(r: np.ndarray) -> float:
    """El Sharpe anualizado de unos rendimientos diarios (0 si no varían o hay menos de dos)."""
    if len(r) < 2:
        return 0.0
    s = float(np.std(r, ddof=1))
    return float(np.mean(r)) / s * float(np.sqrt(DIAS_ANIO)) if s > 0 else 0.0


@dataclass(frozen=True, eq=False)
class Candidata:
    """Una combinación que pasó el descubrimiento, con sus rendimientos diarios **de ese tramo**
    (a riesgo base; un valor por día del bróker) y los días en que tuvo posición."""

    id: str
    simbolo: str
    lado: Lado
    familia: str
    sharpe_a: float  # primera mitad del tramo
    sharpe_b: float  # segunda mitad
    dias: np.ndarray  # ids de día, ordenados
    rend: np.ndarray
    posicion: np.ndarray  # bool: hubo posición ese día

    @property
    def minimo_sharpe(self) -> float:
        return min(self.sharpe_a, self.sharpe_b)

    @property
    def vol(self) -> float:
        """La volatilidad diaria en el descubrimiento (todos los días, también los sin posición)."""
        return float(np.std(self.rend, ddof=1)) if len(self.rend) > 1 else 0.0

    @classmethod
    def de_serie(
        cls,
        id: str,
        simbolo: str,
        lado: Lado,
        familia: str,
        dias: np.ndarray,
        rend: np.ndarray,
        posicion: np.ndarray,
        hasta_dia: int,
    ) -> Candidata:
        """Corta la serie en `hasta_dia` (incluido) y calcula el Sharpe de cada mitad del tramo
        cortado: lo posterior no se mira, ni siquiera para calcular un porcentaje."""
        d = np.asarray(dias)
        k = d <= hasta_dia
        d, r, p = d[k], np.asarray(rend, float)[k], np.asarray(posicion, bool)[k]
        m = len(d) // 2
        return cls(id, simbolo, lado, familia, sharpe_anual(r[:m]), sharpe_anual(r[m:]), d, r, p)


def exposicion(simbolo: str, lado: Lado) -> dict[str, int]:
    """+1 en la divisa que se compra y −1 en la que se vende (el activo es BASE+COTIZADA)."""
    base, cotizada = simbolo[:3], simbolo[3:6]
    s = 1 if lado == "largo" else -1
    return {base: s, cotizada: -s}


def correlacion(a: Candidata, b: Candidata, minimo_dias: int = MINIMO_DIAS_COMUNES) -> float:
    """Correlación de Pearson (con signo) de los rendimientos diarios, solo en los días comunes en
    que alguna de las dos tiene posición. Con menos de `minimo_dias` de esos, o si una no varía,
    1,0: se toma como alta."""
    comunes, ia, ib = np.intersect1d(a.dias, b.dias, return_indices=True)
    activo = a.posicion[ia] | b.posicion[ib]
    if len(comunes) == 0 or int(activo.sum()) < minimo_dias:
        return 1.0
    x, y = a.rend[ia][activo], b.rend[ib][activo]
    if float(np.std(x)) == 0.0 or float(np.std(y)) == 0.0:
        return 1.0
    c = float(np.corrcoef(x, y)[0, 1])
    return 1.0 if np.isnan(c) else c


def seleccionar(
    candidatas: list[Candidata],
    *,
    max_componentes: int = MAX_COMPONENTES,
    corr_max: float = CORR_MAX,
    max_divisa_neta: int = MAX_DIVISA_NETA,
    minimo_dias: int = MINIMO_DIAS_COMUNES,
) -> list[Candidata]:
    """La selección del plan §4. Orden: el mínimo de los Sharpe de las dos mitades, de mayor a
    menor (empate: el id). Se toma la siguiente si su correlación con cada elegida es < `corr_max`,
    no hay ya otra del mismo activo, lado y familia, y la exposición neta de cada divisa no pasa de
    `max_divisa_neta` componentes. Se para en `max_componentes`."""
    elegidas: list[Candidata] = []
    neta: dict[str, int] = {}
    for c in sorted(candidatas, key=lambda x: (-x.minimo_sharpe, x.id)):
        if len(elegidas) >= max_componentes:
            break
        if any((e.simbolo, e.lado, e.familia) == (c.simbolo, c.lado, c.familia) for e in elegidas):
            continue
        if any(correlacion(c, e, minimo_dias) >= corr_max for e in elegidas):
            continue
        exp = exposicion(c.simbolo, c.lado)
        if any(abs(neta.get(d, 0) + s) > max_divisa_neta for d, s in exp.items()):
            continue
        elegidas.append(c)
        for d, s in exp.items():
            neta[d] = neta.get(d, 0) + s
    return elegidas


def combinar(
    series: list[tuple[np.ndarray, np.ndarray]], factores: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """La suma ponderada de los rendimientos diarios de los componentes, en la unión de sus días
    (un día sin dato de un componente cuenta 0). Sirve igual para la cartera y su referencia."""
    if not series:
        raise ValueError("no hay componentes que combinar")
    dias = np.unique(np.concatenate([d for d, _ in series]))
    out = np.zeros(len(dias))
    for (d, r), f in zip(series, factores, strict=True):
        out[np.searchsorted(dias, d)] += f * np.asarray(r, float)
    return dias, out


def riesgo_igualado(candidatas: list[Candidata], vol_objetivo: float) -> np.ndarray:
    """El factor de riesgo de cada componente (sobre su riesgo base): todos con la misma
    volatilidad propia en el descubrimiento (factor ∝ 1/vol) y escalados para que la cartera tenga
    la volatilidad diaria `vol_objetivo` (la de P0b)."""
    vols = np.array([c.vol for c in candidatas])
    if len(vols) == 0 or (vols <= 0).any():
        raise ValueError("un componente sin volatilidad en el descubrimiento no se puede igualar")
    f0 = 1.0 / vols
    _, r = combinar([(c.dias, c.rend) for c in candidatas], f0)
    s = float(np.std(r, ddof=1))
    if s <= 0:
        raise ValueError("la cartera no tiene volatilidad: no se puede escalar")
    out: np.ndarray = f0 * (vol_objetivo / s)
    return out
