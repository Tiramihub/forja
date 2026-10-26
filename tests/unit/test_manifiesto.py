"""Manifiesto de reproducibilidad (plan de la Fase 0, §5)."""

import shutil
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pyarrow as pa
import pytest

import core
from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo, hash_ficha
from core.graph.hash import hash_completo, hash_logica
from core.graph.migrar import cargar_fichero
from core.trials.manifiesto import Costes, Manifiesto, hash_costes, plataforma_actual
from core.trials.registro import Prueba, Registro
from tests.conftest import FIXTURES

T0 = int(datetime(2024, 1, 2, tzinfo=UTC).timestamp()) * 10**9


def _barras() -> pa.Table:
    n = 4
    return pa.table(
        {
            "ts": [T0 + i * 3_600 * 10**9 for i in range(n)],
            "open": [2000.0] * n,
            "high": [2001.0] * n,
            "low": [1999.0] * n,
            "close": [2000.5] * n,
            "tick_volume": [10.0] * n,
        }
    )


@pytest.fixture
def entorno(tmp_path: Path) -> Iterator[tuple[Manifiesto, Path, Almacen, Registro]]:
    almacen = Almacen(tmp_path / "data_store")
    ds = almacen.escribir({("XAUUSD", "H1"): _barras()}, fuente="dukascopy")
    estrategia = tmp_path / "estrategias" / "cruce_ema.json"
    estrategia.parent.mkdir()
    shutil.copy(FIXTURES / "grafos" / "valido_cruce_ema.json", estrategia)
    grafo = cargar_fichero(estrategia)
    ficha = fichas_ejemplo()["XAUUSD"]
    costes = Costes.crear(spread="real", comision="0.005 % nominal", swap="-28/0", slippage="0")
    registro = Registro(tmp_path / "data_store" / "forja.sqlite")
    pid = registro.registrar(
        Prueba(
            hash_logica=hash_logica(grafo),
            hash_familia="f" * 64,
            dataset_id=ds.dataset_id,
            simbolo="XAUUSD",
            timeframe="H1",
            tramo="is",
            tipo="backtest",
            params={"ema_rapida.periodo": 20},
            costes_hash=costes.hash,
            semilla=86,
            manifiesto_ruta="resultados/1/manifest.json",
        )
    )
    m = Manifiesto(
        creado="2026-10-26T12:00:00Z",
        plataforma=plataforma_actual(),
        estrategia={
            "hash_logica": hash_logica(grafo),
            "hash_completo": hash_completo(grafo),
            "ruta": "estrategias/cruce_ema.json",
        },
        dataset={
            "dataset_id": ds.dataset_id,
            "simbolo": "XAUUSD",
            "timeframe": "H1",
            "desde": ds.desde,
            "hasta": ds.hasta,
        },
        ficha={
            "simbolo": "XAUUSD",
            "vigente_desde": ficha.vigente_desde.isoformat(),
            "hash": hash_ficha(ficha),
        },
        costes=costes,
        params={"ema_rapida.periodo": 20},
        semilla=86,
        comando=(
            'forja backtest "estrategias/cruce_ema.json" --data XAUUSD --tf H1 --desde 2024-01-02'
        ),
        prueba_id=pid,
    )
    yield m, tmp_path, almacen, registro
    registro.cerrar()


def test_manifiesto(entorno: tuple[Manifiesto, Path, Almacen, Registro], tmp_path: Path) -> None:
    m, base, almacen, registro = entorno
    # Ida y vuelta JSON.
    ruta = tmp_path / "manifest.json"
    m.guardar(ruta)
    leido = Manifiesto.leer(ruta)
    assert leido == m
    assert leido.forja_version == core.__version__
    assert leido.motor_version == core.MOTOR_VERSION
    # Se reconstruye la llamada exacta.
    assert leido.argumentos() == [
        "forja",
        "backtest",
        "estrategias/cruce_ema.json",
        "--data",
        "XAUUSD",
        "--tf",
        "H1",
        "--desde",
        "2024-01-02",
    ]
    # Todo lo que referencia existe.
    assert leido.verificar(almacen=almacen, base=base, registro=registro) == []


def test_manifiesto_detecta_hash_inexistente(
    entorno: tuple[Manifiesto, Path, Almacen, Registro],
) -> None:
    m, base, almacen, registro = entorno
    casos = {
        "dataset": m.model_copy(
            update={"dataset": m.dataset.model_copy(update={"dataset_id": "0" * 16})}
        ),
        "XAGUSD": m.model_copy(
            update={"dataset": m.dataset.model_copy(update={"simbolo": "XAGUSD"})}
        ),
        "hash_logica": m.model_copy(
            update={"estrategia": m.estrategia.model_copy(update={"hash_logica": "1" * 64})}
        ),
        "hash_completo": m.model_copy(
            update={"estrategia": m.estrategia.model_copy(update={"hash_completo": "2" * 64})}
        ),
        "ruta": m.model_copy(
            update={"estrategia": m.estrategia.model_copy(update={"ruta": "no/existe.json"})}
        ),
        "ficha": m.model_copy(update={"ficha": m.ficha.model_copy(update={"hash": "3" * 64})}),
        "costes": m.model_copy(update={"costes": m.costes.model_copy(update={"swap": "0/0"})}),
        "prueba": m.model_copy(update={"prueba_id": 999}),
    }
    for clave, malo in casos.items():
        problemas = malo.verificar(almacen=almacen, base=base, registro=registro)
        assert problemas, clave
        assert any(clave in p for p in problemas), (clave, problemas)


def test_hash_costes() -> None:
    a = Costes.crear(spread="real", comision="6 USD/lote", swap="0", slippage="0")
    assert a.hash == hash_costes(a)
    assert Costes.crear(spread="x2", comision="6 USD/lote", swap="0", slippage="0").hash != a.hash
    with pytest.raises(ValueError, match="hash"):
        Costes(hash="0" * 64, spread="real", comision="6 USD/lote", swap="0", slippage="0")


def test_plataforma_actual() -> None:
    p = plataforma_actual()
    assert p.python.startswith("3.14")
    assert p.numpy and p.numba and p.polars and p.sistema and p.arquitectura
