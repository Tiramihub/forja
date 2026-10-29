"""Importadores de MT5 (CSV de exportar_datos.mq5) y de Binance (klines públicos)."""

import io
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import pytest

from cli.main import main
from core.data.importar import binance, mt5


def ns(texto: str) -> int:
    return int(datetime.fromisoformat(texto).replace(tzinfo=UTC).timestamp()) * 10**9


def csv_mt5(ruta: Path, filas: list[tuple[int, float]]) -> Path:
    lineas = [
        "# forja exportar_datos v1",
        "# simbolo=EURUSD",
        "# timeframe=M15",
        "# servidor=MetaQuotes-Demo",
        "# desfase_servidor_actual_s=7200",
        "time_servidor,open,high,low,close,tick_volume,spread,real_volume",
    ]
    lineas += [f"{t},{c},{c + 0.0005},{c - 0.0005},{c},120,8,0" for t, c in filas]
    ruta.write_text("\n".join(lineas) + "\n", encoding="ascii")
    return ruta


def test_mt5_hora_del_servidor_a_utc(tmp_path: Path) -> None:
    # 2024-01-10 00:00 en un servidor NY+7 (invierno: UTC+2) = 2024-01-09 22:00 UTC.
    servidor = int(datetime(2024, 1, 10, 0, 0, tzinfo=UTC).timestamp())
    verano = int(datetime(2024, 7, 10, 0, 0, tzinfo=UTC).timestamp())  # UTC+3
    r = mt5.importar(csv_mt5(tmp_path / "e.csv", [(servidor, 1.1), (verano, 1.2)]))
    assert r.tabla.column("ts").to_pylist() == [
        ns("2024-01-09 22:00:00"),
        ns("2024-07-09 21:00:00"),
    ]
    assert r.tabla.column("spread").to_pylist() == [8, 8]
    assert r.tabla.column("ask_open").null_count == 2
    assert r.informe["servidor"] == "MetaQuotes-Demo"
    fijo = mt5.importar(tmp_path / "e.csv", zona_servidor="fijo:2")
    assert fijo.tabla.column("ts").to_pylist()[1] == ns("2024-07-09 22:00:00")
    eet = mt5.importar(tmp_path / "e.csv", zona_servidor="eet")
    assert eet.tabla.column("ts").to_pylist()[1] == ns("2024-07-09 21:00:00")
    with pytest.raises(ValueError, match="zona"):
        mt5.importar(tmp_path / "e.csv", zona_servidor="marte")


def _kline(t_ms: int, c: float) -> str:
    return f"{t_ms},{c},{c + 10},{c - 10},{c},1.5,{t_ms + 3599999},100,10,0.7,50,0"


def test_binance_csv_y_zip(tmp_path: Path) -> None:
    t0 = int(datetime(2024, 1, 1, tzinfo=UTC).timestamp() * 1000)
    (tmp_path / "BTCUSDT-1h-2024-01.csv").write_text(
        "\n".join(_kline(t0 + i * 3_600_000, 42000 + i) for i in range(3)) + "\n", encoding="ascii"
    )
    # Desde 2025, en microsegundos y con cabecera, dentro de un ZIP.
    t1 = int(datetime(2025, 1, 1, tzinfo=UTC).timestamp() * 1_000_000)
    contenido = "open_time,o,h,l,c,v,ct,qv,n,tb,tq,i\n" + "\n".join(
        f"{t1 + i * 3_600_000_000},{90000 + i},{90010 + i},{89990 + i},{90000 + i},2,0,0,0,0,0,0"
        for i in range(2)
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("BTCUSDT-1h-2025-01.csv", contenido)
    (tmp_path / "BTCUSDT-1h-2025-01.zip").write_bytes(buf.getvalue())
    r = binance.importar(sorted(tmp_path.iterdir()))
    ts = r.tabla.column("ts").to_pylist()
    assert ts[0] == ns("2024-01-01 00:00:00")
    assert ts[3] == ns("2025-01-01 00:00:00")
    assert r.tabla.num_rows == 5
    with pytest.raises(FileNotFoundError):
        binance.importar([])


def test_cli_importar_mt5_y_binance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("FORJA_DATA_STORE", str(tmp_path / "almacen"))
    t = int(datetime(2024, 1, 10, tzinfo=UTC).timestamp())
    ruta = csv_mt5(tmp_path / "EURUSD_M15.csv", [(t + i * 900, 1.1 + i * 1e-4) for i in range(8)])
    assert main(["datos", "importar", "--fuente", "mt5", "--fichero", str(ruta)]) == 0
    assert "EURUSD M15: dataset" in capsys.readouterr().out
    t0 = int(datetime(2024, 1, 1, tzinfo=UTC).timestamp() * 1000)
    k = tmp_path / "BTCUSDT-1h-2024-01.csv"
    k.write_text("\n".join(_kline(t0 + i * 3_600_000, 42000 + i) for i in range(5)) + "\n", "ascii")
    args = ["datos", "importar", "--fuente", "binance", "--fichero", str(k), "--simbolo", "BTCUSDT"]
    assert main([*args, "--tf", "H1"]) == 0
    assert "BTCUSDT H1: dataset" in capsys.readouterr().out
    assert main(args) == 2  # Binance necesita --tf
    assert main(["datos", "importar", "--fuente", "mt5"]) == 2  # MT5 necesita --fichero
