"""Flujo de `forja autopro` (ADR-0019, plan de la Fase 2 §3), reutilizable por la API.

1. Las exclusiones pedidas (días, horas, lados) pasan a ser parámetros optimizables del
   grafo (`core/optimize/autopro.py`).
2. Se optimiza en el entrenamiento con el barrido grueso → fino. Es `forja optimizar` con el
   método `autopro`: cada combinación de las dos fases es una prueba de selección.
3. **Reproducibilidad.** Cada combinación del Top 5 se rehace desde el manifiesto: la
   estrategia guardada, los parámetros de su prueba en el registro y el dataset y el par de
   conversión, cargados de nuevo del almacén y en un evaluador nuevo. Sus retornos diarios y
   sus métricas deben ser los mismos, bit a bit.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo
from core.data.remuestreo import TF_NS
from core.data.tiempo import DIA_NS, DIAS_SEMANA, Calendario
from core.engine.motor import Config
from core.flujos.backtest import a_ns, asegurar_corte, elegir_dataset, serie_conversion
from core.flujos.optimizar import Optimizacion, optimizar_estrategia
from core.graph.migrar import cargar_fichero
from core.optimize.autopro import con_exclusiones
from core.optimize.espacio import Indice
from core.optimize.evaluador import EvaluadorBacktest, Tarea
from core.optimize.objetivo import Objetivo
from core.optimize.optimizador import ConfigOptimizacion
from core.progreso import Progreso
from core.trials.manifiesto import Manifiesto
from core.trials.registro import Registro
from core.validate.particion import recortar


@dataclass(frozen=True)
class Verificacion:
    idx: Indice
    prueba_id: int
    iguales: bool
    detalle: str


@dataclass
class AutoPro:
    optimizacion: Optimizacion
    exclusiones: set[str]
    verificaciones: list[Verificacion] = field(default_factory=list)

    @property
    def reproducible(self) -> bool:
        return all(v.iguales for v in self.verificaciones)


def verificar_reproducibilidad(
    o: Optimizacion,
    *,
    almacen: Almacen,
    registro: Registro,
    motor: Config,
    objetivo: Objetivo,
) -> list[Verificacion]:
    m = Manifiesto.leer(o.carpeta / "manifest.json")
    grafo = cargar_fichero(o.carpeta / "estrategia.json")
    d = m.dataset
    ficha = fichas_ejemplo()[d.simbolo]
    tabla = almacen.leer(d.dataset_id, d.simbolo, d.timeframe)
    tabla = recortar(tabla, a_ns(d.desde), a_ns(d.hasta), TF_NS[d.timeframe])
    conversion = (
        serie_conversion(almacen, ficha, dataset_id=m.conversion.dataset_id)
        if m.conversion
        else None
    )
    tarea = Tarea(grafo, tabla, d.timeframe, o.tf, ficha, motor, objetivo, conversion)
    out = []
    with EvaluadorBacktest(tarea, 1) as ev:
        for c in o.resultado.top:
            pid = o.pruebas[c.idx]
            prueba = registro.obtener(pid)
            nuevo = ev([c.idx])[0]
            ruta, col = (prueba.retornos_ruta or "#").split("#", 1)
            guardados = pq.read_table(almacen.raiz / ruta, columns=[col]).column(col).to_numpy()
            mismos_retornos = np.array_equal(np.asarray(nuevo.retornos), guardados, equal_nan=True)
            metricas = json.loads(json.dumps(nuevo.metricas | {"puntuacion": nuevo.puntuacion}))
            mismas_metricas = metricas == prueba.metricas
            detalle = (
                "idénticos"
                if mismos_retornos and mismas_metricas
                else (
                    ("retornos distintos; " if not mismos_retornos else "")
                    + ("métricas distintas" if not mismas_metricas else "")
                )
            )
            out.append(Verificacion(c.idx, pid, mismos_retornos and mismas_metricas, detalle))
    return out


def dias_con_barras(
    almacen: Almacen, registro: Registro, simbolo: str, dataset_id: str | None
) -> tuple[str, ...]:
    """Los días del bróker con al menos el 1 % de las barras del activo, antes del corte:
    tampoco el espacio de búsqueda puede salir del holdout."""
    ficha = fichas_ejemplo()[simbolo]
    ds = elegir_dataset(almacen, simbolo, dataset_id)
    tf_base = almacen.tf_base(ds, simbolo)
    ts = almacen.leer(ds.dataset_id, simbolo, tf_base).column("ts").to_numpy()
    ts = ts[ts < a_ns(asegurar_corte(registro, simbolo, tf_base, ts))]
    dia = Calendario(ficha.zona_sesion, ficha.cierre_diario).broker(ts) // DIA_NS
    cuenta = np.bincount((dia + 3) % 7, minlength=7)
    return tuple(d for k, d in enumerate(DIAS_SEMANA) if cuenta[k] >= 0.01 * len(ts))


def autopro_estrategia(
    estrategia: Path,
    simbolo: str,
    tf: str | None,
    *,
    almacen: Almacen,
    registro: Registro,
    exclusiones: set[str],
    config: ConfigOptimizacion | None = None,
    objetivo: Objetivo | None = None,
    motor: Config | None = None,
    semilla: int = 0,
    procesos: int = 1,
    dataset_id: str | None = None,
    comando: list[str] | None = None,
    progreso: Progreso | None = None,
) -> AutoPro:
    config = config or ConfigOptimizacion(metodo="autopro")
    if config.metodo != "autopro":
        config = config.model_copy(update={"metodo": "autopro"})
    objetivo = objetivo or Objetivo()
    motor = motor or Config()
    grafo = con_exclusiones(
        cargar_fichero(estrategia),
        exclusiones,
        dias_con_barras(almacen, registro, simbolo, dataset_id),
    )
    o = optimizar_estrategia(
        grafo,
        simbolo,
        tf,
        almacen=almacen,
        registro=registro,
        config=config,
        objetivo=objetivo,
        motor=motor,
        semilla=semilla,
        procesos=procesos,
        dataset_id=dataset_id,
        comando=comando,
        progreso=progreso,
    )
    v = verificar_reproducibilidad(
        o, almacen=almacen, registro=registro, motor=motor, objetivo=objetivo
    )
    return AutoPro(o, exclusiones, v)
