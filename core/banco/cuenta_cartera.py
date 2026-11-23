"""La cartera como **una sola cuenta** (ADR-0063, fase 17 paso 6).

El motor (`core/engine`) simula una estrategia sobre un mercado: no hay un simulador con varias a
la vez, y `juntar_dias` (fase 12) suma los días de cada una como fracciones sin capital ni margen
compartidos, sin redondeo de lote y sin la exclusión largo/corto. Este módulo es el mínimo que
falta, y **no toca el motor**: recibe las operaciones que el motor ya dio a cada componente
(precio de entrada y de salida, distancia al stop y tiempos) y las reasigna en una cuenta:

- **Capital compartido:** el riesgo de cada operación es una fracción de la equity de la cuenta en
  el momento de entrar. Con `barras` es la del motor (`eq_actual` de `nucleo.simular`): el balance
  más lo flotante de cada posición abierta marcado a la apertura de la barra (bid para los largos,
  ask para los cortos). Sin `barras`, la equity realizada (sin marcar a mercado lo abierto).
- **Lote:** `riesgo × equity / (dist_stop × valor_punto)`, redondeado hacia abajo al `paso_lote`
  y recortado a `lote_max`. Por debajo de `lote_min` se rechaza (o se sube al mínimo si
  `subir_al_minimo`, que cambia el riesgo real: queda anotado en la operación aceptada).
- **Margen compartido:** la suma de los márgenes abiertos no pasa de `margen_max × equity` (la
  misma equity con que se dimensiona).
- **Sin cobertura:** si hay abierta una posición del sentido contrario en el mismo activo, la nueva
  se ignora. Del mismo sentido en el mismo activo sí se permite (componentes distintos).
- **Límite al dólar (fase 18, plan §2, `max_divisa_neta`):** la exposición neta a cada divisa no
  pasa de N posiciones abiertas en el mismo sentido. Cada posición de un par `BASE+COTIZADA` suma
  +1 en la divisa que compra y −1 en la que vende (el oro, XAUUSD, también: compra XAU y vende
  USD); una entrada que dejaría una divisa en más de N de valor absoluto, **y** que aumenta su
  exposición neta, no se abre (se cuenta como `divisa`); la que la reduce se abre siempre. Los
  activos que no son un par de seis letras (los índices) no tienen exposición. Sin el parámetro
  (por defecto, la fase 17), no hay límite.
- Entradas simultáneas: por componente (orden de nombre). Las salidas con `t_salida ≤ t_entrada`
  se procesan antes de decidir cada entrada.

**El flotante intradía (`barras`).** Con las barras H1 de cada activo (`Barras`), la cuenta marca a
mercado cada posición abierta y `a_dias()` da, de cada día del bróker, la **peor** y la **mejor**
equity de la cuenta, no solo el cierre. Lo peor de cada barra es el mínimo del bid de un largo y el
máximo del ask para un corto (el diferencial de cierre ya va dentro: el ask es bid + spread), y se
suma entre posiciones **como si coincidieran en la misma barra**, que es lo que hace el motor para
el stop out (`eq_peor`). Una posición no puede estar por debajo de su stop mientras sigue abierta:
el peor precio se recorta en el nivel del stop (o en el precio de salida si fue un hueco peor).

Frente al motor y `core/propfirm` es **igual o más exigente**: el motor da la equity al cierre de
cada barra (`Resultado.equity`) y solo usa el peor precio para el stop out; aquí el peor precio de
cada barra entra en el mínimo del día. Con `modo_peor="cierre"` la cuenta usa lo mismo que el motor
(precio de cierre de cada barra), y con un solo componente coincide con `retornos_diarios` del
motor: es la prueba de coherencia. Lo que no cubre: la comisión y el swap de lo abierto entran al
cerrar (como en la equity del motor), y las barras H1 no ven el orden dentro de la hora.

`rend` y `dias` siguen siendo los realizados (un valor por día con alguna salida); con `barras`,
`flotante` trae la serie diaria marcada a mercado (todos los días de las barras entre la primera
entrada y la última salida), que es la que se parece a la del motor.
"""

from collections import Counter
from dataclasses import dataclass, field
from math import floor
from typing import Literal

import numpy as np

from core.data.tiempo import Calendario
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
    # Lo que vale una unidad de precio por lote al salir (el motor convierte con la cotización de
    # la barra de salida: USDJPY, XAUUSD no, EURUSD sí). None: el de la entrada.
    valor_punto_salida: float | None = None


@dataclass(frozen=True)
class ParametrosCuenta:
    capital: float
    paso_lote: float = 0.01
    lote_min: float = 0.01
    lote_max: float = 100.0
    margen_max: float = 1.0  # fracción de la equity que puede ir en margen
    subir_al_minimo: bool = False
    desfase_dia_ns: int = 0  # el día del bróker = (t + desfase) // 24 h
    # El calendario del bróker (con el horario de verano): si se da, manda sobre `desfase_dia_ns`.
    calendario: Calendario | None = None
    # Con barras: «peor» (el peor precio de cada barra) o «cierre» (como la equity del motor).
    modo_peor: Literal["peor", "cierre"] = "peor"
    # Tope a la exposición neta a cada divisa, en posiciones abiertas en el mismo sentido (fase 18:
    # 3). None: sin límite.
    max_divisa_neta: int | None = None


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


@dataclass(frozen=True, eq=False)
class Barras:
    """Las barras de un activo para marcar a mercado (todas de la misma longitud): inicio en ns,
    día del bróker, y bid y ask de apertura, máximo, mínimo y cierre. `valor_punto` es lo que vale
    una unidad de precio por lote en cada barra, en moneda de la cuenta (contrato × conversión)."""

    simbolo: str
    ts: np.ndarray
    dia: np.ndarray
    o_bid: np.ndarray
    o_ask: np.ndarray
    hi_bid: np.ndarray
    lo_bid: np.ndarray
    hi_ask: np.ndarray
    lo_ask: np.ndarray
    c_bid: np.ndarray
    c_ask: np.ndarray
    valor_punto: np.ndarray

    def __post_init__(self) -> None:
        n = len(self.ts)
        for nombre in ("dia", "o_bid", "o_ask", "hi_bid", "lo_bid", "hi_ask", "lo_ask", "c_bid",
                       "c_ask", "valor_punto"):  # fmt: skip
            if len(getattr(self, nombre)) != n:
                raise ValueError(f"{self.simbolo}: `{nombre}` no tiene la longitud de `ts`")
        if n > 1 and (np.diff(self.ts) <= 0).any():
            raise ValueError(f"{self.simbolo}: las barras no están en orden estricto de tiempo")


@dataclass(frozen=True)
class Flotante:
    """La serie diaria de la cuenta marcada a mercado, en fracción de la equity con que cerró el
    día anterior (el primer día, del capital)."""

    dias: np.ndarray
    cierre: np.ndarray
    minimo: np.ndarray  # lo peor del día (nunca por encima de 0 ni del cierre)
    maximo: np.ndarray  # lo mejor del día (nunca por debajo de 0 ni del cierre)
    operado: np.ndarray


@dataclass
class ResultadoCuenta:
    aceptadas: list[Aceptada]
    rechazadas: dict[str, int]
    dias: np.ndarray  # días con alguna salida
    rend: np.ndarray  # lo que movió cada uno, sobre la equity con que empezó el día
    equity_final: float
    capital: float
    avisos: list[str] = field(default_factory=list)
    flotante: Flotante | None = None  # solo con `barras`

    def a_dias(self) -> Dias:
        """Los días para `core.propfirm`. Con `barras`, lo peor y lo mejor de cada día son los de la
        equity marcada a mercado dentro del día; sin ellas, el cierre si es pérdida (o ganancia):
        más blando que el motor (ver la cabecera)."""
        f = self.flotante
        if f is not None:
            return Dias(f.cierre, f.minimo, f.maximo, f.operado, self.capital)
        return Dias(
            self.rend, np.minimum(self.rend, 0.0), np.maximum(self.rend, 0.0),
            np.ones(len(self.rend), bool), self.capital,
        )  # fmt: skip


def exposicion_divisas(simbolo: str, direccion: int) -> dict[str, int]:
    """+1 en la divisa que se compra y −1 en la que se vende, para un par de seis letras
    (`BASE+COTIZADA`, también XAUUSD). Un índice u otro activo no tiene exposición a divisas."""
    if len(simbolo) != 6 or not simbolo.isalpha():
        return {}
    return {simbolo[:3]: direccion, simbolo[3:]: -direccion}


def supera_limite_divisa(
    abiertas: list[tuple[Operacion, float]], nueva: Operacion, limite: int
) -> bool:
    """Si abrir `nueva` dejaría alguna divisa con más de `limite` posiciones netas en el mismo
    sentido y aumentando su exposición (la que la reduce se abre siempre)."""
    neta: Counter[str] = Counter()
    for o, _ in abiertas:
        for d, s in exposicion_divisas(o.simbolo, o.direccion).items():
            neta[d] += s
    for d, s in exposicion_divisas(nueva.simbolo, nueva.direccion).items():
        despues = neta[d] + s
        if abs(despues) > limite and abs(despues) > abs(neta[d]):
            return True
    return False


def _validar(o: Operacion) -> None:
    if o.dist_stop <= 0:
        raise ValueError(f"{o.componente}: la distancia al stop tiene que ser positiva")
    if o.t_salida < o.t_entrada:
        raise ValueError(f"{o.componente}: la salida es anterior a la entrada")
    if o.direccion not in (-1, 1):
        raise ValueError(f"{o.componente}: la dirección es +1 o -1")


def _pnl(o: Operacion, lotes: float) -> float:
    vp = o.valor_punto if o.valor_punto_salida is None else o.valor_punto_salida
    return lotes * (o.direccion * (o.precio_salida - o.precio_entrada) * vp - o.coste_lote)


def _dia_de(t: int, p: ParametrosCuenta) -> int:
    ts = np.array([t], np.int64)
    if p.calendario is not None:
        return int(p.calendario.dia(ts)[0])
    return int(np.floor_divide(ts + p.desfase_dia_ns, NS_DIA)[0])


def _flotante_abiertas(
    abiertas: list[tuple[Operacion, float]], t: int, barras: dict[str, Barras]
) -> float:
    """Lo flotante de las posiciones abiertas en el instante `t`, marcado a la apertura de la barra
    que lo contiene (bid el largo, ask el corto), como `eq_actual` del motor."""
    total = 0.0
    for o, lotes in abiertas:
        b = barras.get(o.simbolo)
        if b is None:
            continue
        i = int(np.searchsorted(b.ts, t, side="right")) - 1
        if i < 0:
            continue
        px = b.o_bid[i] if o.direccion > 0 else b.o_ask[i]
        total += o.direccion * (px - o.precio_entrada) * b.valor_punto[i] * lotes
    return total


def simular_cuenta(
    operaciones: list[Operacion],
    p: ParametrosCuenta,
    barras: dict[str, Barras] | None = None,
) -> ResultadoCuenta:
    """Reasigna las operaciones en una cuenta con capital y margen compartidos. `barras` (por
    símbolo) activa el flotante: dimensionado con la equity marcada y la serie diaria con lo peor
    de cada barra (ver la cabecera). Los símbolos sin barras se tratan como sin flotante."""
    for o in operaciones:
        _validar(o)
    barras = barras or {}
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
        eq = equity + (_flotante_abiertas(abiertas, o.t_entrada, barras) if barras else 0.0)
        if eq <= 0:
            rechazadas["sin_capital"] += 1
            continue
        if any(a.simbolo == o.simbolo and a.direccion != o.direccion for a, _ in abiertas):
            rechazadas["cobertura"] += 1
            continue
        if p.max_divisa_neta is not None and supera_limite_divisa(abiertas, o, p.max_divisa_neta):
            rechazadas["divisa"] += 1
            continue
        crudo = o.riesgo * eq / (o.dist_stop * o.valor_punto)
        lotes = min(floor(crudo / p.paso_lote + 1e-9) * p.paso_lote, p.lote_max)
        sube = False
        if lotes < p.lote_min - 1e-12:
            if not p.subir_al_minimo:
                rechazadas["lote_minimo"] += 1
                continue
            lotes, sube = p.lote_min, True
        lotes = round(lotes, 10)
        usado = sum(x.margen_lote * lt for x, lt in abiertas)
        if usado + o.margen_lote * lotes > p.margen_max * eq + 1e-9:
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
    flotante = None
    if barras and tomadas:
        sin = sorted({o.simbolo for o, _, _ in tomadas} - set(barras))
        if sin:
            avisos.append(f"sin barras para marcar a mercado: {', '.join(sin)}")
        flotante = _serie_flotante([(o, lt) for o, lt, _ in tomadas], p, barras)
    return ResultadoCuenta(
        aceptadas, dict(rechazadas), dias, rend, equity, p.capital, avisos, flotante
    )


def _serie_flotante(
    tomadas: list[tuple[Operacion, float]], p: ParametrosCuenta, barras: dict[str, Barras]
) -> Flotante | None:
    """La equity de la cuenta en cada barra (peor, mejor y cierre) y su agrupación por día."""
    con_barras = [(o, lt) for o, lt in tomadas if o.simbolo in barras]
    if not con_barras:
        return None
    t0 = min(o.t_entrada for o, _ in con_barras)
    t1 = max(o.t_salida for o, _ in con_barras)
    simbolos = sorted({o.simbolo for o, _ in con_barras})
    # Las barras de cada activo desde la que contiene la primera entrada hasta la que contiene la
    # última salida; la rejilla común es la unión de sus inicios.
    recorte: dict[str, tuple[int, int]] = {}
    for s in simbolos:
        b = barras[s]
        i0 = max(int(np.searchsorted(b.ts, t0, side="right")) - 1, 0)
        i1 = min(int(np.searchsorted(b.ts, t1, side="left")), len(b.ts) - 1)
        recorte[s] = (i0, max(i1, i0))
    rejilla = np.unique(np.concatenate([barras[s].ts[a : b + 1] for s, (a, b) in recorte.items()]))
    n = len(rejilla)
    dia_g = np.zeros(n, np.int64)
    g_de: dict[str, np.ndarray] = {}
    for s in simbolos:
        a, z = recorte[s]
        g = np.searchsorted(rejilla, barras[s].ts[a : z + 1])
        g_de[s] = g
        dia_g[g] = barras[s].dia[a : z + 1]
    peor = np.zeros(n)
    mejor = np.zeros(n)
    cierre_f = np.zeros(n)
    abiertas_n = np.zeros(n, np.int64)
    al_inicio = np.zeros(n + 1)
    al_final = np.zeros(n + 1)
    usar_cierre = p.modo_peor == "cierre"
    for o, lt in con_barras:
        b = barras[o.simbolo]
        a, tope = recorte[o.simbolo]
        j0 = max(int(np.searchsorted(b.ts, o.t_entrada, side="right")) - 1, a)
        j1 = min(max(int(np.searchsorted(b.ts, o.t_salida, side="left")) - 1, j0), tope)
        sl = slice(j0, j1 + 1)
        d = o.direccion
        vp = b.valor_punto[sl] * lt
        pe, ps = o.precio_entrada, o.precio_salida
        if d > 0:
            piso = min(ps, pe - o.dist_stop)
            px_peor = b.c_bid[sl] if usar_cierre else np.maximum(b.lo_bid[sl], piso)
            px_mejor = b.c_bid[sl] if usar_cierre else b.hi_bid[sl]
            px_cierre = b.c_bid[sl]
        else:
            techo = max(ps, pe + o.dist_stop)
            px_peor = b.c_ask[sl] if usar_cierre else np.minimum(b.hi_ask[sl], techo)
            px_mejor = b.c_ask[sl] if usar_cierre else b.lo_ask[sl]
            px_cierre = b.c_ask[sl]
        g = g_de[o.simbolo][j0 - a : j1 - a + 1]
        peor[g] += d * (px_peor - pe) * vp
        mejor[g] += d * (px_mejor - pe) * vp
        # Sale en la apertura de la barra siguiente (salida por tiempo): al cierre de esta aún
        # flota, y lo realizado entra en la siguiente. Si sale dentro de la barra (stop, objetivo),
        # al cierre ya está realizada.
        abre = j1 + 1 < len(b.ts) and o.t_salida == int(b.ts[j1 + 1])
        k = len(g) if abre else len(g) - 1
        cierre_f[g[:k]] += d * (px_cierre[:k] - pe) * vp[:k]
        abiertas_n[g] += 1
        pnl = _pnl(o, lt)
        al_inicio[g[-1] + 1] += pnl  # al inicio de la barra siguiente, en los dos casos
        al_final[g[-1] + 1 if abre else g[-1]] += pnl
    saldo_ini = p.capital + np.cumsum(al_inicio)  # [g]: lo realizado al empezar la barra g
    saldo_fin = p.capital + np.cumsum(al_final)  # [g]: lo realizado al terminar la barra g
    eq_peor = saldo_ini[:n] + peor
    eq_mejor = saldo_ini[:n] + mejor
    eq_cierre = saldo_fin[:n] + cierre_f
    cambios = np.flatnonzero(np.diff(dia_g)) + 1
    ini = np.r_[0, cambios]
    fin = np.r_[cambios, n]
    dias, cierre, minimo, maximo, operado = [], [], [], [], []
    previo = p.capital
    for x, y in zip(ini, fin, strict=True):
        cierre_dia = float(eq_cierre[y - 1])
        if previo > 0:
            lo = min(float(eq_peor[x:y].min()), cierre_dia)
            hi = max(float(eq_mejor[x:y].max()), cierre_dia)
            cierre.append(cierre_dia / previo - 1.0)
            minimo.append(min(lo / previo - 1.0, 0.0))
            maximo.append(max(hi / previo - 1.0, 0.0))
        else:
            cierre.append(float("nan"))
            minimo.append(float("nan"))
            maximo.append(float("nan"))
        dias.append(int(dia_g[x]))
        operado.append(bool(abiertas_n[x:y].any()))
        previo = cierre_dia
    return Flotante(
        np.array(dias, np.int64), np.array(cierre), np.array(minimo), np.array(maximo),
        np.array(operado, bool),
    )  # fmt: skip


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
        d = _dia_de(t, p)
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
