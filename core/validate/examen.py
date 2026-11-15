"""Capa 9 de la suite (§9): el examen final en el holdout, de un solo uso.

- Solo se abre si el preveredicto no es Rechazado (pregunta 1 del plan de la fase 2) y si la
  validación no se hizo con la configuración reducida (ADR-0027).
- La apertura queda en el registro, por estrategia y por activo (ADR-0003). A partir de 5
  aperturas del activo, el examen avisa de que su holdout está gastado.
- **Criterio (ADR-0025).** El holdout falla si no pasa los umbrales del tramo de prueba
  (Sharpe > 0,5, PF ≥ 1,2 y al menos 30 operaciones), o si el Deflated Sharpe de la serie
  entera, con las aperturas del activo sumadas a la N, queda por debajo de 0,95.
- Si falla, el veredicto final es Rechazado y la estrategia se descarta: no se reoptimiza
  con el holdout a la vista.
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pyarrow as pa

from core.data.ficha import FichaSimbolo
from core.data.formato import ts_a_iso
from core.data.remuestreo import TF_NS
from core.engine.mercado import SerieConversion, construir
from core.engine.motor import Config, ejecutar
from core.flujos.backtest import a_ns, costes_de, params_cuenta, params_de
from core.graph.esquema import Grafo
from core.graph.hash import hash_familia, hash_logica
from core.metrics.metricas import retornos_diarios
from core.trials.registro import AVISO_HOLDOUT_GASTADO, Prueba, Registro
from core.validate.config import ConfigValidacion
from core.validate.significacion import ResultadoDSR, dsr_de, familia
from core.validate.tramos import Ejecucion, MetricasTramo, metricas_tramo
from core.validate.veredicto import AVISO, Capa, Veredicto


class ExamenNoPermitido(ValueError):
    pass


@dataclass
class ResultadoExamen:
    apertura_id: int
    aperturas: int  # del activo, contando esta
    gastado: bool  # a partir de 5 aperturas el holdout ya no es fresco
    holdout: MetricasTramo
    dsr: ResultadoDSR
    criterios: list[Capa]
    pasa: bool
    veredicto: Veredicto
    motivos: list[str]
    explicacion: str


def _n(x: float | None) -> str:
    return "—" if x is None or not np.isfinite(x) else f"{x:.2f}"


def examen(
    grafo: Grafo,
    tabla: pa.Table,
    *,
    simbolo: str,
    ficha: FichaSimbolo,
    tf_base: str,
    tf: str,
    registro: Registro,
    preveredicto: Veredicto,
    motivos: list[str],
    raiz: Path,
    config: ConfigValidacion | None = None,
    dataset_id: str = "sintetico",
    motor: Config | None = None,
    manifiesto_ruta: str = "resultados/validacion/manifest.json",
    conversion: SerieConversion | None = None,
) -> ResultadoExamen:
    """`grafo` es la combinación elegida por la validación, y `tabla`, la serie base entera
    (con el holdout)."""
    cfg = config or ConfigValidacion()
    u = cfg.umbrales
    if preveredicto == "rechazado":
        raise ExamenNoPermitido("la estrategia ya está rechazada: no se abre el holdout")
    if cfg.reducida:
        raise ExamenNoPermitido(
            "la validación se hizo con la configuración reducida, que no sirve para un "
            "veredicto: valida con la de verdad antes de gastar el holdout"
        )
    corte_iso = registro.corte(simbolo)
    if corte_iso is None:
        raise ExamenNoPermitido(f"{simbolo} no tiene corte de holdout: valida antes")
    corte = a_ns(corte_iso)
    ts = tabla.column("ts").to_numpy()
    fin = int(ts[-1]) + TF_NS[tf_base]
    if fin <= corte:
        raise ExamenNoPermitido("los datos no llegan al holdout")

    # El backtest va antes de abrir el holdout: si falla, no queda una apertura sin veredicto (y
    # hasta que se registra la apertura no se enseña ni se guarda nada de lo medido).
    c = motor or Config()
    m = construir(tabla, tf_base, tf, ficha, conversion=conversion)
    r = ejecutar(grafo, m, c)
    dias, rd = retornos_diarios(r.equity, r.equity_ts, m.calendario, c.capital, m.barra.dia)
    ej = Ejecucion(r.operaciones, dias, rd, ficha.clase, m.calendario, r.descartes)
    h = metricas_tramo(ej, corte, fin)
    fam = familia(registro, hash_familia(grafo), raiz, cfg.significacion.correlacion_grupo)
    # Un examen de esta misma combinación que se cortó antes del veredicto se completa sobre su
    # apertura (la misma medida, determinista): no cuenta como otra.
    apertura = registro.apertura_sin_veredicto(
        simbolo, hash_logica(grafo)
    ) or registro.abrir_holdout(simbolo, tf, hash_logica(grafo), familia=hash_familia(grafo))
    aperturas = apertura.previas + 1
    dsr = dsr_de(rd, fam, cfg.significacion.dsr_min, extra=aperturas)

    def criterio(clave: str, nombre: str, ok: bool, texto: str) -> Capa:
        return Capa(clave, nombre, "aprobado" if ok else "falla", texto, f"holdout_{clave}")

    criterios = [
        criterio(
            "rendimiento",
            "Rendimiento en el holdout",
            h.sharpe is not None and h.sharpe > u.sharpe_oos_min,
            f"Sharpe {_n(h.sharpe)} (mínimo {u.sharpe_oos_min}).",
        ),
        criterio(
            "costes",
            "Costes en el holdout",
            h.pf is not None and h.pf >= u.pf_min,
            f"Profit factor {_n(h.pf)} (mínimo {u.pf_min}).",
        ),
        criterio(
            "muestra",
            "Muestra en el holdout",
            h.operaciones >= u.min_operaciones_oos,
            f"{h.operaciones} operaciones (mínimo {u.min_operaciones_oos}).",
        ),
        criterio(
            "dsr",
            "Deflated Sharpe del examen",
            dsr.pasa,
            f"{_n(dsr.dsr)} (mínimo {cfg.significacion.dsr_min:g}), con {dsr.n_efectiva} pruebas "
            f"efectivas: las de la familia y las {aperturas} aperturas del holdout de {simbolo}.",
        ),
    ]
    pasa = all(x.estado == "aprobado" for x in criterios)
    gastado = aperturas >= AVISO_HOLDOUT_GASTADO
    veredicto: Veredicto
    if pasa:
        veredicto, motivos_finales = preveredicto, list(motivos)
        texto = f"Pasa el holdout. El veredicto de la validación se mantiene: {preveredicto}."
    else:
        veredicto = "rechazado"
        fallos = [x for x in criterios if x.estado == "falla"]
        motivos_finales = ["holdout", *[x.motivo or x.clave for x in fallos]]
        texto = "Rechazada en el holdout: " + " ".join(
            f"{x.nombre}: {x.explicacion}" for x in fallos
        )
        texto += " Se descarta: no se reoptimiza con el holdout a la vista."
    if gastado:
        texto += (
            f" Aviso: es la apertura {aperturas} del holdout de {simbolo}; a partir de "
            f"{AVISO_HOLDOUT_GASTADO} ya no es una prueba limpia."
        )
    registro.registrar(
        Prueba(
            hash_logica=hash_logica(grafo),
            hash_familia=hash_familia(grafo),
            dataset_id=dataset_id,
            simbolo=simbolo,
            timeframe=tf,
            tramo="holdout",
            desde=ts_a_iso(corte),
            hasta=ts_a_iso(fin),
            tipo="backtest",
            cuenta_seleccion=False,  # las aperturas ya suman a la N del examen
            params=params_de(grafo) | params_cuenta(c),
            costes_hash=costes_de(ficha, c).hash,
            semilla=c.semilla,
            metricas={
                "n": h.operaciones,
                "neto": h.neto,
                "pf": h.pf,
                "sharpe": h.sharpe,
                "max_dd_pct": h.max_dd_pct,
                "dsr": dsr.dsr,
            },
            manifiesto_ruta=manifiesto_ruta,
        )
    )
    registro.cerrar_holdout(apertura.id, veredicto)
    return ResultadoExamen(
        apertura_id=apertura.id,
        aperturas=aperturas,
        gastado=gastado,
        holdout=h,
        dsr=dsr,
        criterios=criterios,
        pasa=pasa,
        veredicto=veredicto,
        motivos=motivos_finales,
        explicacion=f"{texto} {AVISO}",
    )
