"""Flujo de `forja genoma` (plan de la fase 7, §1; ADR-0020 y ADR-0051), reutilizable por la API.

- Solo dentro de muestra: el tramo de entrenamiento (el primer 75 % de lo anterior al corte del
  holdout), como el optimizador. La prueba y el holdout no llegan a GenomeLab.
- Cada individuo evaluado es una prueba de selección en la familia de la **base** (la N de la
  base sube con cada uno). Cada ganador enlaza su familia con la de la base (ADR-0051): al
  validarlo, su N cuenta toda la búsqueda.
- Los ganadores salen como grafos para validar con la suite completa; el holdout, una vez.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo
from core.data.formato import ts_a_iso
from core.data.remuestreo import TF_NS
from core.engine.compilar import Cache, ErrorCompilacion
from core.engine.mercado import construir
from core.engine.motor import Config, ejecutar
from core.flujos.backtest import (
    ErrorBacktest,
    a_ns,
    asegurar_corte,
    costes_de,
    elegir_dataset,
    params_de,
    serie_conversion,
)
from core.flujos.quantlab import _carpeta, _escribir, _limpio
from core.genome import ConfigGenoma, Evaluado, Individuo, buscar
from core.graph.esquema import Grafo
from core.graph.hash import hash_familia, hash_logica
from core.graph.migrar import cargar
from core.metrics.metricas import calcular, resumen
from core.optimize.objetivo import Objetivo
from core.progreso import Progreso, avisar
from core.trials.registro import Prueba, Registro
from core.validate.particion import Particion, recortar


@dataclass
class ResultadoGenomaFlujo:
    carpeta: Path
    datos: dict[str, Any]
    pruebas: int
    ganadores: list[Path]
    avisos: list[str] = field(default_factory=list)


def _fila(ind: Individuo) -> dict[str, Any]:
    return {
        "hash_logica": ind.hash_logica,
        "hash_familia": ind.hash_familia,
        "generacion": ind.generacion,
        "origen": ind.origen,
        "nodos": ind.nodos,
        "puntuacion": ind.puntuacion,
        "aptitud": ind.aptitud,
        "metricas": ind.metricas,
    }


def genoma_estrategia(
    base: Grafo,
    simbolo: str,
    *,
    almacen: Almacen,
    registro: Registro,
    config: ConfigGenoma | None = None,
    objetivo: Objetivo | None = None,
    motor: Config | None = None,
    semilla: int = 0,
    dataset_id: str | None = None,
    progreso: Progreso | None = None,
) -> ResultadoGenomaFlujo:
    cfg = config or ConfigGenoma()
    objetivo = objetivo or Objetivo()
    motor = motor or Config()
    ficha = fichas_ejemplo().get(simbolo)
    if ficha is None:
        raise ErrorBacktest(f"no hay ficha de símbolo para {simbolo}")
    ds = elegir_dataset(almacen, simbolo, dataset_id)
    tf_base = almacen.tf_base(ds, simbolo)
    tabla = almacen.leer(ds.dataset_id, simbolo, tf_base)
    ts = tabla.column("ts").to_numpy()
    corte = asegurar_corte(registro, simbolo, tf_base, ts)
    part = Particion.calcular(int(ts[0]), a_ns(corte))
    entreno = recortar(tabla, *part.is_, TF_NS[tf_base])
    if entreno.num_rows == 0:
        raise ErrorBacktest("no hay barras en el tramo de entrenamiento")
    conversion = serie_conversion(almacen, ficha)
    m = construir(
        entreno, tf_base, base.timeframe, ficha, conversion=conversion, dataset_id=ds.dataset_id
    )
    cache: Cache = {}

    def evaluar(g: Grafo) -> Evaluado:
        try:
            r = ejecutar(g, m, motor, cache=cache)
        except ErrorCompilacion:
            return Evaluado(0.0, {"error": "no compila"})
        met = calcular(r.operaciones, r.equity, r.equity_ts, capital=motor.capital,
                       clase=ficha.clase, calendario=m.calendario, ts_base=m.base.ts,
                       dia_equity=m.barra.dia)  # fmt: skip
        return Evaluado(objetivo.puntuar(met), _limpio(resumen(met)))

    res = buscar(base, evaluar, cfg, semilla=semilla,
                 al_generar=lambda g, t: avisar(progreso, "genoma", g + 1, t + 1))  # fmt: skip

    familia_base = hash_familia(base)
    desde, hasta = ts_a_iso(int(part.is_[0])), ts_a_iso(part.corte_is)
    clave = {"base": hash_logica(base), "simbolo": simbolo, "dataset": ds.dataset_id,
             "config": cfg.model_dump(), "objetivo": objetivo.model_dump(),
             "semilla": semilla}  # fmt: skip
    carpeta, rel = _carpeta(almacen, "genoma", clave)
    costes = costes_de(ficha, motor).hash
    registro.registrar_varias(
        [
            Prueba(
                hash_logica=ind.hash_logica,
                hash_familia=familia_base,
                dataset_id=ds.dataset_id,
                simbolo=simbolo,
                timeframe=base.timeframe,
                tramo="is",
                desde=desde,
                hasta=hasta,
                tipo="genoma",
                params=params_de(cargar(ind.datos))
                | {"genoma.generacion": ind.generacion, "genoma.familia": ind.hash_familia},
                costes_hash=costes,
                semilla=semilla,
                metricas={"puntuacion": ind.puntuacion, "aptitud": ind.aptitud},
                manifiesto_ruta=(rel / "genoma.json").as_posix(),
            )
            for ind in res.individuos
        ]
    )
    (carpeta / "base.json").write_text(
        base.model_dump_json(indent=2, exclude_none=True) + "\n", encoding="utf-8"
    )
    ganadores = []
    for k, ind in enumerate(res.top, start=1):
        registro.enlazar_familia(ind.hash_familia, familia_base, f"GenomeLab {rel.name}")
        g = cargar(ind.datos)
        g = g.model_copy(update={"id": f"{base.id}-gen{k}"[:64],
                                 "nombre": f"{base.nombre} · GenomeLab {k}"})  # fmt: skip
        ruta = carpeta / f"ganador_{k}.json"
        ruta.write_text(g.model_dump_json(indent=2, exclude_none=True) + "\n", encoding="utf-8")
        ganadores.append(ruta)
    n = len(res.individuos)
    avisos = [
        f"Se probaron {n} individuos: todos cuentan en la N de la familia de la base, y cada "
        "ganador la hereda (ADR-0051). Más pruebas endurecen el Deflated Sharpe.",
        "Los ganadores se eligieron dentro de muestra: hay que validarlos con la suite completa "
        "antes de nada; el holdout, una sola vez.",
    ]
    datos = {
        "base": _fila(res.base),
        "simbolo": simbolo,
        "tf": base.timeframe,
        "dataset_id": ds.dataset_id,
        "tramo": {"desde": desde, "hasta": hasta, "corte_holdout": corte},
        "config": cfg.model_dump(),
        "objetivo": objetivo.model_dump(),
        "semilla": semilla,
        "evaluados": n,
        "descartados": res.descartados,
        "historia": res.historia,
        "top": [_fila(i) | {"fichero": f"ganador_{k}.json"} for k, i in enumerate(res.top, 1)],
        "individuos": [_fila(i) for i in res.individuos],
        "avisos": avisos,
        "nota": "Resultados sobre datos pasados.",
    }
    _escribir(carpeta, "genoma.json", _limpio(datos))
    return ResultadoGenomaFlujo(carpeta, datos, n, ganadores, avisos)
