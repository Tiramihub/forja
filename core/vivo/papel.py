"""Paper trading propio (§12; plan de la fase 7, §5).

Al cerrar cada barra se añade la barra nueva y se corre el **mismo motor** sobre la ventana que va
del calentamiento hasta ahora, operando solo desde que empezó el papel (`operar_desde_ns`, como el
watchdog). El estado de la cuenta en papel (operaciones cerradas, posiciones abiertas, balance y
equity) es el de esa ejecución: lo que ve el papel es lo que vería un backtest de esas barras, con
los mismos costes. El motor es determinista, así que volver a correrlo entero en cada barra da lo
mismo que llevar el estado a mano, y no se puede desincronizar.

Solo barras cerradas: la que aún se está formando nunca entra (sería mirar el futuro).
Aquí no hay red: las barras llegan hechas (`core/vivo/binance.py` para cripto).
"""

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from core.data.ficha import FichaSimbolo
from core.data.formato import ts_a_iso
from core.data.remuestreo import TF_NS
from core.engine.mercado import construir
from core.engine.motor import Config, ejecutar
from core.graph.esquema import Grafo
from core.validate.particion import recortar

CALENTAMIENTO_BARRAS = 500  # barras de la estrategia antes del inicio, para los indicadores


def tf_base_para(tf: str) -> str:
    """La resolución de las barras base del papel: M1 para estrategias de M1 y M5; si no, M15
    (la del modelo intrabarra de los datos de Dukascopy, ADR-0008)."""
    return "M1" if TF_NS[tf] < TF_NS["M15"] else "M15"


def calentamiento_ns(tf: str) -> int:
    return CALENTAMIENTO_BARRAS * TF_NS[tf]


@dataclass
class EstadoPapel:
    hasta: str  # apertura de la última barra base cerrada que entra
    barras: int
    balance: float
    equity: float
    cerradas: list[dict[str, Any]] = field(default_factory=list)
    abiertas: list[dict[str, Any]] = field(default_factory=list)
    equity_curva: list[tuple[int, float]] = field(
        default_factory=list
    )  # (s, equity) desde el inicio

    @property
    def netos(self) -> list[float]:
        return [float(x["neto"]) for x in self.cerradas]


def _fila(x: dict[str, Any]) -> dict[str, Any]:
    claves = ("orden", "direccion", "lotes", "precio_entrada", "precio_salida", "motivo", "neto",
              "r")  # fmt: skip
    return {k: x[k] for k in claves} | {"entrada": ts_a_iso(int(x["entrada_ts"])),
                                        "salida": ts_a_iso(int(x["salida_ts"]))}  # fmt: skip


def paso(
    grafo: Grafo,
    tabla_base: Any,
    tf_base: str,
    ficha: FichaSimbolo,
    desde_ns: int,
    *,
    capital: float = 10_000.0,
    ahora_ns: int | None = None,
    spread_puntos: float | None = None,
) -> EstadoPapel:
    """El estado del papel con las barras base de `tabla_base` (todas cerradas antes de
    `ahora_ns`, si se da: las que no, fuera)."""
    ts = tabla_base.column("ts").to_numpy()
    fin = int(ts[-1]) + TF_NS[tf_base] if len(ts) else desde_ns
    if ahora_ns is not None:
        fin = min(fin, (ahora_ns // TF_NS[tf_base]) * TF_NS[tf_base])
    inicio = desde_ns - calentamiento_ns(grafo.timeframe)
    tabla = recortar(tabla_base, inicio, fin, TF_NS[tf_base])
    if tabla.num_rows == 0 or fin <= desde_ns:
        return EstadoPapel(ts_a_iso(desde_ns), 0, capital, capital)
    m = construir(tabla, tf_base, grafo.timeframe, ficha, spread_puntos=spread_puntos)
    r = ejecutar(grafo, m, Config(capital=capital, operar_desde_ns=desde_ns))
    filas = r.operaciones.to_pylist() if r.operaciones.num_rows else []
    # Lo que sigue abierto al final de los datos lo cierra el motor con `fin_datos`: es lo abierto.
    cerradas = [_fila(x) for x in filas if x["motivo"] != "fin_datos"]
    abiertas = [_fila(x) for x in filas if x["motivo"] == "fin_datos"]
    balance = capital + sum(x["neto"] for x in cerradas)
    desde_j = int(np.searchsorted(r.equity_ts, desde_ns, side="left"))
    curva = [(int(t) // 10**9, float(e)) for t, e in zip(r.equity_ts[desde_j:], r.equity[desde_j:],
                                                      strict=True)]  # fmt: skip
    equity = float(r.equity[-1]) if len(r.equity) else capital
    return EstadoPapel(ts_a_iso(int(m.base.ts[-1])), int(m.base.n), float(balance), equity,
                       cerradas, abiertas, curva)  # fmt: skip


def nuevas_cerradas(antes: EstadoPapel | None, ahora: EstadoPapel) -> list[dict[str, Any]]:
    """Las operaciones que se han cerrado desde el estado anterior (para las alertas)."""
    vistas = {(x["entrada"], x["orden"], x["salida"]) for x in (antes.cerradas if antes else [])}
    return [x for x in ahora.cerradas if (x["entrada"], x["orden"], x["salida"]) not in vistas]
