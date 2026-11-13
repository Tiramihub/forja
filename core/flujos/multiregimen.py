"""Flujo de `forja multiregimen` (plan de la fase 7, §2; ADR-0045 y ADR-0051).

- Solo el tramo de entrenamiento, como el optimizador y GenomeLab.
- La cantera: las candidatas que se le den o, por defecto, las plantillas de la biblioteca que
  sirven (órdenes a mercado, sin IA congelada, sin Guardian).
- Registro: cada candidata es un backtest de su familia; cada combinación evaluada, una prueba de
  selección en la familia de la búsqueda. La búsqueda enlaza con cada candidata y el grafo elegido
  con la búsqueda (ADR-0051): al validarlo, su N cuenta todo lo probado.
- Sale una estrategia normal (`estrategia.json`) para la suite, la paridad y el holdout.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from core.canonico import sha256_canonico
from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo
from core.data.formato import ts_a_iso
from core.data.remuestreo import TF_NS
from core.engine.compilar import Cache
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
from core.graph.esquema import Grafo
from core.graph.hash import hash_familia, hash_logica
from core.metrics.metricas import calcular, resumen
from core.optimize.multiregimen import ConfigMultiRegimen, apta, disenar
from core.optimize.objetivo import Objetivo
from core.progreso import Progreso, avisar
from core.regime.clasificador import NOMBRE_ESTADO
from core.trials.registro import Prueba, Registro
from core.validate.particion import Particion, recortar


@dataclass
class ResultadoMultiRegimenFlujo:
    carpeta: Path
    datos: dict[str, Any]
    estrategia: Path | None
    avisos: list[str] = field(default_factory=list)


def cantera_biblioteca() -> dict[str, Grafo]:
    """Las plantillas de la biblioteca que sirven de candidatas."""
    from core.blueprint.plantillas import plantillas

    # Las de fondeo (fase 13) son de un activo, una sesión y una temporalidad: no son cantera.
    return {p.id: p.grafo for p in plantillas() if p.origen != "fondeo" and apta(p.grafo) is None}


def multiregimen(
    simbolo: str,
    tf: str,
    *,
    almacen: Almacen,
    registro: Registro,
    candidatas: dict[str, Grafo] | None = None,
    config: ConfigMultiRegimen | None = None,
    objetivo: Objetivo | None = None,
    motor: Config | None = None,
    dataset_id: str | None = None,
    progreso: Progreso | None = None,
) -> ResultadoMultiRegimenFlujo:
    cfg = config or ConfigMultiRegimen()
    objetivo = objetivo or Objetivo()
    motor = motor or Config()
    candidatas = candidatas or cantera_biblioteca()
    if not candidatas:
        raise ErrorBacktest("no hay candidatas")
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
    m = construir(entreno, tf_base, tf, ficha, conversion=conversion, dataset_id=ds.dataset_id)
    cache: Cache = {}
    desde, hasta = ts_a_iso(int(part.is_[0])), ts_a_iso(part.corte_is)
    costes = costes_de(ficha, motor).hash
    pruebas: list[Prueba] = []
    n_cand = [0]

    def prueba(
        g: Grafo, familia: str, tipo: Any, met: dict[str, Any], extra: dict[str, Any]
    ) -> None:
        pruebas.append(Prueba(
            hash_logica=hash_logica(g), hash_familia=familia, dataset_id=ds.dataset_id,
            simbolo=simbolo, timeframe=tf, tramo="is", desde=desde, hasta=hasta, tipo=tipo,
            params=params_de(g) | extra, costes_hash=costes, metricas=met,
            manifiesto_ruta="",
        ))  # fmt: skip

    def metricas(g: Grafo) -> tuple[Any, dict[str, Any], float]:
        r = ejecutar(g, m, motor, cache=cache)
        met = calcular(r.operaciones, r.equity, r.equity_ts, capital=motor.capital,
                       clase=ficha.clase, calendario=m.calendario, ts_base=m.base.ts,
                       dia_equity=m.barra.dia)  # fmt: skip
        return r.operaciones, _limpio(resumen(met)), objetivo.puntuar(met)

    def operaciones(g: Grafo) -> Any:
        n_cand[0] += 1
        avisar(progreso, "candidatas", min(n_cand[0], len(candidatas)), len(candidatas))
        ops, res, punt = metricas(g)
        prueba(g, hash_familia(g), "backtest", {"puntuacion": punt} | res, {})
        return ops

    def evaluar(g: Grafo) -> tuple[float, dict[str, Any]]:
        _, res, punt = metricas(g)
        return punt, res

    res = disenar(candidatas, operaciones, evaluar, tf, cfg,
                  id_=f"multiregimen-{simbolo.lower()}-{tf.lower()}",
                  nombre=f"Multi-régimen {simbolo} {tf}")  # fmt: skip
    # Las familias con que se registraron (la señal con la gestión común, en este tf): la N del
    # elegido tiene que llegar a esas pruebas (ADR-0051).
    familias = sorted(hash_familia(g) for g in res.puntuadas.values())
    busqueda = sha256_canonico({"multiregimen": familias, "simbolo": simbolo, "tf": tf})
    for c in res.combinaciones:
        prueba(c.grafo, busqueda, "multiregimen", {"puntuacion": c.puntuacion} | c.metricas,
               {"multiregimen.familia": hash_familia(c.grafo)})  # fmt: skip
    clave = {"simbolo": simbolo, "tf": tf, "dataset": ds.dataset_id, "config": cfg.model_dump(),
             "objetivo": objetivo.model_dump(),
             "candidatas": sorted(hash_logica(g) for g in candidatas.values())}  # fmt: skip
    carpeta, rel = _carpeta(almacen, "multiregimen", clave)
    for p in pruebas:
        p.manifiesto_ruta = (rel / "multiregimen.json").as_posix()
    registro.registrar_varias(pruebas)
    for g in res.puntuadas.values():
        registro.enlazar_familia(busqueda, hash_familia(g), f"multi-régimen {rel.name}")
    estrategia = None
    if res.mejor is not None:
        registro.enlazar_familia(
            hash_familia(res.mejor.grafo), busqueda, f"multi-régimen {rel.name}"
        )
        estrategia = carpeta / "estrategia.json"
        estrategia.write_text(
            res.mejor.grafo.model_dump_json(indent=2, exclude_none=True) + "\n", encoding="utf-8"
        )
    avisos = [
        f"Se probaron {len(candidatas)} candidatas y {len(res.combinaciones)} combinaciones: todo "
        "cuenta en la N del multi-régimen elegido (ADR-0051).",
        "Elegido dentro de muestra: hay que validarlo con la suite completa, que incluye los "
        "cambios de régimen; el holdout, una sola vez.",
    ]
    if res.descartadas:
        avisos.append(f"{len(res.descartadas)} candidatas no sirven de sub-estrategia.")
    if res.mejor is None:
        avisos.append("Ningún estado tiene una candidata con ventaja: no sale ninguna estrategia.")
    eleccion = res.mejor.eleccion if res.mejor else {}
    datos = {
        "simbolo": simbolo,
        "tf": tf,
        "dataset_id": ds.dataset_id,
        "tramo": {"desde": desde, "hasta": hasta, "corte_holdout": corte},
        "config": cfg.model_dump(),
        "objetivo": objetivo.model_dump(),
        "candidatas": sorted(candidatas),
        "descartadas": res.descartadas,
        "estados": [
            {
                "estado": e,
                "nombre": NOMBRE_ESTADO.get(e, e),
                "lados": {
                    lado: {
                        "opciones": res.opciones.get((e, lado), []),
                        "elegida": eleccion.get((e, lado)),
                        "puntuaciones": [
                            {"candidata": p.candidata, "n": p.n, "media_r": p.media_r, "sqn": p.sqn}
                            for p in sorted(res.puntuaciones, key=lambda p: -p.sqn)
                            if p.estado == e and p.lado == lado
                        ][:5],
                    }
                    for lado in ("largo", "corto")
                },
            }
            for e in NOMBRE_ESTADO
        ],
        "combinaciones": [
            {
                "eleccion": {f"{k[0]}/{k[1]}": v for k, v in c.eleccion.items()},
                "puntuacion": c.puntuacion,
                "metricas": c.metricas,
            }
            for c in res.combinaciones
        ],
        "mejor": None
        if res.mejor is None
        else {
            "puntuacion": res.mejor.puntuacion,
            "metricas": res.mejor.metricas,
            "nodos": len(res.mejor.grafo.nodos),
            "fichero": "estrategia.json",
        },
        "avisos": avisos,
        "nota": "Resultados sobre datos pasados.",
    }
    _escribir(carpeta, "multiregimen.json", _limpio(datos))
    return ResultadoMultiRegimenFlujo(carpeta, datos, estrategia, avisos)
