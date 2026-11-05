"""`forja backtest` de extremo a extremo con un almacén de juguete (plan de la Fase 1, §5)."""

import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pyarrow as pa
import pytest

from cli.main import main
from core.data.almacen import Almacen
from core.trials.manifiesto import Manifiesto
from core.trials.registro import Registro
from tests.conftest import FIXTURES

M15 = 15 * 60 * 10**9
T0 = int(datetime(2024, 1, 1, tzinfo=UTC).timestamp()) * 10**9


@pytest.fixture
def entorno(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    n = 96 * 120
    rng = np.random.Generator(np.random.PCG64(9))
    c = 2000 + np.cumsum(rng.normal(0, 2.0, n))
    o = np.r_[c[0], c[:-1]]
    r = np.abs(rng.normal(0, 1.0, n))
    h, lo = np.maximum(o, c) + r, np.minimum(o, c) - r
    t = pa.table(
        {
            "ts": T0 + np.arange(n) * M15,
            "open": o, "high": h, "low": lo, "close": c,
            "ask_open": o + 0.3, "ask_high": h + 0.3, "ask_low": lo + 0.3, "ask_close": c + 0.3,
            "tick_volume": np.ones(n),
        }
    )  # fmt: skip
    almacen = tmp_path / "almacen"
    Almacen(almacen).escribir({("XAUUSD", "M15"): t}, fuente="dukascopy")
    monkeypatch.setenv("FORJA_DATA_STORE", str(almacen))
    monkeypatch.chdir(tmp_path)
    estrategia = tmp_path / "cruce.json"
    estrategia.write_text((FIXTURES / "grafos" / "valido_cruce_ema.json").read_text(), "utf-8")
    return tmp_path


def test_backtest_cli(entorno: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["backtest", "cruce.json", "--data", "XAUUSD", "--tf", "H1"]) == 0
    salida = capsys.readouterr().out
    assert "Holdout de XAUUSD desde" in salida
    assert "no promete rentabilidad" in salida
    almacen = Almacen(entorno / "almacen")
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        corte = reg.corte("XAUUSD", "H1")
        assert corte is not None
        prueba = reg.obtener(1)
        assert prueba.tipo == "backtest"
        assert prueba.hasta is not None and prueba.hasta < corte  # el holdout no se tocó
        carpeta = almacen.raiz / Path(prueba.manifiesto_ruta).parent
        for fichero in ("operaciones.parquet", "retornos.parquet", "metricas.json", "reporte.html"):
            assert (carpeta / fichero).exists(), fichero
        m = Manifiesto.leer(carpeta / "manifest.json")
        assert m.prueba_id == 1
        assert m.argumentos()[:4] == ["forja", "backtest", "cruce.json", "--data"]
        assert m.verificar(almacen=almacen, base=entorno, registro=reg) == []
        assert m.costes.slippage == "spread 0.25"  # ADR-0034
        html = (carpeta / "reporte.html").read_text(encoding="utf-8")
        assert "Simulación sobre datos pasados" in html
        assert "BACKTEST SIN COSTES" not in html
        assert "echarts" in html
        metricas = json.loads((carpeta / "metricas.json").read_text(encoding="utf-8"))
        assert "var_95_diario_pct" in metricas["riesgo"]

    # Otro timeframe del mismo activo comparte el corte: H4 tampoco ve el holdout.
    assert main(["backtest", "cruce.json", "--data", "XAUUSD", "--tf", "H4"]) == 0
    capsys.readouterr()
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        assert reg.corte("XAUUSD", "H4") == corte
        ultima = max(reg.obtener(i).hasta or "" for i in (1, 2))
        assert ultima < corte

    # Repetir exactamente el mismo backtest no suma otra prueba.
    assert main(["backtest", "cruce.json", "--data", "XAUUSD", "--tf", "H1"]) == 0
    assert "prueba 1:" in capsys.readouterr().out
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        assert reg.contar(prueba.hash_familia) == 2  # H1 y H4; repetir H1 no suma


def test_backtest_sin_costes_y_holdout(entorno: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["backtest", "cruce.json", "--data", "XAUUSD", "--sin-costes"]) == 0
    salida = capsys.readouterr().out
    assert "SIN COSTES" in salida
    reporte = Path(salida.split("reporte: ")[1].split("\n")[0].strip())
    assert "BACKTEST SIN COSTES" in reporte.read_text(encoding="utf-8")
    # Un periodo que empieza dentro del holdout se rechaza.
    assert main(["backtest", "cruce.json", "--data", "XAUUSD", "--desde", "2024-04-25"]) == 1
    assert "holdout" in capsys.readouterr().err


def test_backtest_slippage_en_puntos_con_su_valor_de_siempre(
    entorno: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["backtest", "cruce.json", "--data", "XAUUSD", "--slippage", "fijo"]) == 0
    reporte = Path(capsys.readouterr().out.split("reporte: ")[1].splitlines()[0].strip())
    m = Manifiesto.leer(reporte.parent / "manifest.json")
    assert m.costes.slippage == "fijo 1.0"
    assert m.argumentos()[-2:] == ["--slippage-valor", "1"]


def test_backtest_errores(entorno: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["backtest", "no.json", "--data", "XAUUSD"]) == 2
    assert main(["backtest", "cruce.json", "--data", "EURUSD"]) == 1
    assert "no hay datos de EURUSD" in capsys.readouterr().err
    assert main(["backtest", "cruce.json", "--data", "NADA"]) == 1
    assert "ficha" in capsys.readouterr().err
