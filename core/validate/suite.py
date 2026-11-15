"""La suite de validación completa (§9, capas 1 a 8 y el veredicto): `validar(...)`.

Deja un **preveredicto**: el holdout (capa 9) es de un solo uso y lo abre `forja examen`
(pregunta 1 del plan de la fase 2). El orden:

1. Partición, y la optimización en el entrenamiento con la regla de meseta (si hay
   parámetros optimizables). La combinación elegida es el centro de la mejor meseta.
2. **Control de beta**, siempre que la estrategia sea de un solo lado y antes de cualquier
   veredicto (ADR-0005).
3. **Embudo.** Si ya falla sin el walk-forward, no se calcula: con él no podría aprobar.
   Si no, walk-forward y embudo completo.
4. **Significación:** Deflated Sharpe (da la N efectiva), azar estratificado con esa N y
   PBO sobre la matriz del entrenamiento.
5. **Robustez:** sensibilidad, Monte Carlo, multiactivo y régimen.

Una falla de las capas de rechazo (embudo, beta, azar, Deflated Sharpe, PBO) para la suite:
el veredicto ya es Rechazado, y lo que queda se marca como no evaluado.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from core.data.ficha import FichaSimbolo
from core.data.remuestreo import TF_NS
from core.engine.mercado import SerieConversion
from core.engine.motor import Config
from core.flujos.backtest import a_ns, asegurar_corte
from core.graph.esquema import Grafo
from core.optimize.espacio import Indice, Valor
from core.progreso import Progreso, avisar
from core.trials.registro import Registro
from core.validate.config import ConfigValidacion
from core.validate.contexto import Contexto, OptimizacionTramo
from core.validate.embudo import Embudo, embudo
from core.validate.montecarlo import ResultadoMC, montecarlo
from core.validate.multiactivo import Activo, ResultadoMultiactivo, multiactivo
from core.validate.particion import recortar
from core.validate.regimen import ResultadoRegimen, regimen
from core.validate.sensibilidad import ResultadoSensibilidad, sensibilidad
from core.validate.significacion import (
    ResultadoAzar,
    ResultadoBeta,
    ResultadoDSR,
    ResultadoPBO,
    azar,
    control_beta,
    deflated_sharpe,
    pbo_de,
)
from core.validate.tramos import MetricasTramo
from core.validate.veredicto import Capa, Veredicto, decidir
from core.validate.walkforward import ResultadoWF, walkforward

__all__ = ["ConfigValidacion", "Informe", "validar"]

ORDEN_CAPAS = (
    ("embudo", "Embudo"),
    ("beta", "Control de beta"),
    ("dsr", "Deflated Sharpe"),
    ("azar", "Contra el azar"),
    ("pbo", "PBO"),
    ("sensibilidad", "Sensibilidad"),
    ("montecarlo", "Monte Carlo"),
    ("multiactivo", "Multiactivo"),
    ("regimen", "Régimen"),
)


@dataclass
class Informe:
    veredicto: Veredicto
    motivos: list[str]
    explicacion: str
    capas: list[Capa]
    preveredicto: bool  # sin holdout: lo da `forja examen`
    elegida: dict[str, Valor]
    entrenamiento: MetricasTramo
    prueba: MetricasTramo
    total: MetricasTramo
    corte_holdout_ns: int
    hash_familia: str
    pruebas_familia: int
    config: ConfigValidacion
    semilla: int
    optimizacion: OptimizacionTramo | None = None
    embudo: Embudo | None = None
    walkforward: dict[str, ResultadoWF] | None = None
    beta: ResultadoBeta | None = None
    dsr: ResultadoDSR | None = None
    azar: ResultadoAzar | None = None
    pbo: ResultadoPBO | None = None
    sensibilidad: ResultadoSensibilidad | None = None
    montecarlo: ResultadoMC | None = None
    multiactivo: ResultadoMultiactivo | None = None
    regimen: ResultadoRegimen | None = None
    cementerio: list[dict[str, Any]] = field(default_factory=list)
    # Lo que descartó el motor al medir la combinación elegida en todo el tramo (fase 14).
    descartes: dict[str, int] = field(default_factory=dict)

    def capa(self, clave: str) -> Capa:
        return next(c for c in self.capas if c.clave == clave)


def _n(x: float | None, dec: int = 2) -> str:
    return "—" if x is None or not np.isfinite(x) else f"{x:.{dec}f}"


def _capa_embudo(e: Embudo) -> Capa:
    if not e.superado:
        f = next(f for f in e.filtros if f.estado == "falla")
        return Capa("embudo", "Embudo", "falla", f"{f.nombre}: {f.explicacion}", f.clave)
    avisos = e.advertencias
    if avisos:
        texto = " ".join(f"{f.nombre}: {f.explicacion}" for f in avisos)
        return Capa("embudo", "Embudo", "advertencia", texto, avisos[0].clave)
    return Capa("embudo", "Embudo", "aprobado", "Pasa los diez filtros.")


def _capa_beta(b: ResultadoBeta, t_min: float) -> Capa:
    if not b.aplica:
        return Capa(
            "beta",
            "Control de beta",
            "no_aplica",
            "Opera los dos lados: el control de beta es para estrategias de un solo lado.",
        )
    referencia = (
        "entrar en cada barra"  # regla de calendario puro (ADR-0055)
        if b.referencia_tipo == "todas_las_barras"
        else f"entrar cada día a las {b.hora} h"
    )
    if b.pasa:
        return Capa(
            "beta",
            "Control de beta",
            "aprobado",
            f"Le gana a {referencia} con t = {_n(b.t)} y también fuera de muestra.",
        )
    if b.motivo == "sin_operaciones":
        texto = "No hay operaciones con las que comparar."
    else:
        texto = (
            f"No le gana a {referencia} del mismo lado (t = {_n(b.t)}, "
            f"hace falta {t_min:g}; diferencia fuera de muestra {_n(b.diferencia_oos, 3)} R): "
            "lo que gana parece la deriva del activo, no una ventaja de la regla."
        )
    return Capa("beta", "Control de beta", "falla", texto, b.motivo)


def _capa_dsr(d: ResultadoDSR, minimo: float) -> Capa:
    texto = (
        f"Probabilidad de que el Sharpe sea real: {_n(d.dsr, 3)} (mínimo {minimo:g}), con "
        f"{d.n_pruebas} pruebas de la familia en el registro ({d.n_efectiva} efectivas)."
    )
    return Capa(
        "dsr", "Deflated Sharpe", "aprobado" if d.pasa else "falla", texto, "deflated_sharpe"
    )


def _capa_azar(a: ResultadoAzar) -> Capa:
    texto = (
        f"Percentil {_n(a.percentil, 1)} frente a {a.simulaciones} simulaciones de entradas al "
        f"azar del mismo trimestre{' y hora' if a.con_hora else ''} (p = {a.p:.2g}; exigido "
        f"{a.alfa:.2g}, corregido por "
        f"{a.n_efectiva} pruebas efectivas)."
    )
    return Capa("azar", "Contra el azar", "aprobado" if a.pasa else "falla", texto, "azar")


def _capa_pbo(p: ResultadoPBO | None, maximo: float) -> Capa:
    if p is None or not p.aplica:
        n = 0 if p is None else p.variantes
        return Capa(
            "pbo",
            "PBO",
            "no_aplica",
            f"{n} variantes distintas: hacen falta 16 (ADR-0007); el peso lo lleva el "
            "Deflated Sharpe.",
        )
    texto = f"Probabilidad de sobreajuste {_n(p.pbo, 2)} (máximo {maximo:g})."
    return Capa("pbo", "PBO", "aprobado" if p.pasa else "falla", texto, "pbo")


def _capa_sensibilidad(s: ResultadoSensibilidad) -> Capa:
    if s.clase == "no_aplica":
        return Capa("sensibilidad", "Sensibilidad", "no_aplica", "No hay parámetros que mover.")
    texto = (
        f"A ±20 % sigue pasando el embudo el {_n(s.pct.get('20'), 0)} % de las variantes "
        f"(±10 %: {_n(s.pct.get('10'), 0)} %; ±5 %: {_n(s.pct.get('5'), 0)} %)."
    )
    if s.clase == "robusto":
        return Capa("sensibilidad", "Sensibilidad", "aprobado", texto)
    if s.clase == "moderado":
        return Capa("sensibilidad", "Sensibilidad", "advertencia", texto, "sensibilidad_moderada")
    return Capa("sensibilidad", "Sensibilidad", "falla", texto, "sensibilidad")


def _capa_montecarlo(m: ResultadoMC, cfg: ConfigValidacion) -> Capa:
    c = cfg.montecarlo
    problemas = []
    if not m.aprueba_dd:
        problemas.append(
            f"el drawdown al percentil 95 de las reordenaciones ({_n(m.dd_p95_pct, 1)} %) pasa "
            f"de {c.dd_p95_max:g} veces el histórico ({_n(m.dd_historico_pct, 1)} %)"
        )
    if not m.aprueba_ruina:
        problemas.append(f"la probabilidad de ruina es del {_n(m.ruina_pct, 1)} %")
    if problemas:
        texto = "Monte Carlo: " + "; ".join(problemas) + "."
        motivo = "montecarlo_dd" if not m.aprueba_dd else "montecarlo_ruina"
        return Capa("montecarlo", "Monte Carlo", "falla", texto, motivo)
    return Capa(
        "montecarlo",
        "Monte Carlo",
        "aprobado",
        f"Drawdown al percentil 95: {_n(m.dd_p95_pct, 1)} % (histórico {_n(m.dd_historico_pct, 1)} "
        f"%); ruina {_n(m.ruina_pct, 1)} %.",
    )


def _capa_multiactivo(r: ResultadoMultiactivo, minimo: float) -> Capa:
    if r.pct_relacionados is None:
        return Capa(
            "multiactivo",
            "Multiactivo",
            "no_aplica",
            "No hay activos relacionados con los que probar.",
        )
    texto = (
        f"Sobrevive en el {r.pct_relacionados:.0f} % de los activos relacionados "
        f"({', '.join(r.relacionados)}; mínimo {minimo:g} %)."
    )
    if r.pct_relacionados >= minimo:
        return Capa("multiactivo", "Multiactivo", "aprobado", texto)
    return Capa("multiactivo", "Multiactivo", "falla", texto, "multiactivo")


def _capa_regimen(r: ResultadoRegimen) -> Capa:
    if r.avisos:
        nombres = ", ".join(a.replace("_", " ") for a in r.avisos)
        return Capa(
            "regimen",
            "Régimen",
            "advertencia",
            f"Casi todo el beneficio viene de un solo régimen ({nombres}).",
            f"regimen_{r.avisos[0]}",
        )
    return Capa("regimen", "Régimen", "aprobado", "El beneficio no depende de un solo régimen.")


# Las etapas que avisa `validar`, en orden (plan de la Fase 4, §1).
ETAPAS = (
    "seleccion", "beta", "embudo", "significacion", "sensibilidad", "montecarlo", "multiactivo",
    "regimen", "veredicto",
)  # fmt: skip


def validar(
    grafo: Grafo,
    tabla: Any,
    *,
    simbolo: str,
    ficha: FichaSimbolo,
    tf_base: str,
    tf: str,
    registro: Registro,
    config: ConfigValidacion | None = None,
    semilla: int = 0,
    raiz: Path | None = None,
    dataset_id: str = "sintetico",
    motor: Config | None = None,
    activos: list[Activo] | None = None,
    procesos: int = 1,
    manifiesto_ruta: str | None = None,
    conversion: SerieConversion | None = None,
    progreso: Progreso | None = None,
) -> Informe:
    """Capas 1-8 y el preveredicto. `tabla` es la serie base del activo: el holdout se corta
    aquí, con el corte del registro (o se fija si aún no hay, ADR-0003)."""
    cfg = config or ConfigValidacion()
    pasos = len(ETAPAS)

    def paso(etapa: str) -> None:
        avisar(progreso, etapa, ETAPAS.index(etapa) + 1, pasos)

    paso("seleccion")
    ts = tabla.column("ts").to_numpy()
    corte = a_ns(asegurar_corte(registro, simbolo, tf_base, ts))
    ctx = Contexto(
        grafo=grafo,
        tabla=recortar(tabla, int(ts[0]), corte, TF_NS[tf_base]),
        simbolo=simbolo,
        ficha=ficha,
        tf_base=tf_base,
        tf=tf,
        registro=registro,
        raiz=raiz or registro.ruta.parent,
        corte_ns=corte,
        dataset_id=dataset_id,
        motor=motor or Config(),
        objetivo=cfg.objetivo,
        semilla=semilla,
        procesos=procesos,
        manifiesto_ruta=manifiesto_ruta,
        conversion=conversion,
    )
    p, sig = ctx.particion, cfg.significacion

    # 1. Selección en el entrenamiento.
    opt: OptimizacionTramo | None = None
    if ctx.espacio.dims:
        opt = ctx.optimizar(p.desde, p.corte_is, "is", cfg.optimizacion)
        idx: Indice = opt.elegida()
    else:
        idx = ctx.espacio.actual
    ej_elegida = ctx.ejecutar(idx, ctx.desde, ctx.fin)
    is_, oos, total = ctx.tramos(ej_elegida)
    if opt is None:  # una estrategia hecha a mano es una prueba de selección
        registro.registrar(ctx.prueba(grafo, "backtest", total, seleccion=True))

    # El cementerio del sobreajuste: dentro frente a fuera de muestra de cada combinación.
    cementerio: list[dict[str, Any]] = []
    if opt is not None and cfg.cementerio:
        idxs = list(opt.resultado.evaluados)
        fuera = ctx.medir(idxs, p.corte_is, p.corte, "oos")
        cementerio = [
            {
                "valores": ctx.espacio.valores(i),
                "dentro": opt.resultado.evaluados[i].metricas.get("sharpe"),
                "fuera": fuera[i].get("sharpe"),
                "elegida": i == idx,
            }
            for i in idxs
        ]

    estados: dict[str, Capa] = {}
    informe = Informe(
        veredicto="rechazado",
        motivos=[],
        explicacion="",
        capas=[],
        preveredicto=True,
        elegida=ctx.espacio.valores(idx),
        entrenamiento=is_,
        prueba=oos,
        total=total,
        corte_holdout_ns=corte,
        hash_familia=ctx.familia,
        pruebas_familia=0,
        config=cfg,
        semilla=semilla,
        optimizacion=opt,
        cementerio=cementerio,
        descartes=ej_elegida.descartes,
    )

    def cerrar() -> Informe:
        sens = informe.sensibilidad
        exigido = f"{max(cfg.sensibilidad.niveles_pct):g}"  # el mismo que da la clase
        pct = sens.pct.get(exigido) if sens is not None and sens.clase != "no_aplica" else None
        informe.capas = [
            estados.get(c) or Capa(c, n, "no_evaluada", "No se evaluó: la estrategia ya cayó.")
            for c, n in ORDEN_CAPAS
        ]
        d = decidir(informe.capas, total.operaciones, oos.operaciones, pct, cfg)
        informe.veredicto, informe.motivos, informe.explicacion = (
            d.veredicto,
            d.motivos,
            d.explicacion,
        )
        informe.pruebas_familia = registro.contar(ctx.familia)
        paso("veredicto")
        return informe

    # 2. Control de beta, antes de cualquier veredicto.
    paso("beta")
    informe.beta = control_beta(ctx, idx, sig)
    estados["beta"] = _capa_beta(informe.beta, sig.beta_t_min)

    # 3. Embudo (con el walk-forward solo si sin él no falla ya).
    paso("embudo")
    e = embudo(is_, oos, total, None, cfg.umbrales)
    if e.superado:
        informe.walkforward = walkforward(ctx, cfg.walkforward, cfg.optimizacion)
        e = embudo(is_, oos, total, informe.walkforward, cfg.umbrales)
    informe.embudo = e
    estados["embudo"] = _capa_embudo(e)
    if not e.superado or estados["beta"].estado == "falla":
        return cerrar()

    # 4. Significación.
    paso("significacion")
    informe.dsr = deflated_sharpe(ctx, idx, sig)
    estados["dsr"] = _capa_dsr(informe.dsr, sig.dsr_min)
    informe.azar = azar(ctx, idx, sig, informe.dsr.n_efectiva, semilla)
    estados["azar"] = _capa_azar(informe.azar)
    if opt is not None:
        informe.pbo = pbo_de(opt.carpeta / "retornos.parquet", sig)
    estados["pbo"] = _capa_pbo(informe.pbo, sig.pbo_max)
    if any(estados[c].estado == "falla" for c in ("dsr", "azar", "pbo")):
        return cerrar()

    # 5. Robustez.
    paso("sensibilidad")
    informe.sensibilidad = sensibilidad(ctx, idx, cfg.sensibilidad, cfg.umbrales, semilla)
    estados["sensibilidad"] = _capa_sensibilidad(informe.sensibilidad)
    paso("montecarlo")
    informe.montecarlo = montecarlo(ctx, idx, cfg.montecarlo, semilla)
    estados["montecarlo"] = _capa_montecarlo(informe.montecarlo, cfg)
    paso("multiactivo")
    informe.multiactivo = multiactivo(ctx, idx, activos or [], cfg.umbrales)
    estados["multiactivo"] = _capa_multiactivo(
        informe.multiactivo, cfg.multiactivo.min_supervivencia_pct
    )
    paso("regimen")
    informe.regimen = regimen(ctx, idx, cfg.regimen)
    estados["regimen"] = _capa_regimen(informe.regimen)
    return cerrar()
