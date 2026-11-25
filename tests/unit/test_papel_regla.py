"""El papel hacia delante de una regla de un activo (ADR-0068): el efecto lunes con el calendario
de 7 días entra los lunes, la referencia es el resto de días, idempotente, vela revisada y veredicto
solo en las miradas fijadas."""

from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pyarrow as pa
import pytest

from core.data.almacen import Almacen
from core.flujos.papel_cartera import BarraRevisada, PapelYaExiste
from core.flujos.papel_regla import DIA_NS, actualizar_papel_regla, nuevo_papel_regla
from core.graph.migrar import cargar_fichero
from core.trials.registro import Registro

GRAFO = (
    Path(__file__).resolve().parents[2]
    / "docs"
    / "redes21"
    / "grafos"
    / "caporale-plastun-lunes.json"
)
LUNES0 = np.datetime64("2024-01-01", "D").astype(np.int64) * DIA_NS  # lunes


def _d1(dias: int = 400, semilla: int = 3, lunes_extra: float = 0.0) -> pa.Table:
    rng = np.random.default_rng(semilla)
    ts = LUNES0 + np.arange(dias, dtype=np.int64) * DIA_NS
    r = rng.normal(0, 0.03, dias)
    r[((ts // DIA_NS + 3) % 7) == 0] += lunes_extra  # el lunes, de apertura a cierre
    o = 40_000 * np.exp(np.r_[0.0, np.cumsum(r)[:-1]])
    c = o * np.exp(r)
    h, lo = np.maximum(o, c) * 1.002, np.minimum(o, c) * 0.998
    return pa.table({"ts": ts, "open": o, "high": h, "low": lo, "close": c, "ask_open": o * 1.0001,
                     "ask_high": h * 1.0001, "ask_low": lo * 1.0001, "ask_close": c * 1.0001,
                     "tick_volume": np.ones(dias)})  # fmt: skip


class Binance:
    def __init__(self, t: pa.Table) -> None:
        self.t = t

    def __call__(self, s: str, tf: str, desde_ms: int, ahora_ms: int) -> pa.Table:
        ts = self.t.column("ts").to_numpy()
        return self.t.filter(pa.array((ts >= desde_ms * 10**6) & (ts + DIA_NS < ahora_ms * 10**6)))


def test_congelar_actualizar_y_veredicto(tmp_path: Path) -> None:
    a = Almacen(tmp_path / "almacen")
    g = cargar_fichero(GRAFO)
    b = Binance(_d1(lunes_extra=0.03))
    with Registro(a.raiz / "forja.sqlite") as reg:
        c = nuevo_papel_regla(a, reg, g, "BTCUSDT", miradas=(10, 20), alfas=(0.01, 0.04),
                              ahora=datetime(2024, 1, 3, tzinfo=UTC))  # fmt: skip
        with pytest.raises(PapelYaExiste):
            nuevo_papel_regla(a, reg, g, "BTCUSDT", miradas=(10, 20), alfas=(0.01, 0.04),
                              ahora=datetime(2024, 1, 3, tzinfo=UTC))  # fmt: skip
        d = actualizar_papel_regla(c, a, reg, bajar=b, ahora=datetime(2024, 2, 20, tzinfo=UTC))
        assert d["inicio"].startswith("2024-01-08")
        assert 0 < len(d["operaciones"]) < 10 and d["veredictos"] == []
        for f in d["operaciones"]:  # entra el lunes a las 00:00 y sale el martes
            e = datetime.fromisoformat(f["entra"].replace("Z", "+00:00"))
            s = datetime.fromisoformat(f["sale"].replace("Z", "+00:00"))
            assert e.weekday() == 0 and e.hour == 0 and (s - e).days == 1
        n = reg._con.execute("SELECT COUNT(*) FROM prueba").fetchone()[0]
        otra = actualizar_papel_regla(c, a, reg, bajar=b, ahora=datetime(2024, 2, 20, tzinfo=UTC))
        assert otra["operaciones"] == d["operaciones"]
        assert reg._con.execute("SELECT COUNT(*) FROM prueba").fetchone()[0] == n
        d10 = actualizar_papel_regla(c, a, reg, bajar=b, ahora=datetime(2024, 3, 20, tzinfo=UTC))
        assert [v["operaciones"] for v in d10["veredictos"]] == [10]
        d20 = actualizar_papel_regla(c, a, reg, bajar=b, ahora=datetime(2024, 6, 1, tzinfo=UTC))
        assert [v["operaciones"] for v in d20["veredictos"]] == [10, 20]
        assert d20["veredictos"][0] == d10["veredictos"][0]  # la primera mirada no cambia
        assert d20["veredictos"][1]["media"] > d20["veredictos"][1]["media_resto"]  # el plantado
        assert d20["estado"] in ("verificada", "no_verificada")


def test_vela_revisada(tmp_path: Path) -> None:
    a = Almacen(tmp_path / "almacen")
    t = _d1()
    b = Binance(t)
    with Registro(a.raiz / "forja.sqlite") as reg:
        c = nuevo_papel_regla(a, reg, cargar_fichero(GRAFO), "BTCUSDT",
                              ahora=datetime(2024, 1, 3, tzinfo=UTC))  # fmt: skip
        actualizar_papel_regla(c, a, reg, bajar=b, ahora=datetime(2024, 2, 20, tzinfo=UTC))
        cols = {k: t.column(k).to_numpy().copy() for k in t.column_names}
        cols["close"][20] *= 1.01
        b.t = pa.table(cols)
        with pytest.raises(BarraRevisada):
            actualizar_papel_regla(c, a, reg, bajar=b, ahora=datetime(2024, 3, 1, tzinfo=UTC))


def test_la_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from cli.main import main

    monkeypatch.setenv("FORJA_DATA_STORE", str(tmp_path / "almacen"))
    assert main(["papel-regla"]) == 0
    assert "no hay ningún papel" in capsys.readouterr().out
    assert main(["papel-regla", "nuevo", str(GRAFO), "--data", "btcusdt"]) == 0
    assert "congelado" in capsys.readouterr().out
    assert main(["papel-regla", "nuevo", str(GRAFO), "--data", "BTCUSDT"]) == 1
