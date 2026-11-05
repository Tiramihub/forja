"""Flujo de `forja estres` (Vision Lab, ADR-0016), reutilizable por la API.

Lee la serie del almacén, genera los caminos solo con el tramo anterior al corte y pasa el
EA por ellos. Con `disenar`, antes optimiza sobre los caminos: lo elegido se guarda en
`estrategia.json`, y el comando recuerda que tiene que pasar `forja validar` con datos
reales.

Deja en `resultados/estres-<clave>/`:
- `estres.json`;
- `reporte.html`;
- `manifest.json`;
- con `disenar`, `estrategia.json` y `diseno.json`.
"""

import json
import shlex
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from core.canonico import sha256_canonico
from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo, hash_ficha
from core.data.formato import ts_a_iso
from core.engine.motor import Config
from core.flujos.backtest import (
    ErrorBacktest,
    costes_de,
    elegir_dataset,
    params_de,
    ref_conversion,
    serie_conversion,
)
from core.graph.hash import hash_completo, hash_logica
from core.graph.migrar import cargar_fichero
from core.optimize.objetivo import Objetivo
from core.optimize.optimizador import ConfigOptimizacion, ResultadoOptimizacion
from core.reportes.validacion import generar_estres
from core.trials.manifiesto import Manifiesto, plataforma_actual
from core.trials.registro import Registro
from core.validate.sensibilidad import con_valores
from core.validate.vision import AVISO, ConfigVision, ResultadoEstres, disenar, estres


@dataclass
class Estres:
    carpeta: Path
    resultado: ResultadoEstres
    diseno: ResultadoOptimizacion | None = None
    avisos: list[str] = field(default_factory=list)


def _percentiles(x: np.ndarray) -> dict[str, float | None]:
    x = x[np.isfinite(x)]
    if not len(x):
        return {f"p{q}": None for q in (5, 25, 50, 75, 95)}
    return {f"p{q}": float(np.percentile(x, q)) for q in (5, 25, 50, 75, 95)}


def estres_en_almacen(
    estrategia: Path,
    simbolo: str,
    tf: str | None,
    *,
    almacen: Almacen,
    registro: Registro,
    config: ConfigVision | None = None,
    semilla: int = 0,
    motor: Config | None = None,
    dataset_id: str | None = None,
    diseno: ConfigOptimizacion | None = None,
    objetivo: Objetivo | None = None,
    comando: list[str] | None = None,
) -> Estres:
    cfg = config or ConfigVision()
    motor = motor or Config()
    grafo = cargar_fichero(estrategia)
    tf = tf or grafo.timeframe
    ficha = fichas_ejemplo().get(simbolo)
    if ficha is None:
        raise ErrorBacktest(f"no hay ficha de símbolo para {simbolo}")
    ds = elegir_dataset(almacen, simbolo, dataset_id)
    tf_base = almacen.tf_base(ds, simbolo)
    tabla = almacen.leer(ds.dataset_id, simbolo, tf_base)
    conversion = serie_conversion(almacen, ficha)
    clave = sha256_canonico(
        {
            "hash_completo": hash_completo(grafo),
            "dataset_id": ds.dataset_id,
            "simbolo": simbolo,
            "tf": tf,
            "config": cfg.model_dump(),
            "semilla": semilla,
            "diseno": None if diseno is None else diseno.model_dump(),
        }
        | ({"conversion": conversion.dataset_id} if conversion else {})
    )
    carpeta_rel = Path("resultados") / f"estres-{clave[:16]}"
    carpeta = almacen.raiz / carpeta_rel
    carpeta.mkdir(parents=True, exist_ok=True)
    manifiesto_ruta = (carpeta_rel / "manifest.json").as_posix()
    comun: dict[str, Any] = {
        "simbolo": simbolo,
        "ficha": ficha,
        "tf_base": tf_base,
        "tf": tf,
        "registro": registro,
        "config": cfg,
        "semilla": semilla,
        "motor": motor,
        "dataset_id": ds.dataset_id,
        "manifiesto_ruta": manifiesto_ruta,
        "conversion": conversion,
    }
    avisos = [AVISO]
    resultado_diseno = None
    if diseno is not None:
        resultado_diseno = disenar(grafo, tabla, optimizacion=diseno, objetivo=objetivo, **comun)
        if resultado_diseno.top:
            grafo = con_valores(grafo, resultado_diseno.top[0].valores)
        (carpeta / "estrategia.json").write_text(
            grafo.model_dump_json(indent=2, exclude_none=True) + "\n", encoding="utf-8"
        )
        avisos.append(
            f"Diseñada sobre {cfg.caminos} caminos simulados: {resultado_diseno.evaluadas} "
            "pruebas que suman a la N. Tiene que pasar forja validar con datos reales "
            f"({carpeta / 'estrategia.json'})."
        )
    r = estres(grafo, tabla, **comun)
    datos = {
        "aviso": AVISO,
        "simbolo": simbolo,
        "tf": tf,
        "modelo": r.modelo,
        "caminos": r.caminos,
        "horizonte_dias": r.horizonte_dias,
        "semilla": semilla,
        "inicio": ts_a_iso(r.inicio_ns),
        "netos": r.netos.round(4).tolist(),
        "dd_pct": r.dd_pct.round(4).tolist(),
        "neto": _percentiles(r.netos),
        "dd": _percentiles(r.dd_pct),
        "sharpe": _percentiles(r.sharpes),
        "prob_perdida_pct": float(np.mean(r.netos < 0) * 100),
        "operaciones_mediana": float(np.median(r.operaciones)),
        "bandas_equity": r.bandas_equity,
        "bandas_precio": r.bandas_precio,
        "historico": r.historico,
        "disenada": resultado_diseno is not None,
    }
    (carpeta / "estres.json").write_text(
        json.dumps(datos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    if resultado_diseno is not None:
        (carpeta / "diseno.json").write_text(
            json.dumps(
                {
                    "aviso": AVISO,
                    "evaluadas": resultado_diseno.evaluadas,
                    "top": [
                        {"valores": c.valores, "puntuacion": c.puntuacion, "meseta": c.meseta.clase}
                        for c in resultado_diseno.top
                    ],
                },
                indent=2,
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )
    # Al diseñar, la estrategia medida es la elegida: la de `estrategia` tiene otros valores.
    ruta = str((carpeta / "estrategia.json" if diseno is not None else estrategia).resolve())
    Manifiesto(
        plataforma=plataforma_actual(),
        estrategia={
            "hash_logica": hash_logica(grafo),
            "hash_completo": hash_completo(grafo),
            "ruta": ruta,
        },
        dataset={
            "dataset_id": ds.dataset_id,
            "simbolo": simbolo,
            "timeframe": tf_base,
            "desde": ts_a_iso(int(tabla.column("ts")[0].as_py())),
            "hasta": ts_a_iso(r.inicio_ns),
        },
        conversion=ref_conversion(conversion),
        ficha={
            "simbolo": simbolo,
            "vigente_desde": ficha.vigente_desde.isoformat(),
            "hash": hash_ficha(ficha),
        },
        costes=costes_de(ficha, motor),
        params=params_de(grafo),
        semilla=semilla,
        comando=shlex.join(comando) if comando else f"forja estres {ruta} --data {simbolo}",
    ).guardar(carpeta / "manifest.json")
    (carpeta / "reporte.html").write_text(generar_estres(datos), encoding="utf-8")
    return Estres(carpeta, r, resultado_diseno, avisos)
