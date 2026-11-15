"""Lo que la suite sabe de un activo: sus datos **hasta el corte del holdout** y cómo
optimizar y ejecutar la estrategia sobre un tramo, registrando cada prueba.

El holdout nunca llega aquí: si la tabla trae una barra que termina después del corte, el
contexto no se crea (ADR-0003). El examen final (capa 9) va por otro camino.
"""

from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

import core
from core.canonico import sha256_canonico
from core.data.ficha import FichaSimbolo, hash_ficha
from core.data.formato import ts_a_iso
from core.data.remuestreo import TF_NS
from core.engine.compilar import Cache
from core.engine.mercado import Mercado, SerieConversion, construir
from core.engine.motor import Config, Resultado, ejecutar
from core.flujos.backtest import costes_de, params_cuenta, params_de
from core.graph.esquema import Grafo
from core.graph.hash import hash_familia, hash_logica
from core.metrics.metricas import retornos_diarios
from core.optimize.espacio import Espacio, Indice
from core.optimize.evaluador import EvaluadorBacktest, Tarea
from core.optimize.objetivo import Objetivo
from core.optimize.optimizador import ConfigOptimizacion, ResultadoOptimizacion, optimizar
from core.progreso import Progreso, avisar
from core.trials.registro import Prueba, Registro, TipoPrueba
from core.validate.particion import Particion, recortar
from core.validate.tramos import Ejecucion, MetricasTramo, metricas_tramo

# Un mercado sobre M1 ocupa cientos de MB, y el walk-forward y Monte Carlo piden uno por periodo.
# Rehacer uno expulsado da lo mismo: el límite solo cambia el tiempo.
MAX_MERCADOS = 4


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
    # La conversión a la divisa de la cuenta, si la ficha no gana en ella (GDAXI: EUR).
    conversion: SerieConversion | None = None
    # Avance de las optimizaciones (combinaciones evaluadas); no cambia ningún resultado.
    progreso: Progreso | None = None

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
        self.particion = Particion.calcular(self.desde, self.corte_ns)
        self._mercados: OrderedDict[tuple[int, int], tuple[Mercado, Cache]] = OrderedDict()

    def recorte(self, desde: int, hasta: int) -> pa.Table:
        return recortar(self.tabla, desde, hasta, self.paso)

    def grafo_de(self, idx: Indice | None) -> Grafo:
        return self.grafo if idx is None else self.espacio.aplicar(self.grafo, idx)

    def ejecutar(self, idx: Indice | None, desde: int, hasta: int) -> Ejecucion:
        """La estrategia (con la combinación `idx`, o la del grafo) sobre [desde, hasta)."""
        return self.ejecutar_grafo(self.grafo_de(idx), desde, hasta)

    def ejecutar_grafo(
        self,
        grafo: Grafo,
        desde: int,
        hasta: int,
        *,
        motor: Config | None = None,
        tabla: pa.Table | None = None,
    ) -> Ejecucion:
        """Cualquier variante del grafo, con otra configuración del motor (estrés) u otros
        precios (`tabla`, ya cortada: el ruido del Monte Carlo). Con los precios propios, el
        mercado y los indicadores se reutilizan entre ejecuciones del mismo periodo."""
        return self.ejecucion(*self.ejecutar_motor(grafo, desde, hasta, motor=motor, tabla=tabla))

    def ejecucion(self, m: Mercado, r: Resultado) -> Ejecucion:
        cal, capital = m.calendario, r.config.capital
        dias, rd = retornos_diarios(r.equity, r.equity_ts, cal, capital, m.barra.dia)
        return Ejecucion(r.operaciones, dias, rd, self.ficha.clase, m.calendario, r.descartes)

    def ejecutar_motor(
        self,
        grafo: Grafo,
        desde: int,
        hasta: int,
        *,
        motor: Config | None = None,
        tabla: pa.Table | None = None,
    ) -> tuple[Mercado, Resultado]:
        """Como `ejecutar_grafo`, pero con el mercado y el resultado del motor (su plan)."""
        if tabla is None:
            clave = (desde, hasta)
            if clave not in self._mercados:
                m = construir(
                    self.recorte(desde, hasta),
                    self.tf_base,
                    self.tf,
                    self.ficha,
                    conversion=self.conversion,
                )
                self._mercados[clave] = (m, {})
                while len(self._mercados) > MAX_MERCADOS:
                    self._mercados.popitem(last=False)
            self._mercados.move_to_end(clave)
            m, cache = self._mercados[clave]
        else:
            m = construir(tabla, self.tf_base, self.tf, self.ficha, conversion=self.conversion)
            cache = {}
        return m, ejecutar(grafo, m, motor or self.motor, cache=cache)

    def tramos(self, ej: Ejecucion) -> tuple[MetricasTramo, MetricasTramo, MetricasTramo]:
        """Entrenamiento, prueba y los dos juntos (nunca el holdout)."""
        p = self.particion
        return (
            metricas_tramo(ej, p.desde, p.corte_is),
            metricas_tramo(ej, p.corte_is, p.corte),
            metricas_tramo(ej, p.desde, p.corte),
        )

    def prueba(
        self,
        grafo: Grafo,
        tipo: TipoPrueba,
        total: MetricasTramo | None,
        *,
        metricas: dict[str, Any] | None = None,
        motor: Config | None = None,
        desde: int | None = None,
        extra: dict[str, Any] | None = None,
        semilla: int | None = None,
        seleccion: bool | None = None,
    ) -> Prueba:
        """Una prueba de robustez (o un backtest sin selección) sobre el tramo anterior al
        corte, lista para registrar. Sus métricas son las de `total` o, si no hay una
        ejecución de la estrategia detrás (una referencia simulada), las de `metricas`."""
        cfg = motor or self.motor
        if total is not None:
            metricas = {
                "n": total.operaciones,
                "neto": total.neto,
                "pf": total.pf,
                "sharpe": total.sharpe,
                "max_dd_pct": total.max_dd_pct,
            }
        return Prueba(
            hash_logica=hash_logica(grafo),
            hash_familia=hash_familia(grafo),
            dataset_id=self.dataset_id,
            simbolo=self.simbolo,
            timeframe=self.tf,
            tramo="completo",
            desde=ts_a_iso(self.desde if desde is None else desde),
            hasta=ts_a_iso(self.corte_ns),
            tipo=tipo,
            cuenta_seleccion=seleccion,
            params=params_de(grafo) | params_cuenta(cfg) | (extra or {}),
            costes_hash=costes_de(self.ficha, cfg).hash,
            semilla=cfg.semilla if semilla is None else semilla,
            metricas=metricas,
            manifiesto_ruta=self.manifiesto_ruta or "resultados/validacion/manifest.json",
        )

    def medir(
        self, idxs: list[Indice], desde: int, hasta: int, tramo: str
    ) -> dict[Indice, dict[str, Any]]:
        """Mide combinaciones en [desde, hasta) sin elegir entre ellas: se registran como
        backtests que no suman a la N (el cementerio del sobreajuste del reporte)."""
        tabla = self.recorte(desde, hasta)
        tarea = Tarea(
            self.grafo,
            tabla,
            self.tf_base,
            self.tf,
            self.ficha,
            self.motor,
            self.objetivo,
            self.conversion,
        )
        with EvaluadorBacktest(tarea, self.procesos) as ev:
            evaluados = ev(idxs)
        desde_iso, hasta_iso = ts_a_iso(int(tabla.column("ts")[0].as_py())), ts_a_iso(hasta)
        pruebas = []
        for idx, e in zip(idxs, evaluados, strict=True):
            g = self.espacio.aplicar(self.grafo, idx)
            pruebas.append(
                Prueba(
                    hash_logica=hash_logica(g),
                    hash_familia=self.familia,
                    dataset_id=self.dataset_id,
                    simbolo=self.simbolo,
                    timeframe=self.tf,
                    tramo=tramo,
                    desde=desde_iso,
                    hasta=hasta_iso,
                    tipo="backtest",
                    cuenta_seleccion=False,
                    params=params_de(g) | params_cuenta(self.motor),
                    costes_hash=self.costes.hash,
                    semilla=self.motor.semilla,
                    metricas=e.metricas,
                    manifiesto_ruta=self.manifiesto_ruta or "resultados/validacion/manifest.json",
                )
            )
        self.registro.registrar_varias(pruebas)
        return {idx: e.metricas for idx, e in zip(idxs, evaluados, strict=True)}

    def optimizar(
        self, desde: int, hasta: int, tramo: str, config: ConfigOptimizacion
    ) -> OptimizacionTramo:
        """Optimiza en [desde, hasta) y anota cada combinación como prueba de selección."""
        tabla = self.recorte(desde, hasta)
        tarea = Tarea(
            self.grafo,
            tabla,
            self.tf_base,
            self.tf,
            self.ficha,
            self.motor,
            self.objetivo,
            self.conversion,
        )
        hechas = 0

        def al_evaluar(n: int) -> None:
            nonlocal hechas
            hechas += n
            # El total es el presupuesto; la vecindad de los finalistas viene después y lo pasa.
            avisar(self.progreso, f"optimizacion {tramo}", hechas, max(hechas, config.presupuesto))

        aviso = al_evaluar if self.progreso is not None else None
        with EvaluadorBacktest(tarea, self.procesos, al_evaluar=aviso) as ev:
            r = optimizar(self.espacio, ev, config, self.semilla)
            dias = ev.dias()
        desde_iso, hasta_iso = ts_a_iso(int(tabla.column("ts")[0].as_py())), ts_a_iso(hasta)
        clave = sha256_canonico(
            {
                "hash_logica": hash_logica(self.grafo),  # la estrategia, no su familia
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
                # Cada prueba es una columna con la versión del motor en su nombre: otra versión
                # no puede reescribir este fichero y dejar a las pruebas de antes sin columna.
                "motor_version": core.MOTOR_VERSION,
                "ficha": hash_ficha(self.ficha),
                "cuenta": params_cuenta(self.motor),
            }
            | ({"conversion": self.conversion.dataset_id} if self.conversion else {})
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
                params=params_de(g) | params_cuenta(self.motor),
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
