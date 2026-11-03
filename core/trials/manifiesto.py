"""Manifiesto de reproducibilidad: el JSON que acompaña a cada resultado (docs/registro.md).

De un manifiesto se reconstruye la llamada exacta (`argumentos()`), y `verificar()`
comprueba que todo lo que referencia existe y cuadra: dataset, estrategia, ficha, costes
y prueba. La reejecución completa llega con el motor, en la fase 1.
"""

import platform
import shlex
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Self

import numba
import numpy
import polars
from pydantic import BaseModel, ConfigDict, Field, model_validator

import core
from core.canonico import sha256_canonico
from core.data.almacen import Almacen
from core.data.ficha import FichaSimbolo, fichas_ejemplo, hash_ficha
from core.graph.hash import hash_completo, hash_logica
from core.graph.migrar import GrafoInvalido, cargar_fichero
from core.trials.registro import Registro

ValorParam = int | float | str | bool


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)


class Plataforma(_Modelo):
    sistema: str
    arquitectura: str
    python: str
    numpy: str
    numba: str
    polars: str


class RefEstrategia(_Modelo):
    hash_logica: str
    hash_completo: str
    ruta: str  # relativa a la base del proyecto


class RefDataset(_Modelo):
    dataset_id: str
    simbolo: str
    timeframe: str
    desde: str
    hasta: str


class RefConversion(_Modelo):
    """El par que pasó el beneficio a la divisa de la cuenta (ADR-0028)."""

    par: str
    dataset_id: str
    invertida: bool


class RefFicha(_Modelo):
    simbolo: str
    vigente_desde: str
    hash: str


class Costes(_Modelo):
    hash: str  # sha256 de los otros cuatro campos
    spread: str
    comision: str
    swap: str
    slippage: str

    @classmethod
    def crear(cls, *, spread: str, comision: str, swap: str, slippage: str) -> Self:
        campos = {"spread": spread, "comision": comision, "swap": swap, "slippage": slippage}
        return cls(hash=sha256_canonico(campos), **campos)

    @model_validator(mode="after")
    def _hash_cuadra(self) -> Self:
        if self.hash != hash_costes(self):
            raise ValueError("el hash de los costes no cuadra con su contenido")
        return self


def hash_costes(costes: Costes) -> str:
    return sha256_canonico(costes.model_dump(exclude={"hash"}))


def plataforma_actual() -> Plataforma:
    return Plataforma(
        sistema=f"{platform.system()}-{platform.release()}",
        arquitectura=platform.machine(),
        python=platform.python_version(),
        numpy=numpy.__version__,
        numba=numba.__version__,
        polars=polars.__version__,
    )


def _ahora() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class Manifiesto(_Modelo):
    forja_version: str = core.__version__
    motor_version: str = core.MOTOR_VERSION
    creado: str = Field(default_factory=_ahora)
    plataforma: Plataforma = Field(default_factory=plataforma_actual)
    estrategia: RefEstrategia
    dataset: RefDataset
    conversion: RefConversion | None = None  # None: la ficha ya gana en esa divisa o se basta
    ficha: RefFicha
    costes: Costes
    params: dict[str, ValorParam]
    semilla: int | None
    comando: str
    prueba_id: int | None = None

    def guardar(self, ruta: Path) -> None:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(self.model_dump_json(indent=2) + "\n", encoding="utf-8")

    @classmethod
    def leer(cls, ruta: Path) -> Self:
        return cls.model_validate_json(ruta.read_text(encoding="utf-8"))

    def argumentos(self) -> list[str]:
        """La llamada exacta que produjo el resultado, lista para ejecutarse."""
        return shlex.split(self.comando)

    def verificar(
        self,
        *,
        almacen: Almacen,
        base: Path,
        registro: Registro | None = None,
        fichas: Mapping[str, FichaSimbolo] | None = None,
    ) -> list[str]:
        """Problemas encontrados; una lista vacía significa que todo existe y cuadra."""
        problemas: list[str] = []

        d = self.dataset
        if not almacen.existe(d.dataset_id):
            problemas.append(f"dataset: {d.dataset_id} no existe en el almacén")
        elif not (almacen.ruta(d.dataset_id) / d.simbolo / d.timeframe).is_dir():
            problemas.append(f"dataset: {d.dataset_id} no tiene {d.simbolo} {d.timeframe}")

        c = self.conversion
        if c is not None and (
            not almacen.existe(c.dataset_id)
            or c.par not in almacen.manifiesto(c.dataset_id).simbolos
        ):
            problemas.append(f"conversion: el dataset {c.dataset_id} no tiene {c.par}")

        e = self.estrategia
        ruta = base / e.ruta
        if not ruta.is_file():
            problemas.append(f"estrategia: la ruta {e.ruta} no existe")
        else:
            try:
                grafo = cargar_fichero(ruta)
            except GrafoInvalido as error:
                problemas.append(f"estrategia: {e.ruta} no es un grafo válido: {error}")
            else:
                if hash_logica(grafo) != e.hash_logica:
                    problemas.append(f"estrategia: hash_logica no coincide con {e.ruta}")
                if hash_completo(grafo) != e.hash_completo:
                    problemas.append(f"estrategia: hash_completo no coincide con {e.ruta}")

        conocidas = fichas_ejemplo() if fichas is None else fichas
        f = conocidas.get(self.ficha.simbolo)
        if f is None or hash_ficha(f) != self.ficha.hash:
            problemas.append(f"ficha: no hay ficha de {self.ficha.simbolo} con ese hash")
        elif f.vigente_desde.isoformat() != self.ficha.vigente_desde:
            problemas.append("ficha: vigente_desde no coincide")

        if hash_costes(self.costes) != self.costes.hash:
            problemas.append("costes: el hash no cuadra con su contenido")

        if (
            registro is not None
            and self.prueba_id is not None
            and not registro.existe(self.prueba_id)
        ):
            problemas.append(f"prueba: {self.prueba_id} no existe en el registro")
        return problemas
