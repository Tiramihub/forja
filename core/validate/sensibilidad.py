"""Capa 4 de la suite (§9, ADR-0004): sensibilidad de parámetros.

- **Qué se mueve.** Cada parámetro optimizable, o todos los numéricos (menos el riesgo) si no
  hay optimizables. **Cambio (ADR-0055):** nunca las coordenadas de `filtro.calendario` (la hora,
  el día o el mes): son etiquetas, no medidas. Mover las 14 un 20 % da las 11 o las 17, que es otra
  hipótesis (y ya cuenta en la N), no una variante de la misma.
- **Uno a uno** a ±5, ±10 y ±20 %.
- **Al azar, todos a la vez:** 200 combinaciones dentro de ±10 % y otras 200 dentro de ±20 %.
- **Redondeo.** Cada valor se lleva a la rejilla del parámetro (`min + k·paso`, o entero). Si
  el movimiento uno a uno se queda en el mismo valor, se fuerza a un paso (ADR-0004: «en los
  enteros pequeños, el ±20 % se redondea a al menos ±1 paso»). Nunca se sale del rango.
- **Medida.** El % de variantes que siguen pasando el embudo (sin el walk-forward, que es
  de la estrategia, no de cada variante). Robusto exige ≥ 70 % a ±20 %.

Cada variante queda en el registro como prueba de robustez: no suma a la N (ADR-0015).
"""

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np

from core.graph.catalogo import CATALOGO, Catalogo
from core.graph.esquema import Grafo, ParamNumerico
from core.optimize.espacio import DECIMALES, Indice, Valor
from core.validate.config import ConfigSensibilidad, Umbrales
from core.validate.contexto import Contexto
from core.validate.embudo import embudo

# Coordenadas de calendario: no se mueven (ADR-0055).
ETIQUETAS = frozenset({("filtro.calendario", "desde"), ("filtro.calendario", "hasta")})


@dataclass(frozen=True)
class Parametro:
    nodo: str
    param: str
    valor: float
    entero: bool
    minimo: float
    maximo: float
    paso: float | None
    origen: float  # el min de la rejilla, si la hay

    @property
    def clave(self) -> str:
        return f"{self.nodo}.{self.param}"

    def redondear(self, v: float) -> Valor:
        if self.paso is not None:
            v = self.origen + round((v - self.origen) / self.paso) * self.paso
        v = min(max(v, self.minimo), self.maximo)
        if self.entero:
            return round(v)
        return float(round(v, DECIMALES))

    def un_paso(self) -> float:
        return (
            self.paso if self.paso is not None else 1.0 if self.entero else abs(self.valor) * 0.01
        )


def parametros(grafo: Grafo, catalogo: Catalogo = CATALOGO) -> list[Parametro]:
    todos: list[tuple[Parametro, bool]] = []
    for n in grafo.nodos:
        tipo = catalogo.obtener(n.tipo)
        if tipo.categoria == "riesgo":
            continue
        for nombre, p in n.params.items():
            e = tipo.params[nombre]
            if not isinstance(p, ParamNumerico) or e.tipo == "opcion":
                continue
            if (n.tipo, nombre) in ETIQUETAS:
                continue
            minimo = p.min if p.min is not None else (e.min if e.min is not None else -math.inf)
            maximo = p.max if p.max is not None else (e.max if e.max is not None else math.inf)
            par = Parametro(
                n.id,
                nombre,
                float(p.valor),
                e.tipo == "int",
                float(minimo),
                float(maximo),
                None if p.paso is None else float(p.paso),
                float(p.min) if p.min is not None else 0.0,
            )
            todos.append((par, p.optimizable))
    optimizables = [p for p, opt in todos if opt]
    elegidos = optimizables or [p for p, _ in todos]
    return sorted(elegidos, key=lambda p: p.clave)


@dataclass(frozen=True)
class Variante:
    nivel: str  # "5", "10", "20": el radio en %
    param: str | None  # el parámetro movido (None en las de azar)
    valores: dict[str, Valor]


def variantes(
    ps: list[Parametro], cfg: ConfigSensibilidad, rng: np.random.Generator
) -> list[Variante]:
    base: dict[str, Valor] = {p.clave: p.redondear(p.valor) for p in ps}
    out: list[Variante] = []
    vistas: set[tuple[str, tuple[Valor, ...]]] = set()

    def poner(nivel: str, param: str | None, valores: dict[str, Valor]) -> None:
        firma = (nivel, tuple(valores.values()))
        if valores != base and firma not in vistas:
            vistas.add(firma)
            out.append(Variante(nivel, param, valores))

    for nivel in cfg.niveles_pct:
        for p in ps:
            for signo in (-1, 1):
                v = p.redondear(p.valor * (1 + signo * nivel / 100))
                if v == base[p.clave]:
                    v = p.redondear(p.valor + signo * p.un_paso())
                poner(f"{nivel:g}", p.clave, base | {p.clave: v})
    for radio in cfg.radios_aleatorios_pct:
        for _ in range(cfg.aleatorias):
            s = rng.uniform(-radio / 100, radio / 100, len(ps))
            poner(
                f"{radio:g}",
                None,
                {p.clave: p.redondear(p.valor * (1 + x)) for p, x in zip(ps, s, strict=True)},
            )
    return out


def con_valores(grafo: Grafo, valores: dict[str, Valor]) -> Grafo:
    nodos = []
    for n in grafo.nodos:
        params = {
            k: p.model_copy(update={"valor": valores[f"{n.id}.{k}"]})
            if f"{n.id}.{k}" in valores
            else p
            for k, p in n.params.items()
        }
        nodos.append(n.model_copy(update={"params": params}))
    return grafo.model_copy(update={"nodos": nodos})


@dataclass(frozen=True)
class VarianteEvaluada:
    variante: Variante
    pasa: bool
    primer_fallo: str | None
    sharpe_oos: float | None
    neto: float


@dataclass
class ResultadoSensibilidad:
    parametros: list[str]
    variantes: list[VarianteEvaluada]
    pct: dict[str, float]  # % que pasa el embudo por radio
    clase: Literal["robusto", "moderado", "fragil", "no_aplica"]


def sensibilidad(
    ctx: Contexto, idx: Indice, cfg: ConfigSensibilidad, umbrales: Umbrales, semilla: int
) -> ResultadoSensibilidad:
    grafo = ctx.grafo_de(idx)
    ps = parametros(grafo)
    if not ps:
        return ResultadoSensibilidad([], [], {}, "no_aplica")
    rng = np.random.default_rng([semilla, 4])
    evaluadas: list[VarianteEvaluada] = []
    pruebas = []
    for v in variantes(ps, cfg, rng):
        g = con_valores(grafo, v.valores)
        ej = ctx.ejecutar_grafo(g, ctx.desde, ctx.fin)
        is_, oos, total = ctx.tramos(ej)
        e = embudo(is_, oos, total, None, umbrales)
        evaluadas.append(VarianteEvaluada(v, e.superado, e.primer_fallo, oos.sharpe, total.neto))
        pruebas.append(ctx.prueba(g, "sensibilidad", total))
    ctx.registro.registrar_varias(pruebas)
    pct: dict[str, float] = {}
    for nivel in cfg.niveles_pct:
        clave = f"{nivel:g}"
        del_nivel = [x for x in evaluadas if x.variante.nivel == clave]
        pct[clave] = 100.0 * sum(x.pasa for x in del_nivel) / len(del_nivel) if del_nivel else 0.0
    exigido = pct.get(f"{max(cfg.niveles_pct):g}", 0.0)
    clase: Literal["robusto", "moderado", "fragil"] = (
        "robusto"
        if exigido >= cfg.robusto_pct
        else "moderado"
        if exigido >= cfg.moderado_pct
        else "fragil"
    )
    return ResultadoSensibilidad([p.clave for p in ps], evaluadas, pct, clase)
