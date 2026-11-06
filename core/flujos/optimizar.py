"""Flujo de `forja optimizar` (§8, plan de la Fase 2 §2), reutilizable por la API.

- Solo se optimiza en el tramo de entrenamiento: el primer 75 % del tramo anterior al corte
  del holdout (capa 1). La prueba y el holdout no llegan al optimizador.
- Cada combinación evaluada queda en el registro como prueba de selección (suma a la N).
  Repetir la misma optimización no suma nada.
- Los retornos diarios de todas las variantes van en una sola matriz Parquet por ejecución
  (pregunta 9); cada prueba apunta a su columna (`retornos.parquet#<columna>`). El registro
  de las combinaciones lo hace `core/validate/contexto.py`, el mismo que usa la suite.
"""

import json
import shlex
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo, hash_ficha
from core.data.formato import ts_a_iso
from core.data.remuestreo import TF_NS
from core.engine.motor import Config
from core.flujos.backtest import (
    ErrorBacktest,
    a_ns,
    asegurar_corte,
    elegir_dataset,
    params_de,
    ref_conversion,
    serie_conversion,
)
from core.graph.esquema import Grafo
from core.graph.hash import hash_completo, hash_logica
from core.graph.migrar import cargar_fichero
from core.optimize.espacio import Espacio, Indice
from core.optimize.meseta import en_el_borde
from core.optimize.objetivo import Objetivo
from core.optimize.optimizador import (
    Candidato,
    ConfigOptimizacion,
    ResultadoOptimizacion,
)
from core.progreso import Progreso
from core.reportes.validacion import generar_optimizacion
from core.trials.manifiesto import Manifiesto, plataforma_actual
from core.trials.registro import Registro
from core.validate.contexto import Contexto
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
    grafo: Grafo | None = None  # el optimizado (con las exclusiones, en el Auto-Pro)
    simbolo: str = ""
    tf: str = ""


def optimizar_estrategia(
    estrategia: Path | Grafo,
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
    progreso: Progreso | None = None,
) -> Optimizacion:
    motor = motor or Config()
    base = base or Path.cwd()
    grafo = estrategia if isinstance(estrategia, Grafo) else cargar_fichero(estrategia)
    tf = tf or grafo.timeframe
    ficha = fichas_ejemplo().get(simbolo)
    if ficha is None:
        raise ErrorBacktest(f"no hay ficha de símbolo para {simbolo}")
    espacio = Espacio.desde_grafo(grafo)
    if not espacio.dims:
        raise ErrorBacktest("la estrategia no tiene parámetros optimizables")
    ds = elegir_dataset(almacen, simbolo, dataset_id)
    tf_base = almacen.tf_base(ds, simbolo)
    tabla = almacen.leer(ds.dataset_id, simbolo, tf_base)
    ts = tabla.column("ts").to_numpy()
    corte = asegurar_corte(registro, simbolo, tf_base, ts)
    part = Particion.calcular(int(ts[0]), a_ns(corte))
    if recortar(tabla, *part.is_, TF_NS[tf_base]).num_rows == 0:
        raise ErrorBacktest("no hay barras en el tramo de entrenamiento")
    avisos = [
        f"Holdout de {simbolo} desde {corte}: no se usa (ADR-0003).",
        f"Se optimiza solo en el entrenamiento, hasta {ts_a_iso(part.corte_is)}: la prueba "
        "y el holdout no se ven (§8).",
    ]
    conversion = serie_conversion(almacen, ficha)
    ctx = Contexto(
        grafo=grafo,
        tabla=recortar(tabla, part.desde, part.corte, TF_NS[tf_base]),
        simbolo=simbolo,
        ficha=ficha,
        tf_base=tf_base,
        tf=tf,
        registro=registro,
        raiz=almacen.raiz,
        corte_ns=part.corte,
        dataset_id=ds.dataset_id,
        motor=motor,
        objetivo=objetivo,
        semilla=semilla,
        procesos=procesos,
        conversion=conversion,
        progreso=progreso,
    )
    o = ctx.optimizar(*part.is_, "is", config)
    r, por_idx, carpeta = o.resultado, o.pruebas, o.carpeta
    if r.top and (borde := en_el_borde(espacio, r.top[0].idx)):
        avisos.append(aviso_borde(borde))
    desde = ts_a_iso(ctx.desde)
    hasta = ts_a_iso(part.corte_is)
    resumen = _resultados(r, por_idx, objetivo, desde, hasta, corte)
    (carpeta / "resultados.json").write_text(
        json.dumps(resumen, indent=2, ensure_ascii=False, default=_json) + "\n", encoding="utf-8"
    )
    plano = json.loads(json.dumps(resumen, default=_json))
    html = generar_optimizacion(plano, simbolo, tf)
    (carpeta / "reporte.html").write_text(html, encoding="utf-8")
    # La estrategia optimizada va con los resultados: con ella y el manifiesto se rehace todo.
    fichero = carpeta / "estrategia.json"
    fichero.write_text(grafo.model_dump_json(indent=2, exclude_none=True) + "\n", encoding="utf-8")
    origen = estrategia if isinstance(estrategia, Path) else fichero
    try:
        ruta_estrategia = origen.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        ruta_estrategia = str(origen.resolve())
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
        conversion=ref_conversion(conversion),
        ficha={
            "simbolo": simbolo,
            "vigente_desde": ficha.vigente_desde.isoformat(),
            "hash": hash_ficha(ficha),
        },
        costes=ctx.costes,
        params=params_de(grafo),
        semilla=semilla,
        comando=shlex.join(comando) if comando else f"forja optimizar {ruta_estrategia}",
    ).guardar(carpeta / "manifest.json")
    return Optimizacion(
        carpeta, r, por_idx, ctx.familia, desde, hasta, corte, avisos, grafo, simbolo, tf
    )


def aviso_borde(borde: list[str]) -> str:
    return (
        f"La mejor combinación está en el borde del rango de {', '.join(borde)}: conviene "
        "ampliarlo, porque no se sabe qué hay al otro lado (ADR-0026)."
    )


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
