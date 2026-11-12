"""Registro de pruebas (trial log) en SQLite y aperturas del holdout por activo.

Principio 3 de la especificación: toda prueba cuenta. Al número N del Deflated Sharpe solo
suman las pruebas de selección distintas; las repeticiones exactas no suman, y las de
robustez (sensibilidad, Monte Carlo, azar) y la paridad se registran sin sumar.

ADR-0003: la fecha de corte del holdout se fija una vez por activo (común a todos sus
timeframes), cada estrategia lo abre una sola vez por activo y timeframe, y las aperturas
se cuentan por activo.
"""

import json
import math
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import TracebackType
from typing import Any, Literal, NamedTuple, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictFloat,
    StrictInt,
    StrictStr,
    model_validator,
)

import core
from core.canonico import json_canonico, sha256_canonico

TipoPrueba = Literal[
    "backtest",
    "optimizacion",
    "sensibilidad",
    "montecarlo",
    "azar",
    "genoma",
    "multiregimen",
    "quantlab",
    "paridad",
    "propfirm",
    "portafolio",
]
# Pruebas que nunca entran en N.
TIPOS_ROBUSTEZ = frozenset({"sensibilidad", "montecarlo", "azar", "paridad"})
PATRON_TRAMO = r"^(is|oos|holdout|fresco|completo|simulado|wf_[0-9]+)$"
PATRON_SHA256 = r"^[0-9a-f]{64}$"

# A partir de tantas aperturas, el holdout de un activo se da por gastado (ADR-0003).
AVISO_HOLDOUT_GASTADO = 5
FRACCION_HOLDOUT = 0.2

ValorParam = StrictInt | StrictFloat | StrictStr | bool

_ESQUEMA_SQL = """
CREATE TABLE IF NOT EXISTS prueba (
  id INTEGER PRIMARY KEY,
  creada TEXT NOT NULL,
  clave TEXT NOT NULL UNIQUE,
  hash_logica TEXT NOT NULL,
  hash_familia TEXT NOT NULL,
  dataset_id TEXT NOT NULL,
  simbolo TEXT NOT NULL, timeframe TEXT NOT NULL,
  tramo TEXT NOT NULL,
  desde TEXT, hasta TEXT,
  tipo TEXT NOT NULL,
  cuenta_seleccion INTEGER NOT NULL CHECK (cuenta_seleccion IN (0, 1)),
  params_json TEXT NOT NULL,
  costes_hash TEXT NOT NULL,
  semilla INTEGER,
  motor_version TEXT NOT NULL,
  metricas_json TEXT,
  retornos_ruta TEXT,
  manifiesto_ruta TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS prueba_familia ON prueba (hash_familia, cuenta_seleccion);
CREATE TABLE IF NOT EXISTS apertura_holdout (
  id INTEGER PRIMARY KEY,
  creada TEXT NOT NULL,
  simbolo TEXT NOT NULL, timeframe TEXT NOT NULL,
  corte TEXT NOT NULL,
  hash_logica TEXT NOT NULL,
  prueba_id INTEGER REFERENCES prueba(id),
  veredicto TEXT,
  hash_familia TEXT,   -- para vetar a la familia si falla (ADR-0027)
  -- una por estrategia y activo en cualquier timeframe: lo comprueba abrir_holdout()
  UNIQUE (simbolo, timeframe, hash_logica)
);
CREATE TABLE IF NOT EXISTS corte_holdout (   -- un corte por activo, para todos los timeframes
  simbolo TEXT PRIMARY KEY, corte TEXT NOT NULL, fijado TEXT NOT NULL,
  timeframe_origen TEXT                          -- con qué timeframe se fijó (informativo)
);
CREATE TABLE IF NOT EXISTS familia_madre (     -- ADR-0051: la búsqueda de la que salió una familia
  hija TEXT NOT NULL, madre TEXT NOT NULL, motivo TEXT NOT NULL, creado TEXT NOT NULL,
  PRIMARY KEY (hija, madre)
);
"""


class CorteYaFijado(ValueError):
    pass


class HoldoutYaAbierto(ValueError):
    pass


class HoldoutNoAbierto(ValueError):
    pass


class FamiliaVetada(ValueError):
    """Otra estrategia de la familia ya falló el holdout de ese activo (ADR-0027)."""


class Prueba(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    hash_logica: str = Field(pattern=PATRON_SHA256)
    hash_familia: str = Field(pattern=PATRON_SHA256)
    dataset_id: str
    simbolo: str
    timeframe: str
    tramo: str = Field(pattern=PATRON_TRAMO)
    desde: str | None = None
    hasta: str | None = None
    tipo: TipoPrueba
    # None: se deduce del tipo. Un backtest puede marcarse como robustez (multiactivo sin
    # reoptimizar), pero una prueba de robustez nunca es de selección.
    cuenta_seleccion: bool | None = None
    params: dict[str, ValorParam]
    costes_hash: str = Field(pattern=PATRON_SHA256)
    semilla: int | None = None
    motor_version: str = core.MOTOR_VERSION
    metricas: dict[str, Any] | None = None
    retornos_ruta: str | None = None
    manifiesto_ruta: str

    @model_validator(mode="after")
    def _seleccion(self) -> Self:
        robustez = self.tipo in TIPOS_ROBUSTEZ
        if self.cuenta_seleccion is None:
            self.cuenta_seleccion = not robustez
        elif self.cuenta_seleccion and robustez:
            raise ValueError(f"una prueba de robustez ({self.tipo}) no cuenta como selección")
        return self

    def clave(self) -> str:
        """Identidad de la prueba: repetirla exactamente no suma al conteo.

        Además de los campos del plan, entran el tipo (un Monte Carlo y una prueba al azar
        con la misma semilla son pruebas distintas) y el periodo (dos configuraciones de
        walk-forward dan ventanas distintas con la misma etiqueta wf_k).
        """
        return sha256_canonico(
            {
                "hash_logica": self.hash_logica,
                "params": self.params,
                "dataset_id": self.dataset_id,
                "simbolo": self.simbolo,
                "timeframe": self.timeframe,
                "tramo": self.tramo,
                "tipo": self.tipo,
                "desde": self.desde,
                "hasta": self.hasta,
                "costes_hash": self.costes_hash,
                "motor_version": self.motor_version,
                "semilla": self.semilla,
            }
        )


class AperturaHoldout(NamedTuple):
    id: int
    previas: int  # aperturas anteriores del holdout de ese activo


def _sin_no_finitos(metricas: dict[str, Any]) -> dict[str, Any]:
    """Un profit factor sin operaciones perdedoras es infinito, y JSON no lo admite. Las métricas
    no entran en la identidad de la prueba: se guardan sin valor."""
    return {
        k: None if isinstance(v, float) and not math.isfinite(v) else v for k, v in metricas.items()
    }


def _iso(momento: datetime) -> str:
    if momento.tzinfo is None:
        raise ValueError("las fechas del registro deben llevar zona horaria (UTC)")
    return momento.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ahora_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def calcular_corte(
    desde: datetime, hasta: datetime, fraccion: float = FRACCION_HOLDOUT
) -> datetime:
    """Inicio del holdout: el último `fraccion` del periodo, en tiempo de calendario."""
    if hasta <= desde:
        raise ValueError("hasta debe ser posterior a desde")
    return desde + timedelta(seconds=(hasta - desde).total_seconds() * (1 - fraccion))


class Registro:
    def __init__(self, ruta: Path, *, reloj: Callable[[], str] = _ahora_iso) -> None:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        self.ruta = ruta
        # La validación en lote escribe desde varios procesos: se espera al bloqueo.
        self._con = sqlite3.connect(ruta, timeout=120.0)
        self._con.row_factory = sqlite3.Row
        self._con.execute("PRAGMA foreign_keys = ON")
        self._migrar_corte_por_timeframe()
        self._migrar_apertura_familia()
        self._con.executescript(_ESQUEMA_SQL)
        self._reloj = reloj

    def _migrar_corte_por_timeframe(self) -> None:
        """Los registros anteriores guardaban un corte por (símbolo, timeframe), y otro
        timeframe del mismo activo podía ver su holdout. Se pasa a uno por activo y se queda
        el más antiguo, el más protector."""
        columnas = [f["name"] for f in self._con.execute("PRAGMA table_info(corte_holdout)")]
        if "timeframe" not in columnas:
            return
        with self._con:
            self._con.execute("ALTER TABLE corte_holdout RENAME TO corte_holdout_v0")
            self._con.executescript(_ESQUEMA_SQL)
            self._con.execute(
                "INSERT INTO corte_holdout (simbolo, corte, fijado, timeframe_origen) "
                "SELECT simbolo, min(corte), min(fijado), min(timeframe) FROM corte_holdout_v0 "
                "GROUP BY simbolo"
            )
            self._con.execute("DROP TABLE corte_holdout_v0")

    def _migrar_apertura_familia(self) -> None:
        """Las aperturas antiguas no guardaban la familia: se añade la columna, vacía."""
        columnas = [f["name"] for f in self._con.execute("PRAGMA table_info(apertura_holdout)")]
        if columnas and "hash_familia" not in columnas:
            with self._con:
                self._con.execute("ALTER TABLE apertura_holdout ADD COLUMN hash_familia TEXT")

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        tipo: type[BaseException] | None,
        valor: BaseException | None,
        traza: TracebackType | None,
    ) -> None:
        self.cerrar()

    def cerrar(self) -> None:
        self._con.close()

    @contextmanager
    def _transaccion(self) -> Iterator[sqlite3.Connection]:
        """Una escritura atómica también entre procesos. `BEGIN IMMEDIATE` toma el bloqueo de
        escritura al empezar: dos trabajos de la cola no pueden ver a la vez «aún no existe» y
        crearlo los dos (el corte de un activo nuevo, una misma prueba repetida)."""
        if self._con.in_transaction:  # ya la abrió quien llama
            yield self._con
            return
        self._con.execute("BEGIN IMMEDIATE")
        try:
            yield self._con
        except BaseException:
            self._con.rollback()
            raise
        self._con.commit()

    # --- pruebas ------------------------------------------------------------------

    def registrar(self, prueba: Prueba) -> int:
        """Anota una prueba y devuelve su id. Si ya estaba (misma clave), devuelve el id
        que tenía y no suma nada.

        Una prueba en el tramo holdout necesita una apertura de esa estrategia en ese
        activo sin usar todavía, y queda ligada a ella.
        """
        with self._transaccion() as con:
            return self._insertar(con, prueba)

    def registrar_varias(self, pruebas: list[Prueba]) -> list[int]:
        """Como `registrar`, pero todas en una sola transacción (una optimización anota
        miles de combinaciones). No admite pruebas del holdout: esas van de una en una,
        ligadas a su apertura."""
        if any(p.tramo == "holdout" for p in pruebas):
            raise ValueError("las pruebas del holdout se registran de una en una")
        with self._transaccion() as con:
            return [self._insertar(con, p) for p in pruebas]

    def _insertar(self, con: sqlite3.Connection, prueba: Prueba) -> int:
        clave = prueba.clave()
        fila = con.execute(
            "SELECT id, cuenta_seleccion FROM prueba WHERE clave = ?", (clave,)
        ).fetchone()
        if fila is not None:
            # La misma prueba hecha antes como robustez y ahora como selección (una celda del
            # multiactivo que luego se valida a mano) pasa a contar: nunca al revés.
            if prueba.cuenta_seleccion and not fila["cuenta_seleccion"]:
                con.execute("UPDATE prueba SET cuenta_seleccion = 1 WHERE id = ?", (fila["id"],))
            return int(fila["id"])
        apertura = None
        if prueba.tramo == "holdout":
            apertura = con.execute(
                "SELECT id, prueba_id FROM apertura_holdout "
                "WHERE simbolo = ? AND timeframe = ? AND hash_logica = ?",
                (prueba.simbolo, prueba.timeframe, prueba.hash_logica),
            ).fetchone()
            if apertura is None:
                raise HoldoutNoAbierto(
                    f"la estrategia no ha abierto el holdout de {prueba.simbolo} "
                    f"{prueba.timeframe}: usa abrir_holdout() antes"
                )
            if apertura["prueba_id"] is not None:
                raise HoldoutYaAbierto(
                    f"el holdout de {prueba.simbolo} {prueba.timeframe} ya se usó para "
                    f"esta estrategia (prueba {apertura['prueba_id']})"
                )
        cursor = con.execute(
            "INSERT INTO prueba (creada, clave, hash_logica, hash_familia, dataset_id, "
            "simbolo, timeframe, tramo, desde, hasta, tipo, cuenta_seleccion, params_json, "
            "costes_hash, semilla, motor_version, metricas_json, retornos_ruta, "
            "manifiesto_ruta) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                self._reloj(),
                clave,
                prueba.hash_logica,
                prueba.hash_familia,
                prueba.dataset_id,
                prueba.simbolo,
                prueba.timeframe,
                prueba.tramo,
                prueba.desde,
                prueba.hasta,
                prueba.tipo,
                int(bool(prueba.cuenta_seleccion)),
                json_canonico(prueba.params),
                prueba.costes_hash,
                prueba.semilla,
                prueba.motor_version,
                None
                if prueba.metricas is None
                else json_canonico(_sin_no_finitos(prueba.metricas)),
                prueba.retornos_ruta,
                prueba.manifiesto_ruta,
            ),
        )
        pid = int(cursor.lastrowid or 0)
        if apertura is not None:
            con.execute(
                "UPDATE apertura_holdout SET prueba_id = ? WHERE id = ?", (pid, apertura["id"])
            )
        return pid

    def obtener(self, prueba_id: int) -> Prueba:
        fila = self._con.execute("SELECT * FROM prueba WHERE id = ?", (prueba_id,)).fetchone()
        if fila is None:
            raise KeyError(f"no existe la prueba {prueba_id}")
        return Prueba(
            hash_logica=fila["hash_logica"],
            hash_familia=fila["hash_familia"],
            dataset_id=fila["dataset_id"],
            simbolo=fila["simbolo"],
            timeframe=fila["timeframe"],
            tramo=fila["tramo"],
            desde=fila["desde"],
            hasta=fila["hasta"],
            tipo=fila["tipo"],
            cuenta_seleccion=bool(fila["cuenta_seleccion"]),
            params=json.loads(fila["params_json"]),
            costes_hash=fila["costes_hash"],
            semilla=fila["semilla"],
            motor_version=fila["motor_version"],
            metricas=None if fila["metricas_json"] is None else json.loads(fila["metricas_json"]),
            retornos_ruta=fila["retornos_ruta"],
            manifiesto_ruta=fila["manifiesto_ruta"],
        )

    def existe(self, prueba_id: int) -> bool:
        fila = self._con.execute("SELECT 1 FROM prueba WHERE id = ?", (prueba_id,)).fetchone()
        return fila is not None

    def enlazar_familia(self, hija: str, madre: str, motivo: str) -> None:
        """La familia `hija` salió de una búsqueda sobre `madre` (un ganador de GenomeLab, por
        ejemplo): sus pruebas cuentan en la N de la hija (ADR-0051). Repetirlo no hace nada."""
        if hija == madre:
            return
        with self._transaccion() as con:
            con.execute(
                "INSERT OR IGNORE INTO familia_madre (hija, madre, motivo, creado) "
                "VALUES (?, ?, ?, ?)",
                (hija, madre, motivo, self._reloj()),
            )

    def familias_de(self, hash_familia: str) -> list[str]:
        """La familia y sus madres, de cualquier generación (sin repetir ni dar vueltas)."""
        vistas = [hash_familia]
        i = 0
        while i < len(vistas):
            for (madre,) in self._con.execute(
                "SELECT madre FROM familia_madre WHERE hija = ? ORDER BY madre", (vistas[i],)
            ).fetchall():
                if madre not in vistas:
                    vistas.append(madre)
            i += 1
        return vistas

    def contar(self, hash_familia: str, cuenta_seleccion: bool | None = True) -> int:
        """Pruebas distintas de una familia y de las búsquedas de las que salió (ADR-0051).
        True: las de selección (la N del Deflated Sharpe); False: las de robustez; None: todas."""
        familias = self.familias_de(hash_familia)
        marcas = ", ".join("?" * len(familias))
        sql = f"SELECT count(*) FROM prueba WHERE hash_familia IN ({marcas})"
        args: tuple[object, ...] = tuple(familias)
        if cuenta_seleccion is not None:
            sql += " AND cuenta_seleccion = ?"
            args += (int(cuenta_seleccion),)
        return int(self._con.execute(sql, args).fetchone()[0])

    def retornos_seleccion(self, hash_familia: str) -> tuple[list[str], int]:
        """Las rutas de los retornos de las pruebas de selección de una familia (`ruta#col`,
        para la N efectiva y el PBO) y cuántas de esas pruebas no los tienen."""
        familias = self.familias_de(hash_familia)
        marcas = ", ".join("?" * len(familias))
        filas = self._con.execute(
            f"SELECT retornos_ruta FROM prueba WHERE hash_familia IN ({marcas}) "
            "AND cuenta_seleccion = 1 ORDER BY id",
            tuple(familias),
        ).fetchall()
        rutas = [f[0] for f in filas if f[0] and "#" in f[0]]
        return rutas, len(filas) - len(rutas)

    # --- holdout ------------------------------------------------------------------

    def fijar_corte(self, simbolo: str, timeframe: str, corte: datetime | str) -> str:
        """Fija la fecha de inicio del holdout de un activo, común a todos sus timeframes
        (ADR-0003). Se fija una vez y no se mueve: repetirla con la misma fecha no hace nada,
        y con otra falla (CorteYaFijado). `timeframe` solo se guarda como dato."""
        momento = datetime.fromisoformat(corte) if isinstance(corte, str) else corte
        iso = _iso(momento)
        with self._transaccion() as con:
            fila = con.execute(
                "SELECT corte FROM corte_holdout WHERE simbolo = ?", (simbolo,)
            ).fetchone()
            if fila is not None:
                if fila["corte"] != iso:
                    raise CorteYaFijado(
                        f"el corte del holdout de {simbolo} ya es {fila['corte']}; no se mueve "
                        "(los datos nuevos forman el tramo 'fresco')"
                    )
                return str(fila["corte"])
            con.execute(
                "INSERT INTO corte_holdout (simbolo, corte, fijado, timeframe_origen) "
                "VALUES (?, ?, ?, ?)",
                (simbolo, iso, self._reloj(), timeframe),
            )
        return iso

    def corte(self, simbolo: str, timeframe: str | None = None) -> str | None:
        """Corte del holdout del activo (el mismo para cualquier timeframe)."""
        fila = self._con.execute(
            "SELECT corte FROM corte_holdout WHERE simbolo = ?", (simbolo,)
        ).fetchone()
        return None if fila is None else str(fila["corte"])

    def abrir_holdout(
        self, simbolo: str, timeframe: str, hash_logica: str, *, familia: str | None = None
    ) -> AperturaHoldout:
        """Registra que una estrategia abre el holdout de un activo.

        Falla si el activo no tiene corte, si esa estrategia ya lo abrió en cualquier
        timeframe, o si otra de su `familia` ya lo suspendió (ADR-0027). Devuelve el id de la
        apertura y cuántas aperturas tenía antes ese activo.
        """
        with self._transaccion() as con:
            corte = con.execute(
                "SELECT corte FROM corte_holdout WHERE simbolo = ?", (simbolo,)
            ).fetchone()
            if corte is None:
                raise HoldoutNoAbierto(f"{simbolo} no tiene corte de holdout fijado")
            ya = con.execute(
                "SELECT timeframe FROM apertura_holdout WHERE simbolo = ? AND hash_logica = ?",
                (simbolo, hash_logica),
            ).fetchone()
            if ya is not None:
                raise HoldoutYaAbierto(
                    f"esta estrategia ya abrió el holdout de {simbolo} (en {ya['timeframe']})"
                )
            if familia is not None:
                vetada = con.execute(
                    "SELECT 1 FROM apertura_holdout WHERE simbolo = ? AND hash_familia = ? "
                    "AND veredicto = 'rechazado'",
                    (simbolo, familia),
                ).fetchone()
                if vetada is not None:
                    raise FamiliaVetada(
                        f"otra estrategia de esta familia ya falló el holdout de {simbolo}: "
                        "examinar otra sería reoptimizar con el holdout a la vista (§9)"
                    )
            # Las aperturas se cuentan por activo: cambiar de timeframe no limpia el holdout.
            previas = int(
                con.execute(
                    "SELECT count(*) FROM apertura_holdout WHERE simbolo = ?", (simbolo,)
                ).fetchone()[0]
            )
            try:
                cursor = con.execute(
                    "INSERT INTO apertura_holdout (creada, simbolo, timeframe, corte, "
                    "hash_logica, hash_familia) VALUES (?, ?, ?, ?, ?, ?)",
                    (self._reloj(), simbolo, timeframe, corte["corte"], hash_logica, familia),
                )
            except sqlite3.IntegrityError as e:
                raise HoldoutYaAbierto(
                    f"esta estrategia ya abrió el holdout de {simbolo} {timeframe}"
                ) from e
            return AperturaHoldout(int(cursor.lastrowid or 0), previas)

    def apertura_sin_veredicto(self, simbolo: str, hash_logica: str) -> AperturaHoldout | None:
        """La apertura de esa estrategia en el activo que quedó sin veredicto (un examen que se
        cortó a medias), para completarla en vez de abrir otra; o `None`."""
        fila = self._con.execute(
            "SELECT id FROM apertura_holdout WHERE simbolo = ? AND hash_logica = ? "
            "AND veredicto IS NULL",
            (simbolo, hash_logica),
        ).fetchone()
        if fila is None:
            return None
        previas = self._con.execute(
            "SELECT count(*) FROM apertura_holdout WHERE simbolo = ? AND id < ?",
            (simbolo, fila["id"]),
        ).fetchone()[0]
        return AperturaHoldout(int(fila["id"]), int(previas))

    def cerrar_holdout(self, apertura_id: int, veredicto: str) -> None:
        with self._transaccion() as con:
            con.execute(
                "UPDATE apertura_holdout SET veredicto = ? WHERE id = ?", (veredicto, apertura_id)
            )

    def apertura(self, apertura_id: int) -> dict[str, Any]:
        fila = self._con.execute(
            "SELECT * FROM apertura_holdout WHERE id = ?", (apertura_id,)
        ).fetchone()
        if fila is None:
            raise KeyError(f"no existe la apertura {apertura_id}")
        return dict(fila)

    def aperturas_de(self, simbolo: str) -> list[dict[str, object]]:
        """Las aperturas del holdout del activo, de la más antigua a la última: qué estrategia
        (su hash de lógica), en qué timeframe, cuándo y con qué veredicto."""
        filas = self._con.execute(
            "SELECT creada, timeframe, hash_logica, veredicto FROM apertura_holdout "
            "WHERE simbolo = ? ORDER BY id",
            (simbolo,),
        ).fetchall()
        return [dict(f) for f in filas]

    def aperturas(self, simbolo: str, timeframe: str | None = None) -> int:
        """Aperturas del holdout del activo, en todos sus timeframes."""
        fila = self._con.execute(
            "SELECT count(*) FROM apertura_holdout WHERE simbolo = ?", (simbolo,)
        ).fetchone()
        return int(fila[0])

    def holdout_gastado(self, simbolo: str, timeframe: str | None = None) -> bool:
        return self.aperturas(simbolo) >= AVISO_HOLDOUT_GASTADO
