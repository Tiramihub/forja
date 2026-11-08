"""Huella del bot (ADR-0019; plan de la Fase 4, §6): su perfil por los nodos que usa, el Hurst del
activo y si los dos van en el mismo sentido.

**No es un backtest:** no mira ninguna operación ni ningún resultado. Describe la estrategia y el
activo para filtrar la biblioteca y avisar de combinaciones a contrapelo; no dice si algo gana.
El Hurst lo calcula quien llama, con las barras anteriores al corte del holdout (ADR-0037).
"""

from collections import Counter
from dataclasses import dataclass, field
from typing import Literal

from core.graph.esquema import Grafo
from core.graph.salud import Estilo, estilo
from core.graph.validar import partir_referencia
from core.metrics.hurst import Hurst, perfil_hurst

Perfil = Literal["tendencia", "reversion", "mixto", "sin_perfil"]
Compatibilidad = Literal["a_favor", "en_contra", "neutra", "sin_lectura"]

AVISO = (
    "La huella no es un backtest: describe la estrategia y el activo, no dice si la estrategia "
    "gana. Forja no promete rentabilidad."
)

# Nodos que siguen el movimiento: rupturas, filtros de tendencia y salidas que lo acompañan.
TENDENCIA = frozenset(
    {
        "indicador.adx",
        "indicador.sar",
        "indicador.supertrend",
        "indicador.macd",
        "nivel.maximo_n",
        "nivel.minimo_n",
        "nivel.dia",
        "nivel.rango_dias",
        "orden.stop",
        "salida.trailing_atr",
    }
)
# Nodos que apuestan por la vuelta: osciladores en extremos, bandas y órdenes a favor del rebote.
REVERSION = frozenset(
    {
        "indicador.rsi",
        "indicador.estocastico",
        "indicador.cci",
        "indicador.bollinger",
        "orden.limite",
    }
)
MEDIAS = frozenset(
    {
        "indicador.sma",
        "indicador.ema",
        "indicador.smma",
        "indicador.lwma",
        "indicador.dema",
        "indicador.tema",
    }
)
CRUCES = frozenset({"logica.cruza_arriba", "logica.cruza_abajo"})


@dataclass(frozen=True)
class Huella:
    perfil: Perfil
    votos: dict[str, list[str]]  # "tendencia" / "reversion" → nodos que lo indican
    estilo: Estilo
    timeframe: str
    hurst: float | None = None
    perfil_activo: str | None = None  # tendencia, reversion o aleatorio, por el Hurst
    compatibilidad: Compatibilidad = "sin_lectura"
    explicacion: str = ""
    aviso: str = AVISO
    notas: list[str] = field(default_factory=list)


def perfil_de(grafo: Grafo) -> tuple[Perfil, dict[str, list[str]]]:
    """Por mayoría de los nodos de cada familia. Un cruce con una media cuenta como tendencia."""
    tipos = {n.id: n.tipo for n in grafo.nodos}
    votos: dict[str, list[str]] = {"tendencia": [], "reversion": []}
    for n in sorted(grafo.nodos, key=lambda x: x.id):
        if n.tipo in TENDENCIA:
            votos["tendencia"].append(n.id)
        elif n.tipo in REVERSION:
            votos["reversion"].append(n.id)
        elif n.tipo in CRUCES:
            origenes = [(partir_referencia(r) or ("",))[0] for r in n.entradas.values()]
            if any(tipos.get(o) in MEDIAS for o in origenes):
                votos["tendencia"].append(n.id)
    c = Counter({k: len(v) for k, v in votos.items()})
    if c["tendencia"] == c["reversion"]:
        return ("sin_perfil" if c["tendencia"] == 0 else "mixto"), votos
    return ("tendencia" if c["tendencia"] > c["reversion"] else "reversion"), votos


def huella(grafo: Grafo, hurst: Hurst | None = None) -> Huella:
    perfil, votos = perfil_de(grafo)
    est = estilo(grafo)
    if hurst is None:
        return Huella(
            perfil, votos, est, grafo.timeframe,
            explicacion="Sin datos del activo: solo el perfil de la estrategia.",
        )  # fmt: skip
    activo = perfil_hurst(hurst.h)
    mueve = "seguir" if activo == "tendencia" else "revertir"
    if perfil in ("mixto", "sin_perfil"):
        compat: Compatibilidad = "sin_lectura"
        texto = "La estrategia no tiene un perfil claro: el Hurst del activo no dice nada de ella."
    elif activo == "aleatorio":
        compat = "neutra"
        texto = (
            f"El activo se comporta casi como un paseo aleatorio en {grafo.timeframe} "
            f"(H = {hurst.h:.2f}): ni ayuda ni estorba a una estrategia de {perfil}."
        )
    elif activo == perfil:
        compat = "a_favor"
        texto = (
            f"Estrategia de {perfil} en un activo que en {grafo.timeframe} tiende a "
            f"{mueve} su movimiento (H = {hurst.h:.2f})."
        )
    else:
        compat = "en_contra"
        texto = (
            f"Estrategia de {perfil} en un activo que en {grafo.timeframe} tiende a "
            f"{mueve} su movimiento (H = {hurst.h:.2f}): "
            "va a contrapelo."
        )
    notas = []
    if hurst.datos < 2000:
        notas.append(f"Hurst con solo {hurst.datos} retornos: tómalo con cautela.")
    return Huella(
        perfil, votos, est, grafo.timeframe,
        hurst=hurst.h, perfil_activo=activo, compatibilidad=compat, explicacion=texto, notas=notas,
    )  # fmt: skip


# Los regímenes (core/regime) en que cada perfil juega a favor: una estrategia de tendencia en
# tendencia; una de reversión en rango tranquilo o en un mercado reversivo. Como la huella, no es un
# backtest: dice si van en el mismo sentido, no si gana.
REGIMENES_FAVORABLES: dict[str, frozenset[str]] = {
    "tendencia": frozenset({"tendencia_alcista", "tendencia_bajista"}),
    "reversion": frozenset({"rango_tranquilo", "reversivo"}),
}
REGIMENES_CONTRARIOS: dict[str, frozenset[str]] = {
    "tendencia": frozenset({"rango_tranquilo", "reversivo"}),
    "reversion": frozenset({"tendencia_alcista", "tendencia_bajista", "choque"}),
}


def compatibilidad_regimen(perfil: str, estado: str | None) -> Compatibilidad:
    """Si el perfil de la estrategia y el régimen del activo van en el mismo sentido."""
    if estado is None or perfil not in REGIMENES_FAVORABLES:
        return "sin_lectura"
    if estado in REGIMENES_FAVORABLES[perfil]:
        return "a_favor"
    if estado in REGIMENES_CONTRARIOS[perfil]:
        return "en_contra"
    return "neutra"
