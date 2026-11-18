"""La cartera como **una sola cuenta** (ADR-0063, fase 17 paso 6).

El motor (`core/engine`) simula una estrategia sobre un mercado: no hay un simulador con varias a
la vez, y `juntar_dias` (fase 12) suma los días de cada una como fracciones sin capital ni margen
compartidos, sin redondeo de lote y sin la exclusión largo/corto. Este módulo es el mínimo que
falta, y **no toca el motor**: recibe las operaciones que el motor ya dio a cada componente
(precio de entrada y de salida, distancia al stop y tiempos) y las reasigna en una cuenta:

- **Capital compartido:** el riesgo de cada operación es una fracción de la equity **realizada** de
  la cuenta en el momento de entrar (sin marcar a mercado lo abierto).
- **Lote:** `riesgo × equity / (dist_stop × valor_punto)`, redondeado hacia abajo al `paso_lote`
  y recortado a `lote_max`. Por debajo de `lote_min` se rechaza (o se sube al mínimo si
  `subir_al_minimo`, que cambia el riesgo real: queda anotado en la operación aceptada).
- **Margen compartido:** la suma de los márgenes abiertos no pasa de `margen_max × equity`.
- **Sin cobertura:** si hay abierta una posición del sentido contrario en el mismo activo, la nueva
  se ignora. Del mismo sentido en el mismo activo sí se permite (componentes distintos).
- Entradas simultáneas: por componente (orden de nombre). Las salidas con `t_salida ≤ t_entrada`
  se procesan antes de decidir cada entrada.

**Qué falta respecto del motor** (se lleva a Adrián): la equity aquí es la realizada, así que lo
peor del día de `a_dias` es el cierre si es negativo, sin el flotante intradía; la comisión y el
swap llegan ya como `coste_lote` y el precio de salida con el spread del motor. La validación fina
(cuánto cambia con el flotante) es de la calibración con datos reales, paso 9.
"""

from collections import Counter
from dataclasses import dataclass, field
from math import floor

import numpy as np

from core.propfirm import Dias

NS_DIA = 86_400 * 10**9


@dataclass(frozen=True)
class Operacion:
    """Una operación de un componente, tal como la dio el motor a riesgo base."""

    componente: str
    simbolo: str
    direccion: int  # +1 largo, -1 corto
    t_entrada: int  # ns (apertura de t+1)
    t_salida: int
    precio_entrada: float  # con el spread ya aplicado
    precio_salida: float
    dist_stop: float  # en precio
    riesgo: float  # fracción de la equity (ya con el factor de riesgo del componente)
    valor_punto: float  # moneda de la cuenta por unidad de precio y por lote
    margen_lote: float  # margen por lote, en moneda de la cuenta
    coste_lote: float  # comisión + swap por lote, en moneda de la cuenta


@dataclass(frozen=True)
class ParametrosCuenta:
    capital: float
    paso_lote: float = 0.01
    lote_min: float = 0.01
    lote_max: float = 100.0
    margen_max: float = 1.0  # fracción de la equity que puede ir en margen
    subir_al_minimo: bool = False
    desfase_dia_ns: int = 0  # el día del bróker = (t + desfase) // 24 h


@dataclass(frozen=True)
class Aceptada:
    componente: str
    simbolo: str
    direccion: int
    t_entrada: int
    t_salida: int
    lotes: float
    pnl: float
    subida_al_minimo: bool = False


@dataclass
class ResultadoCuenta:
    aceptadas: list[Aceptada]
    rechazadas: dict[str, int]
    dias: np.ndarray  # días con alguna salida
    rend: np.ndarray  # lo que movió cada uno, sobre la equity con que empezó el día
    equity_final: float
    capital: float
    avisos: list[str] = field(default_factory=list)

    def a_dias(self) -> Dias:
        """Los días para `core.propfirm`: sin flotante intradía, lo peor del día es el cierre si
        es pérdida y lo mejor el cierre si es ganancia (ver el aviso en la cabecera)."""
        return Dias(
            self.rend, np.minimum(self.rend, 0.0), np.maximum(self.rend, 0.0),
            np.ones(len(self.rend), bool), self.capital,
        )  # fmt: skip


def _validar(o: Operacion) -> None:
    if o.dist_stop <= 0:
        raise ValueError(f"{o.componente}: la distancia al stop tiene que ser positiva")
    if o.t_salida < o.t_entrada:
        raise ValueError(f"{o.componente}: la salida es anterior a la entrada")
    if o.direccion not in (-1, 1):
        raise ValueError(f"{o.componente}: la dirección es +1 o -1")


def _pnl(o: Operacion, lotes: float) -> float:
    return lotes * (
        o.direccion * (o.precio_salida - o.precio_entrada) * o.valor_punto - o.coste_lote
    )


def simular_cuenta(operaciones: list[Operacion], p: ParametrosCuenta) -> ResultadoCuenta:
    """Reasigna las operaciones en una cuenta con capital y margen compartidos."""
    for o in operaciones:
        _validar(o)
    orden = sorted(operaciones, key=lambda o: (o.t_entrada, o.componente, o.simbolo, o.t_salida))
    equity = p.capital
    abiertas: list[tuple[Operacion, float]] = []  # (operación, lotes)
    tomadas: list[tuple[Operacion, float, bool]] = []  # (operación, lotes, subida al mínimo)
    rechazadas: Counter[str] = Counter()
    cierres: list[tuple[int, float]] = []  # (t_salida, pnl) en orden de cierre

    def cerrar_hasta(t: int) -> None:
        nonlocal equity
        listas = sorted(
            (x for x in abiertas if x[0].t_salida <= t),
            key=lambda x: (x[0].t_salida, x[0].componente),
        )
        for o, lotes in listas:
            abiertas.remove((o, lotes))
            pnl = _pnl(o, lotes)
            equity += pnl
            cierres.append((o.t_salida, pnl))

    for o in orden:
        cerrar_hasta(o.t_entrada)
        if equity <= 0:
            rechazadas["sin_capital"] += 1
            continue
        if any(a.simbolo == o.simbolo and a.direccion != o.direccion for a, _ in abiertas):
            rechazadas["cobertura"] += 1
            continue
        crudo = o.riesgo * equity / (o.dist_stop * o.valor_punto)
        lotes = min(floor(crudo / p.paso_lote + 1e-9) * p.paso_lote, p.lote_max)
        sube = False
        if lotes < p.lote_min - 1e-12:
            if not p.subir_al_minimo:
                rechazadas["lote_minimo"] += 1
                continue
            lotes, sube = p.lote_min, True
        lotes = round(lotes, 10)
        usado = sum(x.margen_lote * lt for x, lt in abiertas)
        if usado + o.margen_lote * lotes > p.margen_max * equity + 1e-9:
            rechazadas["margen"] += 1
            continue
        abiertas.append((o, lotes))
        tomadas.append((o, lotes, sube))
    cerrar_hasta(np.iinfo(np.int64).max)

    aceptadas = [
        Aceptada(o.componente, o.simbolo, o.direccion, o.t_entrada, o.t_salida, lt, _pnl(o, lt), s)
        for o, lt, s in tomadas
    ]
    dias, rend = _diarios(cierres, p)
    subidas = sum(1 for _, _, s in tomadas if s)
    avisos = []
    if subidas:
        avisos.append(f"{subidas} operaciones subidas al lote mínimo: riesgo real mayor")
    return ResultadoCuenta(aceptadas, dict(rechazadas), dias, rend, equity, p.capital, avisos)


def _diarios(
    cierres: list[tuple[int, float]], p: ParametrosCuenta
) -> tuple[np.ndarray, np.ndarray]:
    dias: list[int] = []
    rend: list[float] = []
    equity = p.capital
    inicio = p.capital
    actual: int | None = None
    acumulado = 0.0
    for t, pnl in cierres:
        d = (t + p.desfase_dia_ns) // NS_DIA
        if actual is None:
            actual = d
        elif d != actual:
            dias.append(actual)
            rend.append(acumulado / inicio if inicio > 0 else float("nan"))
            actual, inicio, acumulado = d, equity, 0.0
        acumulado += pnl
        equity += pnl
    if actual is not None:
        dias.append(actual)
        rend.append(acumulado / inicio if inicio > 0 else float("nan"))
    return np.array(dias, np.int64), np.array(rend)
