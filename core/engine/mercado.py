"""Datos que ve el motor: la serie base (donde se ejecuta) y la del timeframe de la
estrategia (donde se calculan las señales), con el día del bróker y la conversión a la
divisa de la cuenta."""

from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np

from core.data.ficha import FichaSimbolo
from core.data.remuestreo import TF_NS, Agregado, remuestrear
from core.data.tiempo import DIA_NS, Calendario


class ErrorMercado(ValueError):
    pass


@dataclass
class Serie:
    ts: np.ndarray  # ns UTC de apertura
    o: np.ndarray  # bid
    h: np.ndarray
    lo: np.ndarray
    c: np.ndarray
    ao: np.ndarray  # ask (relleno con bid + spread si falta)
    ah: np.ndarray
    al: np.ndarray
    ac: np.ndarray
    volumen: np.ndarray
    dia: np.ndarray  # día del bróker (días desde 1970)
    dia_semana: np.ndarray  # 0 = lunes
    hora_broker: np.ndarray  # minutos desde las 00:00 del bróker

    @property
    def n(self) -> int:
        return len(self.ts)

    def mo(self) -> np.ndarray:
        medio: np.ndarray = (self.o + self.ao) / 2
        return medio

    def mh(self) -> np.ndarray:
        medio: np.ndarray = (self.h + self.ah) / 2
        return medio

    def ml(self) -> np.ndarray:
        medio: np.ndarray = (self.lo + self.al) / 2
        return medio

    def mc(self) -> np.ndarray:
        medio: np.ndarray = (self.c + self.ac) / 2
        return medio


@dataclass
class Mercado:
    simbolo: str
    tf: str
    tf_base: str
    ficha: FichaSimbolo
    calendario: Calendario
    base: Serie
    barra: Serie
    i0: np.ndarray  # primera barra base de cada barra de la estrategia
    i1: np.ndarray  # primera barra base tras su cierre
    agregado: Agregado
    conversion: np.ndarray  # por barra base: divisa de beneficio -> divisa de la cuenta
    divisa_cuenta: str
    dataset_id: str | None = None
    barras_sin_ask_rellenadas: int = 0
    # Arrays que solo dependen del mercado y que el motor reutiliza en cada ejecución
    # (el optimizador ejecuta miles de combinaciones sobre el mismo mercado).
    memo: dict[str, Any] = field(default_factory=dict, repr=False, compare=False)

    @property
    def paso_ns(self) -> int:
        return TF_NS[self.tf]


def _serie(
    tabla: Any, cal: Calendario, punto: float, spread_puntos: float | None
) -> tuple[Serie, int]:
    col = {k: tabla.column(k).to_numpy(zero_copy_only=False) for k in tabla.column_names}
    o, h, lo, c = (np.asarray(col[k], np.float64) for k in ("open", "high", "low", "close"))
    ask = {k: np.asarray(col[f"ask_{k}"], np.float64) for k in ("open", "high", "low", "close")}
    falta = ~np.isfinite(ask["open"])
    rellenadas = int(falta.sum())
    if rellenadas:
        sp = np.asarray(col["spread"], np.float64) * punto
        if not np.isfinite(sp[falta]).all():
            # Sin ask ni spread en la barra: el spread de la última barra con ask, o el fijo.
            con_ask = np.where(~falta, ask["close"] - c, np.nan)
            ult = np.maximum.accumulate(np.where(np.isfinite(con_ask), np.arange(len(c)), -1))
            previo = np.where(ult >= 0, con_ask[np.maximum(ult, 0)], np.nan)
            sp = np.where(np.isfinite(sp), sp, previo)
            if spread_puntos is not None:
                sp = np.where(np.isfinite(sp), sp, spread_puntos * punto)
            if not np.isfinite(sp[falta]).all():
                raise ErrorMercado(
                    "hay barras sin ask, sin spread y sin referencia anterior; "
                    "indica un spread fijo en puntos"
                )
        for k, bid in (("open", o), ("high", h), ("low", lo), ("close", c)):
            ask[k] = np.where(falta, bid + sp, ask[k])
    ts = np.asarray(col["ts"], np.int64)
    reloj = cal.broker(ts)
    serie = Serie(
        ts=ts,
        o=o,
        h=h,
        lo=lo,
        c=c,
        ao=ask["open"],
        ah=ask["high"],
        al=ask["low"],
        ac=ask["close"],
        volumen=np.asarray(col["tick_volume"], np.float64),
        dia=np.floor_divide(reloj, DIA_NS),
        dia_semana=(np.floor_divide(reloj, DIA_NS) + 3) % 7,
        hora_broker=(reloj % DIA_NS) // (60 * 10**9),
    )
    return serie, rellenadas


@dataclass(frozen=True, eq=False)
class SerieConversion:
    """Cuánto vale una unidad de la divisa de beneficio en la de la cuenta, a la apertura de
    cada barra del par de conversión (GDAXI gana en EUR: la apertura del EURUSD). Es
    independiente de la serie base: se alinea con ella al construir el mercado, así que
    sirve igual con cualquier recorte, fin de semana quitado o ruido del Monte Carlo."""

    ts: np.ndarray  # int64, ns UTC, estrictamente creciente
    valor: np.ndarray  # float64, positivo y finito
    par: str = ""  # de dónde sale, para el manifiesto (vacío en las pruebas)
    dataset_id: str = ""
    invertida: bool = False  # el par va al revés (USDCAD para CAD)

    def hasta(self, corte_ns: int) -> SerieConversion:
        """Solo lo conocido antes del corte. Quien simula fechas posteriores (Vision Lab) no
        debe tomar tipos de cambio reales de dentro del holdout."""
        sel = self.ts < corte_ns
        return replace(self, ts=self.ts[sel], valor=self.valor[sel])

    def alinear(self, ts_base: np.ndarray) -> np.ndarray:
        """El último valor conocido en cada barra base. Falla si la serie empieza después."""
        if len(ts_base) and (len(self.ts) == 0 or int(ts_base[0]) < int(self.ts[0])):
            raise ErrorMercado("la serie de conversión empieza después de la serie base")
        i = np.searchsorted(self.ts, ts_base, side="right") - 1
        return np.asarray(self.valor[np.maximum(i, 0)], np.float64)


def _conversion(base: Serie, ficha: FichaSimbolo, divisa_cuenta: str, externa: Any) -> np.ndarray:
    if ficha.divisa_beneficio == divisa_cuenta:
        return np.ones(base.n)
    if isinstance(externa, SerieConversion):
        return externa.alinear(base.ts)
    if externa is not None:
        conv = np.asarray(externa, np.float64)
        if conv.shape != (base.n,):
            raise ErrorMercado("la serie de conversión no está alineada con la serie base")
        return conv
    # El propio símbolo convierte si su divisa base es la de la cuenta (USDJPY: JPY -> USD).
    # Con la apertura de la barra: el motor la usa ya en la apertura (tamaño de la entrada),
    # cuando el cierre aún no existe.
    if ficha.divisa_base == divisa_cuenta:
        conv_propia: np.ndarray = 1.0 / base.o
        return conv_propia
    raise ErrorMercado(
        f"para pasar {ficha.divisa_beneficio} a {divisa_cuenta} hace falta la serie de "
        "conversión (el par a la misma hora)"
    )


def construir(
    tabla_base: Any,
    tf_base: str,
    tf: str,
    ficha: FichaSimbolo,
    *,
    divisa_cuenta: str = "USD",
    conversion: Any = None,
    spread_puntos: float | None = None,
    dataset_id: str | None = None,
    siete_dias: bool = False,
) -> Mercado:
    """`siete_dias` (ADR-0067): conserva el sábado y el domingo del bróker (el cripto). Por defecto
    se quitan, como siempre."""
    cal = Calendario(ficha.zona_sesion, ficha.cierre_diario, siete_dias)
    ag = remuestrear(tabla_base, tf_base, tf, cal)
    base, rell = _serie(ag.base, cal, ficha.punto, spread_puntos)
    barra, _ = _serie(ag.tabla, cal, ficha.punto, spread_puntos) if tf != tf_base else (base, 0)
    if barra.n == 0:
        raise ErrorMercado("no hay barras en el periodo pedido")
    return Mercado(
        simbolo=ficha.simbolo,
        tf=tf,
        tf_base=tf_base,
        ficha=ficha,
        calendario=cal,
        base=base,
        barra=barra,
        i0=ag.i0,
        i1=ag.i1,
        agregado=ag,
        conversion=_conversion(base, ficha, divisa_cuenta, conversion),
        divisa_cuenta=divisa_cuenta,
        dataset_id=dataset_id,
        barras_sin_ask_rellenadas=rell,
    )
