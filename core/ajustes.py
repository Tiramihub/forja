"""Ajustes de la instalación (§13, pantalla de Ajustes; plan de la Fase 4, paso 7).

Van en `<almacén>/ajustes.json`, junto a los datos que configuran. Son pocos y no cambian ningún
resultado por su cuenta:

- **Ruta de MT5:** la carpeta del terminal (con `terminal64.exe` y `MetaEditor64.exe`). La variable
  de entorno `FORJA_MT5`, si está puesta, manda sobre el fichero; sin ninguna de las dos, la ruta de
  siempre (ADR-0009).
- **Costes por defecto de la interfaz:** el slippage y el capital con que la web lanza un backtest.
  La web los manda como opciones explícitas, así que el CLI no cambia y cada manifiesto guarda los
  que se usaron: la misma entrada sigue dando el mismo resultado. «Sin costes» no puede ser el
  valor por defecto (principio 6): no es un ajuste.

El tema (claro u oscuro) es de cada navegador y no se guarda aquí.
"""

import json
import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from core.engine.motor import SLIPPAGE_VALOR, Config, ModoSlippage

FICHERO = "ajustes.json"
VARIABLE_MT5 = "FORJA_MT5"
MT5_POR_DEFECTO = r"C:\Program Files\MetaTrader 5"


class ErrorAjustes(ValueError):
    pass


class Ajustes(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    version: Literal[1] = 1
    ruta_mt5: str | None = Field(default=None, max_length=500)
    slippage: ModoSlippage = Config().slippage
    slippage_valor: float | None = Field(default=None, ge=0, le=100)
    capital: float = Field(default=Config().capital, gt=0, le=1e12)

    @model_validator(mode="after")
    def _ruta(self) -> Ajustes:
        if self.ruta_mt5 is not None and not self.ruta_mt5.strip():
            raise ValueError("la ruta de MT5 no puede ser solo espacios")
        return self

    def valor_slippage(self) -> float:
        """El valor del slippage: el elegido o el de su modo (`SLIPPAGE_VALOR`)."""
        return SLIPPAGE_VALOR[self.slippage] if self.slippage_valor is None else self.slippage_valor


def leer(raiz: Path) -> Ajustes:
    """Los ajustes del almacén, o los de por defecto si aún no hay fichero."""
    f = Path(raiz) / FICHERO
    if not f.is_file():
        return Ajustes()
    try:
        return Ajustes.model_validate(json.loads(f.read_text(encoding="utf-8")))
    except (ValidationError, json.JSONDecodeError) as e:
        raise ErrorAjustes(f"{f} no es válido: {e}") from e


def guardar(raiz: Path, ajustes: Ajustes) -> Path:
    """Escribe el fichero entero, de una vez (un fichero a medias nunca queda con su nombre)."""
    raiz = Path(raiz)
    raiz.mkdir(parents=True, exist_ok=True)
    f = raiz / FICHERO
    tmp = f.with_suffix(".tmp")
    tmp.write_text(ajustes.model_dump_json(indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, f)
    return f


def ruta_mt5(raiz: Path | None = None, entorno: dict[str, str] | None = None) -> tuple[Path, str]:
    """(carpeta del terminal, de dónde sale: "entorno", "ajustes" o "por_defecto")."""
    entorno = dict(os.environ) if entorno is None else entorno
    if entorno.get(VARIABLE_MT5):
        return Path(entorno[VARIABLE_MT5]), "entorno"
    if raiz is not None:
        a = leer(raiz)
        if a.ruta_mt5:
            return Path(a.ruta_mt5), "ajustes"
    return Path(MT5_POR_DEFECTO), "por_defecto"


def estado_mt5(carpeta: Path) -> dict[str, bool]:
    """Qué hay en la carpeta: el terminal y el MetaEditor. Solo mira si existen."""
    return {
        "terminal": (carpeta / "terminal64.exe").is_file(),
        "metaeditor": (carpeta / "MetaEditor64.exe").is_file(),
    }
