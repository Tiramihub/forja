"""Flujo de `forja proyeccion` (plan de la fase 8, §5): la proyección de Pattern Scalp medida sobre
los datos de un activo hasta el corte del holdout, anotada en el registro como un estudio más del
Quant Lab."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from core.data.almacen import Almacen
from core.data.formato import ts_a_iso
from core.engine.motor import Config
from core.flujos.backtest import costes_de
from core.flujos.quantlab import _carpeta, _escribir, mercado_hasta_corte
from core.graph.esquema import Grafo
from core.graph.hash import hash_familia, hash_logica
from core.graph.migrar import cargar
from core.quantlab.proyeccion import medir
from core.trials.registro import Prueba, Registro

PARAMS = ("patron", "vecinos", "horizonte", "memoria", "peso_markov")


@dataclass
class ResultadoProyeccion:
    carpeta: Path
    datos: dict[str, Any]
    avisos: list[str] = field(default_factory=list)


def grafo_de(params: dict[str, Any], tf: str) -> Grafo:
    """El grafo que se mide (Pattern Scalp como señal propia): da la identidad de la prueba."""
    ps = {k: {"valor": v} for k, v in params.items()}
    return cargar({
        "schema_version": "1.1", "id": "proyeccion-pattern-scalp", "timeframe": tf,
        "nombre": "Proyección de Pattern Scalp",
        "nodos": [
            {"id": "ps", "tipo": "ia.pattern_scalp", "entradas": {"serie": "precio.close"},
             "params": ps},
            {"id": "compra", "tipo": "orden.mercado", "entradas": {"senal": "ps.senal_largo"}},
            {"id": "riesgo", "tipo": "riesgo.lote_fijo", "entradas": {"orden": "compra"}},
            {"id": "stop", "tipo": "salida.stop_atr", "entradas": {"orden": "compra"},
             "params": {"multiplo": {"valor": 2.0}}},
        ],
    })  # fmt: skip


def proyeccion(
    simbolo: str,
    tf: str,
    *,
    almacen: Almacen,
    registro: Registro,
    params: dict[str, Any] | None = None,
    dataset_id: str | None = None,
) -> ResultadoProyeccion:
    p = {"patron": 20, "vecinos": 30, "horizonte": 5, "memoria": 2000, "peso_markov": 0.5}
    p |= {k: v for k, v in (params or {}).items() if k in PARAMS and v is not None}
    m, ficha, ds, corte, avisos = mercado_hasta_corte(simbolo, tf, almacen, registro, dataset_id)
    medida = medir(m.barra.c, patron=int(p["patron"]), vecinos=int(p["vecinos"]),
                   horizonte=int(p["horizonte"]), memoria=int(p["memoria"]),
                   peso_markov=float(p["peso_markov"]))  # fmt: skip
    g = grafo_de(p, tf)
    clave = {"simbolo": simbolo, "tf": tf, "dataset": ds, "params": p}
    carpeta, rel = _carpeta(almacen, "proyeccion", clave)
    desde, hasta = ts_a_iso(int(m.barra.ts[0])), ts_a_iso(int(m.barra.ts[-1]))
    registro.registrar(Prueba(
        hash_logica=hash_logica(g), hash_familia=hash_familia(g), dataset_id=ds, simbolo=simbolo,
        timeframe=tf, tramo="completo", desde=desde, hasta=hasta, tipo="quantlab",
        params={f"proyeccion.{k}": v for k, v in p.items()},
        costes_hash=costes_de(ficha, Config()).hash, semilla=0,
        metricas={"acierto": medida.acierto, "p": medida.p, "brier": medida.brier,
                  "mejora_al_azar": medida.mejora_al_azar},
        manifiesto_ruta=(rel / "proyeccion.json").as_posix(),
    ))  # fmt: skip
    datos = {
        "simbolo": simbolo, "tf": tf, "dataset_id": ds, "desde": desde, "hasta": hasta,
        "corte_holdout": corte, "params": p, "medida": medida.a_dict(), "avisos": avisos,
        "nota": "Resultados sobre datos pasados. La proyección es una referencia, no una "
                "predicción.",
    }  # fmt: skip
    _escribir(carpeta, "proyeccion.json", datos)
    return ResultadoProyeccion(carpeta, datos, avisos)
