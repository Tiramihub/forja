"""Lo que la suite sabe de un activo: sus datos **hasta el corte del holdout** y cómo
optimizar y ejecutar la estrategia sobre un tramo, registrando cada prueba.

El holdout nunca llega aquí: si la tabla trae una barra que termina después del corte, el
contexto no se crea (ADR-0003). El examen final (capa 9) va por otro camino.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from core.canonico import sha256_canonico
from core.data.ficha import FichaSimbolo
from core.data.formato import ts_a_iso
from core.data.remuestreo import TF_NS
from core.engine.mercado import construir
from core.engine.motor import Config, ejecutar
from core.flujos.backtest import costes_de, params_de
from core.graph.esquema import Grafo
from core.graph.hash import hash_familia, hash_logica
from core.metrics.metricas import retornos_diarios
from core.optimize.espacio import Espacio, Indice
from core.optimize.evaluador import EvaluadorBacktest, Tarea
from core.optimize.objetivo import Objetivo
from core.optimize.optimizador import ConfigOptimizacion, ResultadoOptimizacion, optimizar
from core.trials.registro import Prueba, Registro
from core.validate.particion import recortar
from core.validate.tramos import Ejecucion


@dataclass
class OptimizacionTramo:
    resultado: ResultadoOptimizacion
    pruebas: dict[Indice, int]
    carpeta: Path  # donde quedó la matriz de retornos

    def elegida(self) -> Indice:
        """El centro de la mejor meseta: la primera del Top 5 diverso."""
        return self.resultado.top[0].idx


@dataclass
class Contexto:
    grafo: Grafo
    tabla: Any  # pa.Table de la serie base, hasta el corte
    simbolo: str
    ficha: FichaSimbolo
    tf_base: str
    tf: str
    registro: Registro
    raiz: Path  # las rutas del registro son relativas a esta carpeta (la del almacén)
    corte_ns: int
    dataset_id: str = "sintetico"
    motor: Config = field(default_factory=Config)
    objetivo: Objetivo = field(default_factory=Objetivo)
    semilla: int = 0
    procesos: int = 1
    # El manifiesto al que apuntan las pruebas; si no se da, el de cada optimización.
    manifiesto_ruta: str | None = None

    def __post_init__(self) -> None:
        self.paso = TF_NS[self.tf_base]
        ts = self.tabla.column("ts").to_numpy()
        if len(ts) == 0:
            raise ValueError("no hay barras antes del corte del holdout")
        if int(ts[-1]) + self.paso > self.corte_ns:
            raise ValueError(
                "la tabla trae barras del holdout: la suite solo ve lo anterior al corte (ADR-0003)"
            )
        self.desde = int(ts[0])
        self.fin = int(ts[-1]) + self.paso
        self.espacio = Espacio.desde_grafo(self.grafo)
        self.costes = costes_de(self.ficha, self.motor)
        self.familia = hash_familia(self.grafo)

    def recorte(self, desde: int, hasta: int) -> pa.Table:
        return recortar(self.tabla, desde, hasta, self.paso)

    def grafo_de(self, idx: Indice | None) -> Grafo:
        return self.grafo if idx is None else self.espacio.aplicar(self.grafo, idx)

    def ejecutar(self, idx: Indice | None, desde: int, hasta: int) -> Ejecucion:
        """La estrategia (con la combinación `idx`, o la del grafo) sobre [desde, hasta)."""
        m = construir(self.recorte(desde, hasta), self.tf_base, self.tf, self.ficha)
        r = ejecutar(self.grafo_de(idx), m, self.motor)
        dias, rd = retornos_diarios(
            r.equity, r.equity_ts, m.calendario, self.motor.capital, m.barra.dia
        )
        return Ejecucion(r.operaciones, dias, rd, self.ficha.clase, m.calendario)

    def optimizar(
        self, desde: int, hasta: int, tramo: str, config: ConfigOptimizacion
    ) -> OptimizacionTramo:
        """Optimiza en [desde, hasta) y anota cada combinación como prueba de selección."""
        tabla = self.recorte(desde, hasta)
        tarea = Tarea(
            self.grafo, tabla, self.tf_base, self.tf, self.ficha, self.motor, self.objetivo
        )
        with EvaluadorBacktest(tarea, self.procesos) as ev:
            r = optimizar(self.espacio, ev, config, self.semilla)
            dias = ev.dias()
        desde_iso, hasta_iso = ts_a_iso(int(tabla.column("ts")[0].as_py())), ts_a_iso(hasta)
        clave = sha256_canonico(
            {
                "hash_familia": self.familia,
                "dataset_id": self.dataset_id,
                "simbolo": self.simbolo,
                "tf": self.tf,
                "tramo": tramo,
                "desde": desde_iso,
                "hasta": hasta_iso,
                "config": config.model_dump(),
                "objetivo": self.objetivo.model_dump(),
                "costes": self.costes.hash,
                "semilla": self.semilla,
                "motor_semilla": self.motor.semilla,
            }
        )
        carpeta_rel = Path("resultados") / f"opt-{clave[:16]}"
        carpeta = self.raiz / carpeta_rel
        carpeta.mkdir(parents=True, exist_ok=True)
        ruta_retornos = (carpeta_rel / "retornos.parquet").as_posix()

        pruebas: list[Prueba] = []
        columnas: dict[str, np.ndarray] = {}
        for idx, evaluado in r.evaluados.items():
            g = self.espacio.aplicar(self.grafo, idx)
            p = Prueba(
                hash_logica=hash_logica(g),
                hash_familia=self.familia,
                dataset_id=self.dataset_id,
                simbolo=self.simbolo,
                timeframe=self.tf,
                tramo=tramo,
                desde=desde_iso,
                hasta=hasta_iso,
                tipo="optimizacion",
                params=params_de(g),
                costes_hash=self.costes.hash,
                semilla=self.motor.semilla,
                metricas=evaluado.metricas | {"puntuacion": evaluado.puntuacion},
                retornos_ruta="pendiente",
                manifiesto_ruta=self.manifiesto_ruta or (carpeta_rel / "manifest.json").as_posix(),
            )
            col = p.clave()[:16]
            columnas[col] = np.asarray(evaluado.retornos)
            pruebas.append(p.model_copy(update={"retornos_ruta": f"{ruta_retornos}#{col}"}))
        ids = self.registro.registrar_varias(pruebas)
        pq.write_table(
            pa.table({"dia": pa.array(dias, pa.int64()), **columnas}),
            carpeta / "retornos.parquet",
            compression="zstd",
        )
        return OptimizacionTramo(r, dict(zip(r.evaluados, ids, strict=True)), carpeta)
