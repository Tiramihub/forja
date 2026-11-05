"""Almacén de datasets inmutables identificados por el hash de su contenido.

```
<raiz>/
  datasets/<dataset_id>/      # dataset_id = 16 primeros hex del hash del contenido
    manifest.json
    calidad.json              # reporte de calidad de cada partición (core/data/calidad.py)
    <simbolo>/<tf>/<año>.parquet
  catalogo.duckdb             # índice de datasets, reconstruido desde los manifest
```

Un dataset no se modifica nunca. Una corrección es otro dataset cuyo manifiesto apunta al
anterior en `padre`.
"""

import json
import os
import re
import shutil
import uuid
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pyarrow as pa
from pydantic import BaseModel, ConfigDict, Field

from core.data.formato import (
    TIMEFRAMES,
    VERSION_FORMATO,
    Timeframe,
    a_canonico,
    escribir_parquet,
    hash_contenido,
    leer_parquet,
    ts_a_iso,
)

LONGITUD_ID = 16
PATRON_SIMBOLO = r"^[A-Z0-9][A-Z0-9._]{0,31}$"
PATRON_FUENTE = r"^(dukascopy|binance|yfinance|csv|mt5:[a-z0-9_.-]+)$"
PATRON_SHA256 = r"^[0-9a-f]{64}$"


class DatasetExistente(FileExistsError):
    pass


class OrigenFichero(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    ruta: str  # ruta o URL del fichero de entrada
    sha256: str = Field(pattern=PATRON_SHA256)


class ManifiestoDataset(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    dataset_id: str = Field(pattern=rf"^[0-9a-f]{{{LONGITUD_ID}}}$")
    fuente: str = Field(pattern=PATRON_FUENTE)
    simbolos: list[str]
    timeframes: list[Timeframe]
    desde: str  # ISO UTC de la primera barra
    hasta: str  # ISO UTC de la última barra (su apertura)
    filas: int
    version_formato: int
    padre: str | None
    creado: str  # ISO UTC
    origen: list[OrigenFichero]
    nota: str | None = None


def _iso(momento: datetime) -> str:
    return momento.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _validar_particion(simbolo: str, tf: str, tabla: Any) -> Any:
    if not re.match(PATRON_SIMBOLO, simbolo):
        raise ValueError(f"símbolo {simbolo!r} inválido (mayúsculas, cifras, '.' o '_')")
    if tf not in TIMEFRAMES:
        raise ValueError(f"timeframe {tf!r} inválido; se admiten {', '.join(TIMEFRAMES)}")
    t = a_canonico(tabla)
    if t.num_rows == 0:
        raise ValueError(f"la partición {simbolo} {tf} está vacía")
    return t


class Almacen:
    def __init__(self, raiz: Path) -> None:
        self.raiz = Path(raiz)
        self.datasets = self.raiz / "datasets"

    def ruta(self, dataset_id: str) -> Path:
        return self.datasets / dataset_id

    def existe(self, dataset_id: str) -> bool:
        return (self.ruta(dataset_id) / "manifest.json").is_file()

    def escribir(
        self,
        particiones: Mapping[tuple[str, str], Any],
        *,
        fuente: str,
        origen: Iterable[tuple[str, str]] = (),
        padre: str | None = None,
        nota: str | None = None,
        creado: datetime | None = None,
        calidad: Mapping[str, Any] | None = None,
        compresion: str = "zstd",
    ) -> ManifiestoDataset:
        """Escribe un dataset nuevo y devuelve su manifiesto.

        Falla con `DatasetExistente` si ese contenido ya está en el almacén.
        """
        if not particiones:
            raise ValueError("un dataset necesita al menos una partición (símbolo, timeframe)")
        tablas = {k: _validar_particion(k[0], k[1], t) for k, t in particiones.items()}
        dataset_id = hash_contenido(tablas)[:LONGITUD_ID]
        if self.ruta(dataset_id).exists():
            raise DatasetExistente(f"el dataset {dataset_id} ya existe y es inmutable")
        if padre is not None and not self.existe(padre):
            raise ValueError(f"el dataset padre {padre} no existe en el almacén")

        todos_ts = np.concatenate([t.column("ts").to_numpy() for t in tablas.values()])
        manifiesto = ManifiestoDataset(
            dataset_id=dataset_id,
            fuente=fuente,
            simbolos=sorted({s for s, _ in tablas}),
            timeframes=sorted({tf for _, tf in tablas}),
            desde=ts_a_iso(int(todos_ts.min())),
            hasta=ts_a_iso(int(todos_ts.max())),
            filas=sum(t.num_rows for t in tablas.values()),
            version_formato=VERSION_FORMATO,
            padre=padre,
            creado=_iso(creado or datetime.now(UTC)),
            origen=[OrigenFichero(ruta=r, sha256=h) for r, h in origen],
            nota=nota,
        )

        # Se escribe en una carpeta temporal y se renombra al final: un dataset a medias
        # nunca aparece con su id.
        self.datasets.mkdir(parents=True, exist_ok=True)
        tmp = self.datasets / f".tmp-{dataset_id}-{uuid.uuid4().hex[:8]}"
        tmp.mkdir()
        try:
            for (simbolo, tf), t in tablas.items():
                carpeta = tmp / simbolo / tf
                carpeta.mkdir(parents=True)
                anios = (t.column("ts").to_numpy() // 10**9).astype("datetime64[s]")
                anios = anios.astype("datetime64[Y]").astype(int) + 1970
                for anio in np.unique(anios):
                    trozo = t.filter(pa.array(anios == anio))
                    escribir_parquet(trozo, carpeta / f"{anio}.parquet", compresion=compresion)
            (tmp / "manifest.json").write_text(
                manifiesto.model_dump_json(indent=2) + "\n", encoding="utf-8"
            )
            (tmp / "calidad.json").write_text(
                json.dumps(dict(calidad or {}), indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            os.replace(tmp, self.ruta(dataset_id))
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
        return manifiesto

    def manifiesto(self, dataset_id: str) -> ManifiestoDataset:
        texto = (self.ruta(dataset_id) / "manifest.json").read_text(encoding="utf-8")
        return ManifiestoDataset.model_validate_json(texto)

    def calidad(self, dataset_id: str) -> dict[str, Any]:
        """Reporte de calidad por partición ("SIMBOLO/TF")."""
        texto = (self.ruta(dataset_id) / "calidad.json").read_text(encoding="utf-8")
        datos: dict[str, Any] = json.loads(texto)
        return datos

    def leer(self, dataset_id: str, simbolo: str, tf: str) -> Any:
        carpeta = self.ruta(dataset_id) / simbolo / tf
        ficheros = sorted(carpeta.glob("*.parquet"), key=lambda p: int(p.stem))
        if not ficheros:
            raise FileNotFoundError(f"el dataset {dataset_id} no tiene {simbolo} {tf}")
        return a_canonico(pa.concat_tables([leer_parquet(f) for f in ficheros]))

    def tf_base(self, m: ManifiestoDataset, simbolo: str) -> str:
        """El timeframe más fino del símbolo en el dataset, el que se usa como serie base. El
        manifiesto los ordena alfabéticamente, y no todos los símbolos tienen por qué tenerlos
        todos."""
        hay = [tf for tf in TIMEFRAMES if (self.ruta(m.dataset_id) / simbolo / tf).is_dir()]
        if not hay:
            raise FileNotFoundError(f"el dataset {m.dataset_id} no tiene {simbolo}")
        return hay[0]

    def verificar(self, dataset_id: str) -> bool:
        """Si el contenido en disco sigue dando el hash que es su id."""
        m = self.manifiesto(dataset_id)
        particiones = {}
        for carpeta in sorted(self.ruta(dataset_id).glob("*/*")):
            if carpeta.is_dir():
                simbolo, tf = carpeta.parent.name, carpeta.name
                particiones[(simbolo, tf)] = self.leer(dataset_id, simbolo, tf)
        return bool(particiones) and hash_contenido(particiones)[:LONGITUD_ID] == m.dataset_id

    def listar(self) -> list[ManifiestoDataset]:
        if not self.datasets.exists():
            return []
        return [
            self.manifiesto(p.name)
            for p in sorted(self.datasets.iterdir())
            if not p.name.startswith(".") and self.existe(p.name)
        ]

    def actualizar_catalogo(self) -> int:
        """Reconstruye `catalogo.duckdb` desde los manifiestos. Devuelve cuántos hay."""
        manifiestos = self.listar()
        with duckdb.connect(str(self.raiz / "catalogo.duckdb")) as con:
            con.execute(
                "CREATE OR REPLACE TABLE datasets (dataset_id VARCHAR PRIMARY KEY, "
                "fuente VARCHAR, simbolos VARCHAR[], timeframes VARCHAR[], desde VARCHAR, "
                "hasta VARCHAR, filas BIGINT, version_formato INTEGER, padre VARCHAR, "
                "creado VARCHAR, nota VARCHAR)"
            )
            for m in manifiestos:
                con.execute(
                    "INSERT INTO datasets VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [
                        m.dataset_id,
                        m.fuente,
                        m.simbolos,
                        list(m.timeframes),
                        m.desde,
                        m.hasta,
                        m.filas,
                        m.version_formato,
                        m.padre,
                        m.creado,
                        m.nota,
                    ],
                )
        return len(manifiestos)

    def consultar(self, sql: str, parametros: Sequence[object] = ()) -> list[tuple[Any, ...]]:
        """Consulta de solo lectura sobre `catalogo.duckdb`."""
        with duckdb.connect(str(self.raiz / "catalogo.duckdb"), read_only=True) as con:
            return con.execute(sql, list(parametros)).fetchall()
