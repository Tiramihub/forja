"""Vision Lab como estrés (ADR-0016, plan de la fase 2 §6).

«Escenarios simulados a partir del pasado. No es una predicción.»

**Caminos.** Se generan solo con el tramo anterior al corte: el holdout no entra.
- **Bloques.** Se remuestrean semanas enteras del bróker, en bloques de `bloque_semanas`
  semanas seguidas. Así se conservan la forma de cada día, los fines de semana y los
  huecos. Cada barra se toma relativa al cierre anterior, con su spread relativo, y se
  encadena desde el último cierre real.
- **GARCH(1,1).** Se ajusta a los retornos diarios por máxima verosimilitud. Los días
  remuestreados se reescalan, en log, por σ simulada / σ de ese día en la historia.
- La cadena de regímenes llega con el clasificador de la fase 5.

**Conversión de divisa.** Solo con los tipos de cambio anteriores al corte: en las fechas
simuladas se queda el último conocido. Si no, los caminos tomarían tipos reales de dentro del
holdout.

**Estrés.** El EA se ejecuta sobre cada camino con el mismo motor:
- con los últimos `calentamiento_dias` reales delante, para que los indicadores lleguen
  calientes;
- midiendo solo la parte simulada.

Da la distribución del neto, del drawdown y del Sharpe, y un abanico del 5, 25, 50, 75 y
95 %. Nunca da un «% de precisión». Cada camino es una prueba de robustez del tramo
`simulado`: no suma a la N.

**Diseñar sobre el futuro proyectado.** Se optimiza con la mediana del objetivo sobre los
caminos. Cada combinación es una prueba de selección del tramo `simulado`, así que suma a
la N. El resultado tiene que pasar después `forja validar` sobre datos reales.

**Fechas.** Las semanas se trasladan de 7 en 7 días en la hora del bróker, y se vuelven a
UTC con la diferencia horaria de la fecha nueva. Así una semana de invierno puesta en verano
sigue abriendo y cerrando a la misma hora del bróker.
"""

from dataclasses import dataclass, field
from math import ceil
from typing import Any, Literal

import numpy as np
import pyarrow as pa
from pydantic import BaseModel, ConfigDict, Field

from core.data.ficha import FichaSimbolo
from core.data.formato import ESQUEMA, a_canonico, ts_a_iso
from core.data.remuestreo import TF_NS
from core.data.tiempo import DIA_NS, Calendario
from core.engine.mercado import SerieConversion, construir
from core.engine.motor import Config, ejecutar
from core.flujos.backtest import a_ns, asegurar_corte, costes_de, params_de
from core.graph.esquema import Grafo
from core.graph.hash import hash_familia, hash_logica
from core.metrics.metricas import retornos_diarios
from core.optimize.espacio import Espacio, Indice
from core.optimize.evaluador import EvaluadorBacktest, Tarea
from core.optimize.objetivo import Objetivo
from core.optimize.optimizador import (
    ConfigOptimizacion,
    Evaluado,
    ResultadoOptimizacion,
    optimizar,
)
from core.trials.registro import Prueba, Registro
from core.validate.particion import recortar
from core.validate.tramos import Ejecucion, metricas_tramo

AVISO = "Escenarios simulados a partir del pasado. No es una predicción."
PRECIOS = ("open", "high", "low", "close")


class ConfigVision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    modelo: Literal["bloques", "garch"] = "bloques"
    horizonte_dias: int = Field(365, ge=7)
    caminos: int = Field(1000, ge=1)
    bloque_semanas: int = Field(1, ge=1)
    calentamiento_dias: int = Field(120, ge=0)


# --- GARCH(1,1) -------------------------------------------------------------------


@dataclass(frozen=True)
class Garch:
    omega: float
    alfa: float
    beta: float
    sigma2: np.ndarray  # varianza condicional de cada día de la historia

    def siguiente(self, r: float, s2: float) -> float:
        return self.omega + self.alfa * r * r + self.beta * s2


def _sigma2(r: np.ndarray, w: float, a: float, b: float) -> np.ndarray:
    s2 = np.empty(len(r))
    s2[0] = float(np.var(r))
    for i in range(1, len(r)):
        s2[i] = w + a * r[i - 1] ** 2 + b * s2[i - 1]
    return s2


def ajustar_garch(r: np.ndarray) -> Garch:
    """GARCH(1,1) por máxima verosimilitud gaussiana, con α, β ≥ 0 y α + β < 1."""
    from scipy.optimize import minimize

    r = np.asarray(r, np.float64) - float(np.mean(r))
    var = float(np.var(r)) or 1e-12

    def nll(x: np.ndarray) -> float:
        a, b = x
        if a < 0 or b < 0 or a + b >= 0.999:
            return 1e30
        w = var * (1 - a - b)
        s2 = np.maximum(_sigma2(r, w, a, b), 1e-300)
        return float(0.5 * np.sum(np.log(s2) + r * r / s2))

    mejor = min(
        (minimize(nll, x0, method="Nelder-Mead", options={"xatol": 1e-6, "fatol": 1e-9})
         for x0 in ([0.05, 0.90], [0.10, 0.80], [0.20, 0.60])),
        key=lambda res: res.fun,
    )  # fmt: skip
    a, b = (float(v) for v in mejor.x)
    w = var * (1 - a - b)
    return Garch(w, a, b, _sigma2(r, w, a, b))


# --- historia y caminos -----------------------------------------------------------


@dataclass
class Historia:
    """La serie base anterior al corte, preparada para remuestrear semanas."""

    ts: np.ndarray
    local: np.ndarray  # la hora del bróker de cada barra
    calendario: Calendario
    rel: dict[str, np.ndarray]  # precio / cierre anterior, de open, high, low y close
    spread: dict[str, np.ndarray]  # ask / bid − 1
    volumen: np.ndarray
    spread_pts: np.ndarray
    semanas: list[np.ndarray]  # índices de las barras de cada semana completa
    semana_ini: np.ndarray  # número de semana del bróker de cada una
    ultima_semana: int
    ultimo_cierre: float
    dia: np.ndarray  # día de cada barra (índice en `retornos`)
    retornos: np.ndarray  # log-retorno diario, de cierre a cierre
    garch: Garch | None = None

    @classmethod
    def desde_tabla(cls, tabla: pa.Table, ficha: FichaSimbolo, tf_base: str) -> Historia:
        x = {k: tabla.column(k).to_numpy(zero_copy_only=False) for k in tabla.column_names}
        ts = np.asarray(x["ts"], np.int64)
        b = {k: np.asarray(x[k], np.float64) for k in PRECIOS}
        previo = np.r_[b["open"][0], b["close"][:-1]]
        rel = {k: b[k] / previo for k in PRECIOS}
        sp_pts = np.asarray(x.get("spread", np.full(len(ts), np.nan)), np.float64)
        spread = {}
        for k in PRECIOS:
            ask = np.asarray(x.get(f"ask_{k}", np.full(len(ts), np.nan)), np.float64)
            relleno = np.nan_to_num(sp_pts * ficha.punto) / b[k]
            spread[k] = np.where(np.isfinite(ask), ask / b[k] - 1.0, relleno)
        cal = Calendario(ficha.zona_sesion, ficha.cierre_diario)
        dia_b = cal.broker(ts) // DIA_NS
        semana = (dia_b + 3) // 7
        cortes = np.flatnonzero(np.r_[True, semana[1:] != semana[:-1], True])
        grupos = [np.arange(cortes[i], cortes[i + 1]) for i in range(len(cortes) - 1)]
        completas = grupos[1:-1]  # la primera y la última pueden estar a medias
        if len(completas) < 2:
            raise ValueError("hacen falta al menos dos semanas completas de historia")
        cambio_dia = np.r_[True, dia_b[1:] != dia_b[:-1]]
        dia = np.cumsum(cambio_dia) - 1
        cierre_dia = b["close"][np.r_[np.flatnonzero(cambio_dia)[1:] - 1, len(ts) - 1]]
        retornos = np.diff(np.log(np.r_[b["open"][0], cierre_dia]))
        return cls(
            ts=ts,
            local=cal.broker(ts),
            calendario=cal,
            rel=rel,
            spread=spread,
            volumen=np.asarray(x["tick_volume"], np.float64),
            spread_pts=sp_pts,
            semanas=completas,
            semana_ini=np.array([semana[g[0]] for g in completas]),
            ultima_semana=int(semana[-1]),
            ultimo_cierre=float(b["close"][-1]),
            dia=dia,
            retornos=retornos,
        )


def camino(h: Historia, cfg: ConfigVision, rng: np.random.Generator) -> pa.Table:
    """Un camino de `horizonte_dias` días que sigue a la historia."""
    n_sem = ceil(cfg.horizonte_dias / 7) + 1
    largo = min(cfg.bloque_semanas, len(h.semanas))
    elegidas: list[int] = []
    while len(elegidas) < n_sem:
        i = int(rng.integers(0, len(h.semanas) - largo + 1))
        elegidas.extend(range(i, i + largo))
    elegidas = elegidas[:n_sem]
    idx = np.concatenate([h.semanas[i] for i in elegidas])
    desplaza = np.concatenate(
        [
            np.full(len(h.semanas[i]), (h.ultima_semana + 1 + j - h.semana_ini[i]) * 7 * DIA_NS)
            for j, i in enumerate(elegidas)
        ]
    )
    # Se traslada en la hora del bróker y se vuelve a UTC con la diferencia de la fecha nueva:
    # así el cambio de hora no lleva barras del viernes al sábado.
    local = h.local[idx] + desplaza
    tanteo = local - (h.local[idx] - h.ts[idx])
    ts = local - (h.calendario.broker(tanteo) - tanteo)
    # Un cambio de hora a mitad de semana (24/7) vuelve atrás una hora: fuera las barras que no
    # pasan de lo ya puesto. Contra el máximo anterior, no contra la barra previa: con base M15
    # la hora repetida son cuatro barras, no una.
    crece = ts > np.r_[np.iinfo(np.int64).min, np.maximum.accumulate(ts)[:-1]]
    idx, desplaza, ts = idx[crece], desplaza[crece], ts[crece]
    logs = {k: np.log(h.rel[k][idx]) for k in PRECIOS}

    if cfg.modelo == "garch":
        g = h.garch or ajustar_garch(h.retornos)
        h.garch = g
        dias_src = h.dia[idx]
        nuevo_dia = np.r_[True, (dias_src[1:] != dias_src[:-1]) | (desplaza[1:] != desplaza[:-1])]
        inicio = np.flatnonzero(nuevo_dia)
        s2 = g.siguiente(float(h.retornos[-1] - np.mean(h.retornos)), float(g.sigma2[-1]))
        escala = np.empty(len(idx))
        fin = np.r_[inicio[1:], len(idx)]
        for a, b in zip(inicio, fin, strict=True):
            d = int(dias_src[a])
            k = np.sqrt(s2 / max(float(g.sigma2[d]), 1e-300))
            escala[a:b] = k
            s2 = g.siguiente(k * float(h.retornos[d] - np.mean(h.retornos)), s2)
        logs = {k: v * escala for k, v in logs.items()}

    cierre = h.ultimo_cierre * np.exp(np.cumsum(logs["close"]))
    previo = np.r_[h.ultimo_cierre, cierre[:-1]]
    bid = {k: (cierre if k == "close" else previo * np.exp(logs[k])) for k in PRECIOS}
    bid["high"] = np.maximum.reduce([bid["high"], bid["open"], bid["close"]])
    bid["low"] = np.minimum.reduce([bid["low"], bid["open"], bid["close"]])
    sel = ts < ts[0] + cfg.horizonte_dias * DIA_NS
    cols: dict[str, Any] = {"ts": pa.array(ts[sel], pa.int64())}
    for k in PRECIOS:
        cols[k] = pa.array(bid[k][sel])
    for k in PRECIOS:
        cols[f"ask_{k}"] = pa.array((bid[k] * (1.0 + np.maximum(h.spread[k][idx], 0.0)))[sel])
    cols["tick_volume"] = pa.array(h.volumen[idx][sel])
    sp = h.spread_pts[idx][sel]
    cols["spread"] = pa.array(np.where(np.isfinite(sp), sp, 0).astype(np.int32), pa.int32())
    return pa.table(cols).select(ESQUEMA.names).cast(ESQUEMA)


def _params_vision(cfg: ConfigVision) -> dict[str, Any]:
    """Toda la configuración entra en la identidad de cada prueba: otro bloque u otro
    horizonte da otros caminos y otras pruebas."""
    return {f"vision.{k}": v for k, v in cfg.model_dump().items()}


# --- estrés -----------------------------------------------------------------------


@dataclass
class ResultadoEstres:
    modelo: str
    caminos: int
    horizonte_dias: int
    netos: np.ndarray
    dd_pct: np.ndarray
    sharpes: np.ndarray  # NaN si no hay Sharpe
    operaciones: np.ndarray
    bandas_equity: dict[str, list[float]] = field(default_factory=dict)
    bandas_precio: dict[str, list[float]] = field(default_factory=dict)
    historico: list[list[float]] = field(default_factory=list)  # [ms, cierre] diarios reales
    inicio_ns: int = 0


def _antes_del_corte(
    tabla: pa.Table, registro: Registro, simbolo: str, tf_base: str
) -> tuple[pa.Table, int]:
    ts = tabla.column("ts").to_numpy()
    corte = a_ns(asegurar_corte(registro, simbolo, tf_base, ts))
    return a_canonico(recortar(tabla, int(ts[0]), corte, TF_NS[tf_base])), corte


def _cola(tabla: pa.Table, dias: int) -> pa.Table:
    ts = tabla.column("ts").to_numpy()
    return tabla.filter(pa.array(ts >= ts[-1] - dias * DIA_NS)) if dias else tabla.slice(0, 0)


def _bandas(curvas: list[np.ndarray]) -> dict[str, list[float]]:
    if not curvas:
        return {}
    n = min(len(c) for c in curvas)
    x = np.vstack([c[:n] for c in curvas])
    out: dict[str, list[float]] = {"dia": list(range(1, n + 1))}
    for q in (5, 25, 50, 75, 95):
        out[f"p{q}"] = np.percentile(x, q, axis=0).round(6).tolist()
    return out


def estres(
    grafo: Grafo,
    tabla: pa.Table,
    *,
    simbolo: str,
    ficha: FichaSimbolo,
    tf_base: str,
    tf: str,
    registro: Registro,
    config: ConfigVision | None = None,
    semilla: int = 0,
    motor: Config | None = None,
    dataset_id: str = "sintetico",
    manifiesto_ruta: str = "resultados/estres/manifest.json",
    conversion: SerieConversion | None = None,
) -> ResultadoEstres:
    """El EA tal cual (con los valores del grafo) sobre `caminos` caminos simulados."""
    cfg = config or ConfigVision()
    c = motor or Config()
    pre, corte = _antes_del_corte(tabla, registro, simbolo, tf_base)
    conv = conversion.hasta(corte) if conversion else None
    h = Historia.desde_tabla(pre, ficha, tf_base)
    cola = _cola(pre, cfg.calentamiento_dias)
    netos, dds, sharpes, ops = [], [], [], []
    curvas_eq: list[np.ndarray] = []
    curvas_px: list[np.ndarray] = []
    pruebas = []
    inicio = 0
    for k in range(cfg.caminos):
        sim = camino(h, cfg, np.random.default_rng([semilla, 10, k]))
        ts_sim = sim.column("ts").to_numpy()
        inicio, fin = int(ts_sim[0]), int(ts_sim[-1]) + TF_NS[tf_base]
        m = construir(pa.concat_tables([cola, sim]), tf_base, tf, ficha, conversion=conv)
        r = ejecutar(grafo, m, c)
        dias, rd = retornos_diarios(r.equity, r.equity_ts, m.calendario, c.capital, m.barra.dia)
        met = metricas_tramo(
            Ejecucion(r.operaciones, dias, rd, ficha.clase, m.calendario), inicio, fin
        )
        netos.append(met.neto)
        dds.append(met.max_dd_pct)
        sharpes.append(np.nan if met.sharpe is None else met.sharpe)
        ops.append(met.operaciones)
        d0 = m.calendario.dia(np.array([inicio], np.int64))[0]
        en = (dias >= d0) & np.isfinite(rd)
        curvas_eq.append(c.capital * np.cumprod(1 + rd[en]))
        cierre = sim.column("close").to_numpy()
        dia_sim = m.calendario.dia(ts_sim)
        ultimo = np.r_[np.flatnonzero(dia_sim[1:] != dia_sim[:-1]), len(dia_sim) - 1]
        curvas_px.append(cierre[ultimo])
        pruebas.append(
            Prueba(
                hash_logica=hash_logica(grafo),
                hash_familia=hash_familia(grafo),
                dataset_id=dataset_id,
                simbolo=simbolo,
                timeframe=tf,
                tramo="simulado",
                desde=ts_a_iso(inicio),
                hasta=ts_a_iso(fin),
                tipo="montecarlo",
                params=params_de(grafo) | _params_vision(cfg) | {"vision.camino": k},
                costes_hash=costes_de(ficha, c).hash,
                semilla=semilla,
                metricas={
                    "n": met.operaciones,
                    "neto": met.neto,
                    "max_dd_pct": met.max_dd_pct,
                    "sharpe": met.sharpe,
                },
                manifiesto_ruta=manifiesto_ruta,
            )
        )
    registro.registrar_varias(pruebas)
    ts_pre = pre.column("ts").to_numpy()
    cal = Calendario(ficha.zona_sesion, ficha.cierre_diario)
    dia_pre = cal.dia(ts_pre)
    ult = np.r_[np.flatnonzero(dia_pre[1:] != dia_pre[:-1]), len(dia_pre) - 1]
    ult = ult[ts_pre[ult] >= ts_pre[-1] - 365 * DIA_NS]
    cierres = pre.column("close").to_numpy()
    return ResultadoEstres(
        modelo=cfg.modelo,
        caminos=cfg.caminos,
        horizonte_dias=cfg.horizonte_dias,
        netos=np.array(netos),
        dd_pct=np.array(dds),
        sharpes=np.array(sharpes),
        operaciones=np.array(ops),
        bandas_equity=_bandas(curvas_eq),
        bandas_precio=_bandas(curvas_px),
        historico=[[int(ts_pre[i] // 10**6), float(cierres[i])] for i in ult],
        inicio_ns=inicio,
    )


# --- diseñar sobre el futuro proyectado -------------------------------------------


def disenar(
    grafo: Grafo,
    tabla: pa.Table,
    *,
    simbolo: str,
    ficha: FichaSimbolo,
    tf_base: str,
    tf: str,
    registro: Registro,
    config: ConfigVision | None = None,
    optimizacion: ConfigOptimizacion | None = None,
    objetivo: Objetivo | None = None,
    semilla: int = 0,
    motor: Config | None = None,
    dataset_id: str = "sintetico",
    manifiesto_ruta: str = "resultados/estres/manifest.json",
    conversion: SerieConversion | None = None,
) -> ResultadoOptimizacion:
    """Optimiza con la mediana del objetivo sobre los caminos. Cada combinación suma a la N
    (tramo `simulado`), y lo elegido tiene que pasar después la suite con datos reales."""
    cfg = config or ConfigVision(caminos=20)
    opt = optimizacion or ConfigOptimizacion(metodo="auto")
    obj = objetivo or Objetivo()
    c = motor or Config()
    pre, corte = _antes_del_corte(tabla, registro, simbolo, tf_base)
    conv = conversion.hasta(corte) if conversion else None
    h = Historia.desde_tabla(pre, ficha, tf_base)
    caminos = [camino(h, cfg, np.random.default_rng([semilla, 10, k])) for k in range(cfg.caminos)]
    e = Espacio.desde_grafo(grafo)
    evaluadores = [
        EvaluadorBacktest(Tarea(grafo, t, tf_base, tf, ficha, c, obj, conv), 1) for t in caminos
    ]

    def evaluar(idxs: list[Indice]) -> list[Evaluado]:
        por_camino = [ev(idxs) for ev in evaluadores]
        out = []
        for j, idx in enumerate(idxs):
            notas = np.array([pc[j].puntuacion for pc in por_camino])
            netos = np.array([pc[j].metricas.get("neto", 0.0) or 0.0 for pc in por_camino])
            out.append(
                Evaluado(
                    idx=idx,
                    valores=e.valores(idx),
                    puntuacion=float(np.median(notas)),
                    rentable=bool(np.median(netos) > 0),
                    metricas={
                        "puntuacion_mediana": float(np.median(notas)),
                        "puntuacion_p10": float(np.percentile(notas, 10)),
                        "neto_mediano": float(np.median(netos)),
                        "caminos": len(caminos),
                    },
                )
            )
        return out

    try:
        r = optimizar(e, evaluar, opt, semilla)
    finally:
        for ev in evaluadores:
            ev.cerrar()
    ts0 = caminos[0].column("ts").to_numpy()
    pruebas = [
        Prueba(
            hash_logica=hash_logica(e.aplicar(grafo, idx)),
            hash_familia=hash_familia(grafo),
            dataset_id=dataset_id,
            simbolo=simbolo,
            timeframe=tf,
            tramo="simulado",
            desde=ts_a_iso(int(ts0[0])),
            hasta=ts_a_iso(int(ts0[-1]) + TF_NS[tf_base]),
            tipo="optimizacion",
            params=params_de(e.aplicar(grafo, idx)) | _params_vision(cfg),
            costes_hash=costes_de(ficha, c).hash,
            semilla=semilla,
            metricas=ev.metricas | {"puntuacion": ev.puntuacion},
            manifiesto_ruta=manifiesto_ruta,
        )
        for idx, ev in r.evaluados.items()
    ]
    registro.registrar_varias(pruebas)
    return r
