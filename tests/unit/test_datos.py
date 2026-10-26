"""Formato canónico de datos y almacén inmutable (plan de la Fase 0, §2)."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from core.data.almacen import Almacen, DatasetExistente
from core.data.formato import (
    ESQUEMA,
    ErrorFormato,
    a_canonico,
    escribir_parquet,
    hash_contenido,
    leer_parquet,
)

HORA_NS = 3_600 * 10**9
# 2024-12-31 22:00 UTC: las barras de prueba cruzan el cambio de año.
T0 = int(datetime(2024, 12, 31, 22, tzinfo=UTC).timestamp()) * 10**9


def barras(n: int = 5, *, ask: bool = True, spread: bool = False, t0: int = T0) -> pa.Table:
    ts = [t0 + i * HORA_NS for i in range(n)]
    o = [2000.0 + i for i in range(n)]
    datos: dict[str, list[object]] = {
        "ts": ts,
        "open": o,
        "high": [x + 2.5 for x in o],
        "low": [x - 1.25 for x in o],
        "close": [x + 0.5 for x in o],
        "tick_volume": [100.0 + i for i in range(n)],
    }
    if ask:
        datos |= {f"ask_{c}": [x + 0.3 for x in datos[c]] for c in ("open", "high", "low", "close")}  # type: ignore[operator]
    if spread:
        datos["spread"] = pa.array([30 + i for i in range(n)], pa.int32())  # type: ignore[assignment]
    return pa.table(datos)


# --- formato ----------------------------------------------------------------------


def test_esquema_fijo() -> None:
    assert ESQUEMA.names == [
        "ts",
        "open",
        "high",
        "low",
        "close",
        "ask_open",
        "ask_high",
        "ask_low",
        "ask_close",
        "tick_volume",
        "spread",
    ]
    assert ESQUEMA.field("ts").type == pa.int64()
    assert not ESQUEMA.field("close").nullable
    assert ESQUEMA.field("ask_close").nullable
    assert ESQUEMA.field("spread").type == pa.int32()


def test_columnas_opcionales_se_rellenan_con_nulos() -> None:
    t = a_canonico(barras(ask=False, spread=True))
    assert t.schema.equals(ESQUEMA)
    assert t.column("ask_open").null_count == len(t)
    assert t.column("spread").null_count == 0


def test_parquet_ida_vuelta(tmp_path: Path) -> None:
    original = a_canonico(barras(50))
    h = hash_contenido({("XAUUSD", "H1"): original})
    escribir_parquet(original, tmp_path / "a.parquet")
    leida = leer_parquet(tmp_path / "a.parquet")
    assert leida.equals(original)
    # Reescribir con otra compresión: el fichero cambia, el contenido y su hash no.
    escribir_parquet(leida, tmp_path / "b.parquet", compresion="snappy")
    releida = leer_parquet(tmp_path / "b.parquet")
    assert (tmp_path / "a.parquet").read_bytes() != (tmp_path / "b.parquet").read_bytes()
    assert releida.equals(original)
    assert hash_contenido({("XAUUSD", "H1"): releida}) == h
    # zstd por defecto y sin índice de pandas.
    meta = pq.ParquetFile(tmp_path / "a.parquet")
    assert meta.metadata.row_group(0).column(0).compression == "ZSTD"
    assert b"pandas" not in (meta.schema_arrow.metadata or {})


def test_hash_contenido() -> None:
    a = a_canonico(barras(10))
    base = hash_contenido({("XAUUSD", "H1"): a})
    assert len(base) == 64
    # No depende del orden en que se pasan las particiones.
    b = a_canonico(barras(10, t0=T0 + 100 * HORA_NS))
    assert hash_contenido({("XAUUSD", "H1"): a, ("EURUSD", "H1"): b}) == hash_contenido(
        {("EURUSD", "H1"): b, ("XAUUSD", "H1"): a}
    )
    # Cambia con el símbolo, el timeframe, un precio o un nulo.
    assert hash_contenido({("XAGUSD", "H1"): a}) != base
    assert hash_contenido({("XAUUSD", "M15"): a}) != base
    cambiada = a.set_column(1, "open", pa.array([1.0, *a.column("open").to_pylist()[1:]]))
    assert hash_contenido({("XAUUSD", "H1"): cambiada}) != base
    sin_ask = a_canonico(barras(10, ask=False))
    assert hash_contenido({("XAUUSD", "H1"): sin_ask}) != base


def test_ts_ns() -> None:
    """Se rechaza cualquier ts que no sea int64 en ns UTC (lección de pandas 3, ADR-0011)."""
    base = barras()
    ts = base.column("ts")
    malos = {
        "segundos": pa.array([t // 10**9 for t in ts.to_pylist()], pa.int64()),
        "microsegundos": pa.array([t // 1000 for t in ts.to_pylist()], pa.int64()),
        "timestamp_us": pa.array([t // 1000 for t in ts.to_pylist()], pa.timestamp("us", "UTC")),
        "timestamp_ns_sin_zona": pa.array(ts.to_pylist(), pa.timestamp("ns")),
        "timestamp_ns_otra_zona": pa.array(ts.to_pylist(), pa.timestamp("ns", "Europe/Madrid")),
        "float": pa.array([float(t) for t in ts.to_pylist()], pa.float64()),
        "int32": pa.array(list(range(len(base))), pa.int32()),
    }
    for nombre, columna in malos.items():
        with pytest.raises(ErrorFormato, match="ts"):
            a_canonico(base.set_column(0, "ts", columna))
        assert nombre  # para que el fallo diga qué caso era
    # timestamp[ns, UTC] sí vale: es la misma cosa con otro tipo Arrow, y se pasa a int64.
    bueno = base.set_column(0, "ts", pa.array(ts.to_pylist(), pa.timestamp("ns", "UTC")))
    assert a_canonico(bueno).column("ts").type == pa.int64()


def test_ts_ordenado_y_sin_duplicados() -> None:
    base = barras()
    ts = base.column("ts").to_pylist()
    with pytest.raises(ErrorFormato, match=r"duplicad|ordenad"):
        a_canonico(base.set_column(0, "ts", pa.array([ts[0], ts[0], *ts[2:]], pa.int64())))
    with pytest.raises(ErrorFormato, match="ordenad"):
        a_canonico(base.set_column(0, "ts", pa.array([ts[1], ts[0], *ts[2:]], pa.int64())))


@pytest.mark.parametrize(
    ("columna", "valores"),
    [
        ("open", [None, 1.0, 1.0, 1.0, 1.0]),  # nulo en columna obligatoria
        ("close", [float("nan"), 1.0, 1.0, 1.0, 1.0]),  # NaN
        ("high", [float("inf"), 1.0, 1.0, 1.0, 1.0]),  # infinito
        ("ask_low", [None, 1.0, 1.0, 1.0, 1.0]),  # ask a medias en una fila
    ],
)
def test_valores_invalidos(columna: str, valores: list[float | None]) -> None:
    base = barras()
    i = base.schema.get_field_index(columna)
    with pytest.raises(ErrorFormato, match=columna):
        a_canonico(base.set_column(i, columna, pa.array(valores, pa.float64())))


def test_columnas_desconocidas_o_de_otro_tipo() -> None:
    base = barras()
    with pytest.raises(ErrorFormato, match="desconocida"):
        a_canonico(base.append_column("volumen_real", pa.array([1.0] * len(base))))
    with pytest.raises(ErrorFormato, match="open"):
        a_canonico(base.set_column(1, "open", base.column("open").cast(pa.float32())))
    with pytest.raises(ErrorFormato, match="falta"):
        a_canonico(base.drop_columns(["close"]))
    with pytest.raises(ErrorFormato, match="spread"):
        a_canonico(base.append_column("spread", pa.array([1.5] * len(base))))


# --- almacén ----------------------------------------------------------------------


def test_dataset_inmutable(tmp_path: Path) -> None:
    almacen = Almacen(tmp_path)
    particiones = {("XAUUSD", "H1"): barras(5)}
    m = almacen.escribir(particiones, fuente="dukascopy", nota="prueba")
    assert len(m.dataset_id) == 16
    assert m.padre is None
    # Escribir dos veces el mismo dataset falla.
    with pytest.raises(DatasetExistente):
        almacen.escribir(particiones, fuente="dukascopy")
    # Una corrección crea otro dataset que apunta al anterior.
    corregida = barras(5).set_column(
        2, "high", pa.array([x + 1.0 for x in barras(5).column("high").to_pylist()])
    )
    m2 = almacen.escribir({("XAUUSD", "H1"): corregida}, fuente="dukascopy", padre=m.dataset_id)
    assert m2.dataset_id != m.dataset_id
    assert m2.padre == m.dataset_id
    assert almacen.manifiesto(m2.dataset_id) == m2
    # El original sigue intacto.
    assert almacen.verificar(m.dataset_id)
    assert almacen.leer(m.dataset_id, "XAUUSD", "H1").equals(a_canonico(barras(5)))


def test_padre_debe_existir_y_ser_distinto(tmp_path: Path) -> None:
    almacen = Almacen(tmp_path)
    with pytest.raises(ValueError, match="padre"):
        almacen.escribir({("XAUUSD", "H1"): barras()}, fuente="csv", padre="0" * 16)


def test_estructura_en_disco(tmp_path: Path) -> None:
    almacen = Almacen(tmp_path)
    m = almacen.escribir(
        {("XAUUSD", "H1"): barras(5), ("EURUSD", "M15"): barras(3, ask=False, spread=True)},
        fuente="mt5:icmarkets",
        origen=[("D:/datos/xau.csv", "ab" * 32)],
        creado=datetime(2026, 10, 26, 12, tzinfo=UTC),
    )
    raiz = tmp_path / "datasets" / m.dataset_id
    # Particionado por símbolo, timeframe y año: las barras de prueba cruzan 2024 -> 2025.
    assert (raiz / "XAUUSD" / "H1" / "2024.parquet").exists()
    assert (raiz / "XAUUSD" / "H1" / "2025.parquet").exists()
    assert (raiz / "EURUSD" / "M15" / "2024.parquet").exists()
    assert (raiz / "calidad.json").exists()
    manifiesto = json.loads((raiz / "manifest.json").read_text(encoding="utf-8"))
    assert manifiesto["fuente"] == "mt5:icmarkets"
    assert manifiesto["simbolos"] == ["EURUSD", "XAUUSD"]
    assert manifiesto["timeframes"] == ["H1", "M15"]
    assert manifiesto["filas"] == 8
    assert manifiesto["desde"] == "2024-12-31T22:00:00Z"
    assert manifiesto["hasta"] == "2025-01-01T02:00:00Z"
    assert manifiesto["version_formato"] == 1
    assert manifiesto["origen"] == [{"ruta": "D:/datos/xau.csv", "sha256": "ab" * 32}]
    assert manifiesto["creado"] == "2026-10-26T12:00:00Z"
    # La lectura junta los años y devuelve lo que se escribió.
    assert almacen.leer(m.dataset_id, "XAUUSD", "H1").equals(a_canonico(barras(5)))
    assert not list((tmp_path / "datasets").glob(".tmp*"))


def test_verificar_detecta_manipulacion(tmp_path: Path) -> None:
    almacen = Almacen(tmp_path)
    m = almacen.escribir({("XAUUSD", "H1"): barras(5)}, fuente="dukascopy")
    ruta = tmp_path / "datasets" / m.dataset_id / "XAUUSD" / "H1" / "2025.parquet"
    t = pq.read_table(ruta)
    t = t.set_column(4, "close", pa.array([1.0] * len(t)))
    pq.write_table(t, ruta)
    assert not almacen.verificar(m.dataset_id)


def test_fuente_y_simbolo_validos(tmp_path: Path) -> None:
    almacen = Almacen(tmp_path)
    with pytest.raises(ValueError):
        almacen.escribir({("XAUUSD", "H1"): barras()}, fuente="inventada")
    with pytest.raises(ValueError):
        almacen.escribir({("../XAU", "H1"): barras()}, fuente="csv")
    with pytest.raises(ValueError):
        almacen.escribir({("XAUUSD", "H2"): barras()}, fuente="csv")
    with pytest.raises(ValueError):
        almacen.escribir({}, fuente="csv")


def test_catalogo_duckdb(tmp_path: Path) -> None:
    almacen = Almacen(tmp_path)
    a = almacen.escribir({("XAUUSD", "H1"): barras(5)}, fuente="dukascopy")
    b = almacen.escribir({("EURUSD", "H1"): barras(4)}, fuente="dukascopy", padre=a.dataset_id)
    filas = almacen.actualizar_catalogo()
    assert filas == 2
    assert (tmp_path / "catalogo.duckdb").exists()
    assert [m.dataset_id for m in almacen.listar()] == sorted([a.dataset_id, b.dataset_id])
    assert almacen.consultar("SELECT count(*) FROM datasets WHERE padre IS NOT NULL") == [(1,)]
