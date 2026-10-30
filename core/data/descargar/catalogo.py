"""Catálogo de mercados a descargar (`catalogo_mercados.json`, ADR-0023).

Lo genera `scripts/generar_catalogo.py` desde Dukascopy y Binance. Cada mercado lleva su
fuente, su código en la fuente, su clase, su prioridad (1: los siete que ya hay en el
almacén; 2: los ~44 del plan Elite de StratOS; 3: el resto) y desde cuándo hay velas M1.
"""

import json
from datetime import date
from importlib import resources
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Mercado(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    simbolo: str = Field(pattern=r"^[A-Z0-9][A-Z0-9._]{0,31}$")
    fuente: Literal["dukascopy", "binance"]
    codigo: str
    clase: Literal["forex", "metal", "indice", "materia_prima", "cripto", "accion", "etf"]
    prioridad: Literal[1, 2, 3]
    descripcion: str
    escala: int | None = None  # decimales del precio en Dukascopy (divisor 10^escala)
    pip: float | None = None
    zona_horaria: str | None = None
    desde: str  # AAAA-MM-DD (Dukascopy) o AAAA-MM (Binance)

    def primer_dia(self) -> date:
        partes = [int(x) for x in self.desde.split("-")]
        return date(partes[0], partes[1], partes[2] if len(partes) > 2 else 1)


class Catalogo(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    version: Literal[1]
    generado: str
    nota: str
    mercados: list[Mercado]


def cargar(ruta: Path | None = None) -> Catalogo:
    if ruta is None:
        texto = (
            resources.files("core.data.descargar")
            .joinpath("catalogo_mercados.json")
            .read_text(encoding="utf-8")
        )
    else:
        texto = Path(ruta).read_text(encoding="utf-8")
    catalogo = Catalogo.model_validate(json.loads(texto))
    simbolos = [m.simbolo for m in catalogo.mercados]
    if len(set(simbolos)) != len(simbolos):
        raise ValueError("el catálogo tiene símbolos repetidos")
    return catalogo


def buscar(catalogo: Catalogo, simbolo: str, fuente: str | None = None) -> Mercado:
    for m in catalogo.mercados:
        if m.simbolo == simbolo.upper() and (fuente is None or m.fuente == fuente):
            return m
    raise KeyError(f"{simbolo} no está en el catálogo" + (f" de {fuente}" if fuente else ""))


def seleccionar(
    catalogo: Catalogo, *, prioridad_max: int = 3, fuente: str | None = None
) -> list[Mercado]:
    """Mercados de prioridad ≤ `prioridad_max`, en orden de prioridad."""
    lista = [
        m
        for m in catalogo.mercados
        if m.prioridad <= prioridad_max and (fuente is None or m.fuente == fuente)
    ]
    return sorted(lista, key=lambda m: m.prioridad)  # estable: respeta el orden del JSON
