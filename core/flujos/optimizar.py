"""Flujo de `forja optimizar` (§8, plan de la Fase 2 §2), reutilizable por la API.

- Solo se optimiza en el tramo de entrenamiento: el primer 75 % del tramo anterior al corte
  del holdout (capa 1). La prueba y el holdout no llegan al optimizador.
- Cada combinación evaluada queda en el registro como prueba de selección (suma a la N).
  Repetir la misma optimización no suma nada.
- Los retornos diarios de todas las variantes van en una sola matriz Parquet por ejecución
  (pregunta 9); cada prueba apunta a su columna (`retornos.parquet#<columna>`).
"""

import json
import shlex
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from core.canonico import sha256_canonico
from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo, hash_ficha
from core.data.formato import ts_a_iso
from core.data.remuestreo import TF_NS
from core.engine.motor import Config
from core.flujos.backtest import (
    ErrorBacktest,
    a_ns,
    asegurar_corte,
    costes_de,
    elegir_dataset,
    params_de,
)
from core.graph.hash import hash_completo, hash_familia, hash_logica
from core.graph.migrar import cargar_fichero
from core.optimize.espacio import Espacio, Indice
from core.optimize.evaluador import EvaluadorBacktest, Tarea
from core.optimize.objetivo import Objetivo
from core.optimize.optimizador import (
    Candidato,
    ConfigOptimizacion,
    ResultadoOptimizacion,
    optimizar,
)
from core.trials.manifiesto import Manifiesto, plataforma_actual
from core.trials.registro import Prueba, Registro
from core.validate.particion import Particion, recortar


@dataclass
class Optimizacion:
    carpeta: Path
    resultado: ResultadoOptimizacion
    pruebas: dict[Indice, int]
    hash_familia: str
    desde: str
    hasta: str
    corte_holdout: str
    avisos: list[str] = field(default_factory=list)


def optimizar_estrategia(
    estrategia: Path,
    simbolo: str,
    tf: str | None,
    *,
    almacen: Almacen,
    registro: Registro,
    config: ConfigOptimizacion,
    objetivo: Objetivo,
    motor: Config | None = None,
    semilla: int = 0,
    procesos: int = 1,
    dataset_id: str | None = None,
    base: Path | None = None,
    comando: list[str] | None = None,
) -> Optimizacion:
    motor = motor or Config()
    base = base or Path.cwd()
    grafo = cargar_fichero(estrategia)
    tf = tf or grafo.timeframe
    ficha = fichas_ejemplo().get(simbolo)
    if ficha is None:
        raise ErrorBacktest(f"no hay ficha de símbolo para {simbolo}")
    espacio = Espacio.desde_grafo(grafo)
    if not espacio.dims:
        raise ErrorBacktest("la estrategia no tiene parámetros optimizables")
    ds = elegir_dataset(almacen, simbolo, dataset_id)
    tf_base = ds.timeframes[0]
    tabla = almacen.leer(ds.dataset_id, simbolo, tf_base)
    ts = tabla.column("ts").to_numpy()
    corte = asegurar_corte(registro, simbolo, tf_base, ts)
    part = Particion.calcular(int(ts[0]), a_ns(corte))
    entrenamiento = recortar(tabla, *part.is_, TF_NS[tf_base])
    if entrenamiento.num_rows == 0:
        raise ErrorBacktest("no hay barras en el tramo de entrenamiento")
    avisos = [
        f"Holdout de {simbolo} desde {corte}: no se usa (ADR-0003).",
        f"Se optimiza solo en el entrenamiento, hasta {ts_a_iso(part.corte_is)}: la prueba "
        "y el holdout no se ven (§8).",
    ]
    desde = ts_a_iso(int(entrenamiento.column("ts")[0].as_py()))
    hasta = ts_a_iso(part.corte_is)

    tarea = Tarea(grafo, entrenamiento, tf_base, tf, ficha, motor, objetivo)
    with EvaluadorBacktest(tarea, procesos) as ev:
        r = optimizar(espacio, ev, config, semilla)
        dias = ev.dias()

    costes = costes_de(ficha, motor)
    familia = hash_familia(grafo)
    ejecucion = sha256_canonico(
        {
            "hash_familia": familia,
            "dataset_id": ds.dataset_id,
            "simbolo": simbolo,
            "tf": tf,
            "desde": desde,
            "hasta": hasta,
            "config": config.model_dump(),
            "objetivo": objetivo.model_dump(),
            "costes": costes.hash,
            "semilla": semilla,
            "motor_semilla": motor.semilla,
        }
    )
    carpeta_rel = Path("resultados") / f"opt-{ejecucion[:16]}"
    carpeta = almacen.raiz / carpeta_rel
    carpeta.mkdir(parents=True, exist_ok=True)

    pruebas: list[Prueba] = []
    columnas: dict[str, np.ndarray] = {}
    for idx, evaluado in r.evaluados.items():
        g = espacio.aplicar(grafo, idx)
        p = Prueba(
            hash_logica=hash_logica(g),
            hash_familia=familia,
            dataset_id=ds.dataset_id,
            simbolo=simbolo,
            timeframe=tf,
            tramo="is",
            desde=desde,
            hasta=hasta,
            tipo="optimizacion",
            params=params_de(g),
            costes_hash=costes.hash,
            semilla=motor.semilla,
            metricas=evaluado.metricas | {"puntuacion": evaluado.puntuacion},
            retornos_ruta="pendiente",
            manifiesto_ruta=(carpeta_rel / "manifest.json").as_posix(),
        )
        col = p.clave()[:16]
        columnas[col] = np.asarray(evaluado.retornos)
        pruebas.append(
            p.model_copy(
                update={"retornos_ruta": f"{(carpeta_rel / 'retornos.parquet').as_posix()}#{col}"}
            )
        )
    ids = registro.registrar_varias(pruebas)
    por_idx = dict(zip(r.evaluados, ids, strict=True))

    pq.write_table(
        pa.table({"dia": pa.array(dias, pa.int64()), **columnas}),
        carpeta / "retornos.parquet",
        compression="zstd",
    )
    resumen = _resultados(r, por_idx, objetivo, desde, hasta, corte)
    (carpeta / "resultados.json").write_text(
        json.dumps(resumen, indent=2, ensure_ascii=False, default=_json) + "\n", encoding="utf-8"
    )
    try:
        ruta_estrategia = estrategia.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        ruta_estrategia = str(estrategia.resolve())
    Manifiesto(
        plataforma=plataforma_actual(),
        estrategia={
            "hash_logica": hash_logica(grafo),
            "hash_completo": hash_completo(grafo),
            "ruta": ruta_estrategia,
        },
        dataset={
            "dataset_id": ds.dataset_id,
            "simbolo": simbolo,
            "timeframe": tf_base,
            "desde": desde,
            "hasta": hasta,
        },
        ficha={
            "simbolo": simbolo,
            "vigente_desde": ficha.vigente_desde.isoformat(),
            "hash": hash_ficha(ficha),
        },
        costes=costes,
        params=params_de(grafo),
        semilla=semilla,
        comando=shlex.join(comando) if comando else f"forja optimizar {ruta_estrategia}",
    ).guardar(carpeta / "manifest.json")
    return Optimizacion(carpeta, r, por_idx, familia, desde, hasta, corte, avisos)


def _candidato(c: Candidato, ids: dict[Indice, int], r: ResultadoOptimizacion) -> dict[str, Any]:
    m = c.meseta
    return {
        "valores": c.valores,
        "prueba_id": ids[c.idx],
        "puntuacion": c.puntuacion,
        "meseta": {
            "clase": m.clase,
            "mediana": m.mediana,
            "p10": m.p10,
            "pct_rentables": m.pct_rentables,
            "vecinos": m.vecinos,
        },
        "metricas": r.evaluados[c.idx].metricas,
    }


def mapas(r: ResultadoOptimizacion) -> list[dict[str, Any]]:
    """Mapa de calor de cada par de parámetros numéricos: la mejor puntuación con ese par de
    valores (sobre el resto de parámetros), o None si no se evaluó."""
    e = r.espacio
    out = []
    num = [k for k, d in enumerate(e.dims) if d.numerica]
    for a_i, a in enumerate(num):
        for b in num[a_i + 1 :]:
            z = np.full((len(e.dims[a].valores), len(e.dims[b].valores)), -np.inf)
            for idx, ev in r.evaluados.items():
                z[idx[a], idx[b]] = max(z[idx[a], idx[b]], ev.puntuacion)
            out.append(
                {
                    "x": e.dims[a].clave,
                    "y": e.dims[b].clave,
                    "valores_x": list(e.dims[a].valores),
                    "valores_y": list(e.dims[b].valores),
                    "z": [[None if not np.isfinite(v) else float(v) for v in fila] for fila in z],
                }
            )
    return out


def _resultados(
    r: ResultadoOptimizacion,
    ids: dict[Indice, int],
    objetivo: Objetivo,
    desde: str,
    hasta: str,
    corte: str,
) -> dict[str, Any]:
    return {
        "tramo": {"desde": desde, "hasta": hasta, "corte_holdout": corte},
        "config": r.config.model_dump(),
        "objetivo": objetivo.model_dump(),
        "espacio": [{"clave": d.clave, "valores": list(d.valores)} for d in r.espacio.dims],
        "evaluadas_busqueda": r.evaluadas_busqueda,
        "evaluadas": r.evaluadas,
        "top": [_candidato(c, ids, r) for c in r.top],
        "candidatos": [_candidato(c, ids, r) for c in r.candidatos],
        "mapas": mapas(r),
        "aviso": "Optimización sobre datos pasados: no promete rentabilidad. Cada combinación "
        "probada suma al número de pruebas que corrige el veredicto.",
    }


def _json(v: Any) -> Any:
    if isinstance(v, np.generic):
        return v.item()
    raise TypeError(type(v))
