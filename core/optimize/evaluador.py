"""Evalúa combinaciones con backtests completos, en serie o en paralelo por procesos (§8).

Cada proceso construye el mercado una vez y guarda en caché los indicadores que comparten
las combinaciones. Los resultados vuelven en el orden pedido, así que el resultado es el
mismo con 1 que con 12 procesos (spawn en Windows: el estado del proceso se crea en
`_iniciar`).
"""

import os
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from types import TracebackType
from typing import Any, Self

import numpy as np

from core.data.ficha import FichaSimbolo
from core.engine.compilar import Cache
from core.engine.mercado import Mercado, SerieConversion, construir
from core.engine.motor import Config, ejecutar
from core.graph.esquema import Grafo
from core.metrics.metricas import calcular, resumen, retornos_diarios
from core.optimize.espacio import Espacio, Indice
from core.optimize.objetivo import Objetivo
from core.optimize.optimizador import Evaluado


@dataclass(frozen=True)
class Tarea:
    """Todo lo necesario para evaluar en otro proceso. La tabla base ya viene cortada al
    tramo que se optimiza (el de entrenamiento: el holdout nunca llega aquí)."""

    grafo: Grafo
    tabla: Any  # pa.Table con la serie base
    tf_base: str
    tf: str
    ficha: FichaSimbolo
    config: Config = field(default_factory=Config)
    objetivo: Objetivo = field(default_factory=Objetivo)
    conversion: SerieConversion | None = None


class _Estado:
    def __init__(self, t: Tarea) -> None:
        self.t = t
        self.m: Mercado = construir(t.tabla, t.tf_base, t.tf, t.ficha, conversion=t.conversion)
        self.espacio = Espacio.desde_grafo(t.grafo)
        self.cache: Cache = {}

    def evaluar(self, idx: Indice) -> Evaluado:
        t, m = self.t, self.m
        g = self.espacio.aplicar(t.grafo, idx)
        r = ejecutar(g, m, t.config, cache=self.cache)
        met = calcular(
            r.operaciones,
            r.equity,
            r.equity_ts,
            capital=t.config.capital,
            clase=t.ficha.clase,
            calendario=m.calendario,
            ts_base=m.base.ts,
            dia_equity=m.barra.dia,
        )
        _, rd = retornos_diarios(r.equity, r.equity_ts, m.calendario, t.config.capital, m.barra.dia)
        return Evaluado(
            idx=idx,
            valores=self.espacio.valores(idx),
            puntuacion=t.objetivo.puntuar(met),
            rentable=met["rentabilidad"]["beneficio_neto"] > 0,
            metricas=resumen(met),
            retornos=rd,
        )

    def dias(self) -> np.ndarray:
        r = ejecutar(self.t.grafo, self.m, self.t.config, cache=self.cache)
        d, _ = retornos_diarios(r.equity, r.equity_ts, self.m.calendario, self.t.config.capital)
        return d


_ESTADO: _Estado | None = None
_HILOS = ("POLARS_MAX_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")


def _iniciar(t: Tarea) -> None:
    global _ESTADO
    _ESTADO = _Estado(t)


def _trozo(idxs: list[Indice]) -> list[Evaluado]:
    assert _ESTADO is not None
    return [_ESTADO.evaluar(x) for x in idxs]


# En serie, cada cuántas combinaciones se avisa del avance.
AVISO_CADA = 25


class EvaluadorBacktest:
    """Se usa como función `evaluar` del optimizador (úsese con `with`).

    Arrancar un proceso cuesta unos 6 s (importar y cargar los núcleos de Numba), y el PC
    evalúa unas 60 combinaciones por segundo en uno solo. Por eso el grupo de procesos solo
    se abre cuando llega un lote de al menos `umbral_paralelo` combinaciones, y desde
    entonces se usa para los lotes que merecen repartirse. Los lotes pequeños (la vecindad de
    la meseta, las generaciones de la genética) van en serie.
    """

    def __init__(
        self,
        tarea: Tarea,
        procesos: int = 1,
        umbral_paralelo: int = 2000,
        al_evaluar: Callable[[int], None] | None = None,
    ) -> None:
        """`al_evaluar(n)`: se llama con cada tanda de n combinaciones ya evaluadas (el avance
        de la API). No cambia nada de lo que se evalúa ni de su orden."""
        self.tarea = tarea
        self.al_evaluar = al_evaluar
        self.procesos = max(1, procesos)
        self.umbral_paralelo = umbral_paralelo
        self._local: _Estado | None = None
        self._grupo: ProcessPoolExecutor | None = None
        self._entorno: dict[str, str | None] = {}

    def _abrir_grupo(self) -> ProcessPoolExecutor:
        if self._grupo is None:
            # Un hilo por proceso: si no, cada uno de los N procesos abre su propio grupo de
            # hilos de polars y de numpy, y compiten por los mismos núcleos. Las variables
            # tienen que existir antes de que los procesos importen nada (spawn).
            for var in _HILOS:
                self._entorno[var] = os.environ.get(var)
                os.environ[var] = "1"
            self._grupo = ProcessPoolExecutor(
                self.procesos, initializer=_iniciar, initargs=(self.tarea,)
            )
        return self._grupo

    def _estado_local(self) -> _Estado:
        if self._local is None:
            self._local = _Estado(self.tarea)
        return self._local

    def __call__(self, idxs: list[Indice]) -> list[Evaluado]:
        grande = len(idxs) >= self.umbral_paralelo
        repartir = len(idxs) >= 4 * self.procesos and (grande or self._grupo is not None)
        if self.procesos == 1 or not repartir:
            local = self._estado_local()
            hechos: list[Evaluado] = []
            for x in idxs:
                hechos.append(local.evaluar(x))
                if self.al_evaluar and len(hechos) % AVISO_CADA == 0:
                    self.al_evaluar(AVISO_CADA)
            if self.al_evaluar and len(hechos) % AVISO_CADA:
                self.al_evaluar(len(hechos) % AVISO_CADA)
            return hechos
        grupo = self._abrir_grupo()
        tam = max(1, -(-len(idxs) // (self.procesos * 4)))
        trozos = [idxs[i : i + tam] for i in range(0, len(idxs), tam)]
        salida: list[Evaluado] = []
        for parte in grupo.map(_trozo, trozos):  # en el orden de los trozos: el mismo resultado
            salida += parte
            if self.al_evaluar:
                self.al_evaluar(len(parte))
        return salida

    def dias(self) -> np.ndarray:
        """Los días del bróker de los retornos diarios (iguales en todas las combinaciones)."""
        return self._estado_local().dias()

    def cerrar(self) -> None:
        if self._grupo is not None:
            self._grupo.shutdown()
            self._grupo = None
        for var, valor in self._entorno.items():
            if valor is None:
                os.environ.pop(var, None)
            else:
                os.environ[var] = valor
        self._entorno = {}

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        tipo: type[BaseException] | None,
        valor: BaseException | None,
        traza: TracebackType | None,
    ) -> None:
        self.cerrar()
