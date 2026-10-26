"""Ficha de símbolo: punto, contrato, lotes, costes y sesiones (docs/datos.md).

Las fichas también se versionan con `vigente_desde`. Las de ejemplo (XAUUSD y EURUSD)
están en `core/data/fichas/`, con `fuente_ficha="manual"` hasta que haya broker.
"""

import hashlib
import json
import math
from datetime import date
from importlib import resources
from pathlib import Path
from typing import Literal, Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Dia = Literal["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
PATRON_HORA = r"^([01][0-9]|2[0-3]):[0-5][0-9]$"
PATRON_HORA_FIN = r"^(([01][0-9]|2[0-3]):[0-5][0-9]|24:00)$"
PATRON_DIVISA = r"^[A-Z]{3}$"


def _es_multiplo(x: float, paso: float) -> bool:
    k = x / paso
    return math.isclose(k, round(k), rel_tol=0.0, abs_tol=1e-9)


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)


class Sesion(_Modelo):
    """Tramo de cotización en la zona de la ficha. "24:00" cierra el día."""

    dias: list[Dia] = Field(min_length=1)
    desde: str = Field(pattern=PATRON_HORA)
    hasta: str = Field(pattern=PATRON_HORA_FIN)

    @model_validator(mode="after")
    def _ordenada(self) -> Self:
        if self.desde >= self.hasta:
            raise ValueError(f"sesión {self.desde}-{self.hasta}: el inicio debe ir antes del fin")
        return self


class FichaSimbolo(_Modelo):
    simbolo: str = Field(pattern=r"^[A-Z0-9][A-Z0-9._]{0,31}$")
    fuente_ficha: str = Field(pattern=r"^(manual|mt5:[a-z0-9_.-]+)$")
    clase: Literal["forex", "metal", "indice", "materia_prima", "cripto", "accion", "etf"]
    punto: float = Field(gt=0)  # 0.01 en XAUUSD, 0.00001 en EURUSD
    digitos: int = Field(ge=0, le=10)
    contrato: float = Field(gt=0)  # unidades por lote (100 oz, 100.000 EUR...)
    divisa_base: str | None = Field(default=None, pattern=PATRON_DIVISA)
    divisa_beneficio: str = Field(pattern=PATRON_DIVISA)
    lote_min: float = Field(gt=0)
    lote_max: float = Field(gt=0)
    lote_paso: float = Field(gt=0)
    stops_nivel_min_puntos: int = Field(ge=0)
    # puntos: swap en puntos por lote y noche; dinero_por_lote: en divisa de beneficio
    # por lote y noche; pct_anual: % anual del nominal, prorrateado por noche.
    swap_modo: Literal["puntos", "dinero_por_lote", "pct_anual"]
    swap_largo: float
    swap_corto: float
    triple_swap_dia: Literal["lunes", "martes", "miercoles", "jueves", "viernes"]
    # por_lote_ida_vuelta: dinero por lote, entrada + salida; pct_nominal_ida_vuelta: % del
    # nominal (0.005 = 0,005 %), entrada + salida.
    comision_modo: Literal["por_lote_ida_vuelta", "pct_nominal_ida_vuelta", "ninguna"]
    comision: float = Field(ge=0)
    zona_sesion: str  # "America/New_York"
    sesiones: list[Sesion] = Field(min_length=1)  # días y horas de cotización en esa zona
    cierre_diario: str = Field(default="17:00", pattern=PATRON_HORA)  # en zona_sesion (§4)
    apalancamiento: float | None = Field(default=None, gt=0)
    vigente_desde: date
    nota: str | None = None

    @field_validator("zona_sesion")
    @classmethod
    def _zona_existe(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError) as e:
            raise ValueError(f"zona horaria desconocida: {v!r}") from e
        return v

    @model_validator(mode="after")
    def _coherente(self) -> Self:
        if not math.isclose(self.punto, 10.0**-self.digitos, rel_tol=1e-9):
            raise ValueError(f"punto {self.punto} no cuadra con {self.digitos} dígitos")
        if self.lote_min > self.lote_max:
            raise ValueError(f"lote_min {self.lote_min} mayor que lote_max {self.lote_max}")
        if not _es_multiplo(self.lote_min, self.lote_paso):
            raise ValueError(f"lote_min {self.lote_min} no es múltiplo de lote_paso")
        if self.comision_modo == "ninguna" and self.comision != 0:
            raise ValueError("con comision_modo 'ninguna' la comisión debe ser 0")
        return self


def hash_ficha(ficha: FichaSimbolo) -> str:
    texto = json.dumps(
        ficha.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def cargar_ficha(ruta: Path) -> FichaSimbolo:
    return FichaSimbolo.model_validate_json(ruta.read_text(encoding="utf-8"))


def fichas_ejemplo() -> dict[str, FichaSimbolo]:
    """Fichas de ejemplo (costes de las notas 76 y 86 del vault, provisionales)."""
    fichas = {}
    for f in sorted(resources.files("core.data").joinpath("fichas").iterdir(), key=str):
        if f.name.endswith(".json"):
            ficha = FichaSimbolo.model_validate_json(f.read_text(encoding="utf-8"))
            fichas[ficha.simbolo] = ficha
    return fichas
