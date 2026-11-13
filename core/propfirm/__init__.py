"""Módulo prop firm (spec §12, plan de la fase 6, §1).

Un **perfil** recoge las reglas de un challenge, que Adrián copia de la web de cada empresa (no
hay reglas de empresas reales precargadas, porque cambian). La **simulación** remuestrea por
bloques de días los resultados diarios de la estrategia (su tramo de prueba, antes del holdout) y
repite el challenge muchas veces: probabilidad de pasar, de violar cada regla y días hasta el
objetivo. El **ajuste** prueba varios riesgos por operación y el **coste por pase** compara las
tarifas de los intentos con el primer pago esperado.

Simplificaciones, que el informe dice:
- Cada día parte de la equity con que cerró el anterior y lo que mueve escala con el riesgo
  (sin el redondeo del lote; el ajuste se confirma luego con el motor real).
- Lo peor y lo mejor del día son los de la equity al cierre de cada barra de la estrategia.
- Las reglas de fin de semana y de noticias no se simulan: se comprueban sobre las operaciones.
"""

from dataclasses import dataclass, field
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Fase(_Modelo):
    objetivo_pct: float = Field(gt=0, le=100, description="Beneficio objetivo, en % del capital")
    dias_min: int = Field(default=0, ge=0, description="Días operados mínimos")
    dias_max: int = Field(default=0, ge=0, description="Días de calendario máximos; 0: sin límite")

    @property
    def dias_habiles_max(self) -> int:
        """Los días de calendario en días del bróker (5 de cada 7)."""
        return max(1, round(self.dias_max * 5 / 7)) if self.dias_max else 0


class PerfilProp(_Modelo):
    nombre: str = Field(min_length=1)
    capital: float = Field(gt=0)
    fases: list[Fase] = Field(min_length=1, max_length=3)
    perdida_diaria_pct: float = Field(default=0.0, ge=0, le=100, description="0: sin regla")
    diaria_sobre: Literal["inicial", "inicio_dia"] = "inicial"
    perdida_total_pct: float = Field(default=0.0, ge=0, le=100, description="0: sin regla")
    total_tipo: Literal["fija", "trailing_intradia", "trailing_cierre"] = "fija"
    consistencia_pct: float = Field(
        default=0.0,
        ge=0,
        le=100,
        description="Ningún día por encima de este % del beneficio; 0: sin regla",
    )
    fin_de_semana: bool = Field(
        default=False, description="Prohibido mantener posiciones el fin de semana"
    )
    noticias: bool = Field(default=False, description="Prohibido operar alrededor de las noticias")
    noticias_minutos: int = Field(
        default=2,
        ge=0,
        le=240,
        description="Minutos antes y después de cada noticia de alta importancia",
    )
    apalancamiento: float = Field(default=100.0, gt=0)
    tarifa: float = Field(default=0.0, ge=0, description="Precio de cada intento")
    reparto_pct: float = Field(
        default=80.0, ge=0, le=100, description="Parte del beneficio para el operador"
    )
    dias_primer_pago: int = Field(
        default=30, ge=1, description="Días de cuenta financiada hasta el primer pago"
    )

    @model_validator(mode="after")
    def _limites(self) -> PerfilProp:
        if self.perdida_diaria_pct == 0 and self.perdida_total_pct == 0:
            raise ValueError("el perfil necesita al menos una regla de pérdida")
        return self


@dataclass(frozen=True)
class Dias:
    """Los días del bróker del tramo, en dinero a riesgo base: lo que movió cada día al cierre y
    lo peor y lo mejor de su equity, todo respecto a la equity con que empezó el día."""

    cierre: np.ndarray
    minimo: np.ndarray
    maximo: np.ndarray
    operado: np.ndarray  # hubo alguna operación abierta o cerrada ese día
    capital: float

    @property
    def n(self) -> int:
        return len(self.cierre)


def dias_de(equity: np.ndarray, dia: np.ndarray, operado: np.ndarray, capital: float) -> Dias:
    """Agrupa la equity al cierre de cada barra por día del bróker. `operado`: por barra.

    Cada día va como fracción de la equity con que empezó (revisión del cierre de la fase 6a):
    con el riesgo en % de la equity, el día se escala con la cuenta simulada, no con la real."""
    if len(equity) == 0:
        raise ValueError("no hay barras en el tramo")
    cambios = np.flatnonzero(np.diff(dia)) + 1
    inicios = np.r_[0, cambios]
    fines = np.r_[cambios, len(dia)]
    cierre, minimo, maximo, op = [], [], [], []
    previo = capital
    for a, b in zip(inicios, fines, strict=True):
        tramo = equity[a:b]
        cierre.append(tramo[-1] / previo - 1.0)
        minimo.append(min(tramo.min() / previo - 1.0, 0.0))
        maximo.append(max(tramo.max() / previo - 1.0, 0.0))
        op.append(bool(operado[a:b].any()))
        previo = tramo[-1]
    return Dias(np.array(cierre), np.array(minimo), np.array(maximo), np.array(op), capital)


def ids_de_dias(dia: np.ndarray) -> np.ndarray:
    """El día del bróker de cada día de `dias_de`, en el mismo orden."""
    d = np.asarray(dia)
    if len(d) == 0:
        return d
    out: np.ndarray = d[np.r_[0, np.flatnonzero(np.diff(d)) + 1]]
    return out


def juntar_dias(partes: list[tuple[np.ndarray, Dias]]) -> tuple[np.ndarray, Dias]:
    """Varias estrategias en la misma cuenta (plan de la fase 12, §3), en los días que tienen
    todas. Lo que mueve cada día al cierre se suma; lo peor y lo mejor del día también, como si
    coincidieran: es lo prudente (el mínimo real de la suma nunca es peor que la suma de los
    mínimos). Cada parte va como fracción de la equity de su cuenta, con el mismo capital."""
    if not partes:
        raise ValueError("no hay estrategias que juntar")
    comunes = partes[0][0]
    for ids, _ in partes[1:]:
        comunes = np.intersect1d(comunes, ids)
    if len(comunes) == 0:
        raise ValueError("las estrategias no tienen días en común")
    cierre = np.zeros(len(comunes))
    minimo = np.zeros(len(comunes))
    maximo = np.zeros(len(comunes))
    operado = np.zeros(len(comunes), bool)
    for ids, d in partes:
        k = np.searchsorted(ids, comunes)
        cierre += d.cierre[k]
        minimo += d.minimo[k]
        maximo += d.maximo[k]
        operado |= d.operado[k]
    return comunes, Dias(cierre, minimo, maximo, operado, partes[0][1].capital)


@dataclass
class ResultadoSim:
    simulaciones: int
    factor_riesgo: float
    p_pasar: float
    p_violar: dict[str, float]  # por regla: diaria, total, tiempo
    p_sin_terminar: float
    dias_pasar: dict[str, float]  # mediana y cuartiles, de las que pasan
    pago_medio: float  # el primer pago esperado de las que pasan (0 si se viola la cuenta)
    intentos_medios: float | None
    coste_por_pase: float | None
    avisos: list[str] = field(default_factory=list)


MAX_DIAS_SIN_LIMITE = 250


def _muestras(
    n_dias: int, largo: int, sims: int, bloque: int, rng: np.random.Generator
) -> np.ndarray:
    """Índices de días por bloques de `bloque` días seguidos (conserva rachas y autocorrelación)."""
    bloques = -(-largo // bloque)
    inicio = rng.integers(0, max(n_dias - bloque + 1, 1), (sims, bloques))
    idx = (inicio[:, :, None] + np.arange(bloque)[None, None, :]).reshape(sims, -1)[:, :largo]
    out: np.ndarray = np.minimum(idx, n_dias - 1)
    return out


def _fase(
    d: Dias,
    perfil: PerfilProp,
    objetivo_pct: float,
    dias_min: int,
    dias_max: int,
    factor: float,
    idx: np.ndarray,
    exigir_objetivo: bool,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Una fase sobre los días `idx` [sims, largo]. Devuelve el estado de cada simulación
    (0 sin terminar, 1 pasa, 2 diaria, 3 total, 4 tiempo), el día en que terminó y el beneficio
    final."""
    sims, largo = idx.shape
    cap = perfil.capital
    eq = np.full(sims, cap)
    hwm = np.full(sims, cap)
    estado = np.zeros(sims, np.int64)
    dia_fin = np.full(sims, largo)
    operados = np.zeros(sims, np.int64)
    mejor_dia = np.zeros(sims)
    diaria = perfil.perdida_diaria_pct / 100.0
    total = perfil.perdida_total_pct / 100.0
    for k in range(largo):
        vivas = estado == 0
        if not vivas.any():
            break
        j = idx[:, k]
        inicio = eq.copy()
        bajo = inicio * (1.0 + factor * d.minimo[j])
        alto = inicio * (1.0 + factor * d.maximo[j])
        cierre = inicio * (1.0 + factor * d.cierre[j])
        if diaria > 0:
            base = cap if perfil.diaria_sobre == "inicial" else inicio
            v = vivas & (inicio - bajo >= base * diaria)
            estado[v], dia_fin[v] = 2, k
            vivas &= ~v
        if total > 0:
            if perfil.total_tipo == "trailing_intradia":
                # Lo mejor del día antes que lo peor: lo más estricto, sin el orden real.
                hwm = np.maximum(hwm, alto)
            if perfil.total_tipo == "fija":
                suelo = np.full(sims, cap * (1 - total))
            else:
                # El trailing sube con el máximo y se queda en el capital inicial, como suele.
                suelo = np.minimum(hwm - cap * total, cap)
            v = vivas & (bajo <= suelo)
            estado[v], dia_fin[v] = 3, k
            vivas &= ~v
            if perfil.total_tipo == "trailing_cierre":
                hwm = np.maximum(hwm, cierre)
        eq = np.where(vivas, cierre, eq)
        operados += vivas & d.operado[j]
        mejor_dia = np.where(vivas, np.maximum(mejor_dia, cierre - inicio), mejor_dia)
        if exigir_objetivo:
            beneficio = eq - cap
            ok = vivas & (beneficio >= cap * objetivo_pct / 100.0) & (operados >= dias_min)
            if perfil.consistencia_pct > 0:
                ok &= mejor_dia <= beneficio * perfil.consistencia_pct / 100.0
            estado[ok], dia_fin[ok] = 1, k
            vivas &= ~ok
        if dias_max and k + 1 >= dias_max:
            v = vivas
            estado[v], dia_fin[v] = (4 if exigir_objetivo else 1), k
    return estado, dia_fin, eq - cap


def simular(
    d: Dias,
    perfil: PerfilProp,
    *,
    factor_riesgo: float = 1.0,
    simulaciones: int = 5000,
    bloque: int = 5,
    semilla: int = 0,
) -> ResultadoSim:
    """El challenge entero (todas sus fases) y la primera etapa financiada, `simulaciones` veces."""
    if d.n < 20:
        raise ValueError("hacen falta al menos 20 días para remuestrear el challenge")
    rng = np.random.default_rng(semilla)
    vivas = np.ones(simulaciones, bool)
    dias_totales = np.zeros(simulaciones)  # días del bróker hasta pasar
    fallo = np.zeros(simulaciones, np.int64)
    for f in perfil.fases:
        largo = f.dias_habiles_max or MAX_DIAS_SIN_LIMITE
        idx = _muestras(d.n, largo, simulaciones, bloque, rng)
        estado, fin, _ = _fase(
            d, perfil, f.objetivo_pct, f.dias_min, f.dias_habiles_max, factor_riesgo, idx, True
        )
        pasa = vivas & (estado == 1)
        fallo = np.where(vivas & (estado != 1), estado, fallo)
        dias_totales = np.where(vivas, dias_totales + fin + 1, dias_totales)
        vivas = pasa
    # La cuenta financiada: las mismas reglas de pérdida, sin objetivo, hasta el primer pago.
    habiles = max(1, round(perfil.dias_primer_pago * 5 / 7))
    idx = _muestras(d.n, habiles, simulaciones, bloque, rng)
    estado, _, beneficio = _fase(d, perfil, 0.0, 0, habiles, factor_riesgo, idx, False)
    pago = np.where(
        vivas & (estado == 1), np.maximum(beneficio, 0.0) * perfil.reparto_pct / 100.0, 0.0
    )
    p = float(vivas.mean())
    nombres = {2: "diaria", 3: "total", 4: "tiempo"}
    dias_ok = dias_totales[vivas]
    intentos = 1.0 / p if p > 0 else None
    avisos = []
    if perfil.fin_de_semana:
        avisos.append(
            "La regla del fin de semana no se simula: se comprueba sobre las operaciones."
        )
    if perfil.noticias:
        avisos.append("La regla de noticias no se simula: se comprueba sobre las operaciones.")
    return ResultadoSim(
        simulaciones=simulaciones,
        factor_riesgo=factor_riesgo,
        p_pasar=p,
        p_violar={n: float((fallo == k).mean()) for k, n in nombres.items()},
        p_sin_terminar=float(((fallo == 0) & ~vivas).mean()),
        dias_pasar=(
            {
                "mediana": float(np.median(dias_ok)),
                "p25": float(np.percentile(dias_ok, 25)),
                "p75": float(np.percentile(dias_ok, 75)),
            }
            if len(dias_ok)
            else {}
        ),
        pago_medio=float(pago[vivas].mean()) if vivas.any() else 0.0,
        intentos_medios=intentos,
        coste_por_pase=intentos * perfil.tarifa if intentos is not None else None,
        avisos=avisos,
    )


def ajustar(
    d: Dias,
    perfil: PerfilProp,
    factores: list[float],
    *,
    simulaciones: int = 5000,
    bloque: int = 5,
    semilla: int = 0,
) -> list[ResultadoSim]:
    """La simulación con cada factor de riesgo, con la misma semilla para todos (comparables).
    El mejor: la mayor probabilidad de pasar y, a igualdad, la menor de violar."""
    return [
        simular(
            d, perfil, factor_riesgo=f, simulaciones=simulaciones, bloque=bloque, semilla=semilla
        )
        for f in factores
    ]


def mejor(resultados: list[ResultadoSim]) -> ResultadoSim:
    return max(
        resultados,
        key=lambda r: (round(r.p_pasar, 4), -round(sum(r.p_violar.values()), 4), -r.factor_riesgo),
    )
