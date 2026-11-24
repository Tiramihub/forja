"""El papel de cartera hacia delante (ADR-0068): la regla K1 entra los lunes, sin lookahead, costes
y swap a mano, tope de nominal, velas revisadas, ponerse al día, idempotente y veredicto solo en las
semanas fijadas."""

from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pyarrow as pa
import pytest

from core.data.almacen import Almacen
from core.data.tiempo import Calendario
from core.flujos.papel_cartera import (
    DIA_NS,
    BarraRevisada,
    ConfigPapel,
    Panel,
    PapelYaExiste,
    actualizar_papel,
    grafo_k1,
    mercado_d1,
    neto,
    nuevo_papel,
    panel,
    pesos,
    reto_fxify,
    signos,
)
from core.trials.registro import Registro
from core.validate.sinteticas import serie_sintetica

SIMB = ("BTCUSDT", "ETHUSDT", "SOLUSDT")


def _serie(semilla: int, dias: int = 400) -> pa.Table:
    return serie_sintetica(dias=dias, semilla=semilla, tf="D1", sub=4, precio0=100.0,
                           spread=0.05, calendario=Calendario("UTC", "00:00"))  # fmt: skip


def _cfg(**k: object) -> ConfigPapel:
    return ConfigPapel(simbolos=SIMB, **k)  # type: ignore[arg-type]


class Binance:
    """Hace de Binance: las velas D1 cerradas (apertura + 1 día < ahora) desde `desde_ms`."""

    def __init__(self, tablas: dict[str, pa.Table]) -> None:
        self.tablas, self.llamadas = tablas, 0

    def __call__(self, s: str, tf: str, desde_ms: int, ahora_ms: int) -> pa.Table:
        self.llamadas += 1
        t = self.tablas[s]
        ts = t.column("ts").to_numpy()
        ok = (ts >= desde_ms * 10**6) & (ts + DIA_NS < ahora_ms * 10**6)
        return t.filter(pa.array(ok))


def test_k1_solo_cambia_los_lunes() -> None:
    m = mercado_d1(_serie(2), "BTCUSDT")
    s = signos(grafo_k1("BTCUSDT"), m)
    cambia = np.flatnonzero(np.diff(s) != 0) + 1
    cambia = cambia[cambia < m.barra.n - 1]  # el motor cierra al acabarse los datos (no cuenta)
    assert len(cambia) > 3
    assert (m.barra.dia_semana[cambia] == 0).all()


def test_sin_lookahead_en_senal_y_pesos() -> None:
    tablas = {s: _serie(i + 1) for i, s in enumerate(SIMB)}
    p = panel(tablas, _cfg())
    w = pesos(p, _cfg())
    k = 250
    cambiadas = {}
    for s, t in tablas.items():
        cols = {c: t.column(c).to_numpy().copy() for c in t.column_names}
        for c in cols:
            if c not in ("ts", "tick_volume"):
                cols[c][k + 1 :] *= 1.3  # desde la barra k + 1: la apertura de k + 1 cambia
        cambiadas[s] = pa.table(cols, schema=t.schema)
    p2 = panel(cambiadas, _cfg())
    w2 = pesos(p2, _cfg())
    assert (p.signo[: k + 1] == p2.signo[: k + 1]).all()
    assert np.allclose(w[: k + 1], w2[: k + 1])


def test_neto_a_mano() -> None:
    ts = np.array([0, 1, 4, 5]) * DIA_NS + 4 * DIA_NS  # lunes, martes, viernes, lunes (1970-01-05)
    rend = np.array([[0.01], [0.02], [-0.01], [0.0]])
    p = Panel(ts, ("BTCUSDT",), rend, np.ones((4, 1), np.int8), np.array([1, 0, 0, 1], bool))
    w = np.array([[0.5], [0.5], [0.5], [0.0]])
    c = _cfg(swap_anual=0.365)  # 0,1 % por día de calendario y unidad de nominal
    r = neto(p, w, c)
    dif = c.dif("BTCUSDT") / 2
    assert r[0] == pytest.approx(0.5 * 0.01 - 0.5 * dif - 0.5 * 0.001 * 1)
    assert r[1] == pytest.approx(0.5 * 0.02 - 0.5 * 0.001 * 3)  # del martes al viernes: 3 días
    assert r[2] == pytest.approx(-0.5 * 0.01 - 0.5 * 0.001 * 1)
    assert r[3] == pytest.approx(-0.5 * dif)  # cierra: paga el diferencial, ya sin swap


def test_tope_de_nominal() -> None:
    tablas = {s: _serie(i + 5) for i, s in enumerate(SIMB)}
    p = panel(tablas, _cfg())
    alto = pesos(p, _cfg(vol_objetivo=5.0, tope_bruto=0.3))
    assert np.abs(alto).sum(axis=1).max() <= 0.3 + 1e-12
    normal = pesos(p, _cfg())
    assert np.abs(normal).sum(axis=1).max() > 0


def test_reto_fxify() -> None:
    assert reto_fxify(np.full(20, 0.005)) == "pasa"
    assert reto_fxify(np.array([0.01, -0.031])) == "rompe_diaria"
    assert reto_fxify(np.full(30, -0.0025)) == "rompe_total"
    assert reto_fxify(np.array([0.001, -0.001])) == "en_curso"


def _preparar(tmp_path: Path) -> tuple[Almacen, Binance]:
    a = Almacen(tmp_path / "almacen")
    return a, Binance({s: _serie(i + 1, 600) for i, s in enumerate(SIMB)})


def test_congelar_actualizar_idempotente_y_veredicto(tmp_path: Path) -> None:
    a, binance = _preparar(tmp_path)
    cfg = _cfg(miradas=(9, 12), alfas=(0.01, 0.04))
    with Registro(a.raiz / "forja.sqlite") as reg:
        n0 = reg._con.execute("SELECT COUNT(*) FROM prueba").fetchone()[0]
        carpeta = nuevo_papel(a, reg, cfg, ahora=datetime(2015, 8, 5, 12, tzinfo=UTC))
        assert reg._con.execute("SELECT COUNT(*) FROM prueba").fetchone()[0] == n0 + 1
        with pytest.raises(PapelYaExiste):
            nuevo_papel(a, reg, cfg, ahora=datetime(2015, 8, 5, 12, tzinfo=UTC))
        # A las dos semanas y media: dos semanas completas, sin veredicto todavía.
        d = actualizar_papel(carpeta, a, reg, bajar=binance,
                             ahora=datetime(2015, 8, 26, 12, tzinfo=UTC))  # fmt: skip
        assert d["inicio"].startswith("2015-08-10")
        assert len(d["semanas"]) == 2 and d["veredictos"] == [] and d["estado"] == "en_curso"
        n1 = reg._con.execute("SELECT COUNT(*) FROM prueba").fetchone()[0]
        otra = actualizar_papel(carpeta, a, reg, bajar=binance,
                                ahora=datetime(2015, 8, 26, 12, tzinfo=UTC))  # fmt: skip
        assert otra["semanas"] == d["semanas"]
        assert reg._con.execute("SELECT COUNT(*) FROM prueba").fetchone()[0] == n1
        # Se pone al día de golpe: semana 9 (primera mirada) y 12 (segunda), nada entre medias.
        d9 = actualizar_papel(carpeta, a, reg, bajar=binance,
                              ahora=datetime(2015, 10, 14, 12, tzinfo=UTC))  # fmt: skip
        assert len(d9["semanas"]) == 9 and [v["semana"] for v in d9["veredictos"]] == [9]
        d6 = actualizar_papel(carpeta, a, reg, bajar=binance,
                              ahora=datetime(2015, 11, 4, 12, tzinfo=UTC))  # fmt: skip
        assert len(d6["semanas"]) == 12
        assert [v["semana"] for v in d6["veredictos"]] == [9, 12]
        assert d6["estado"] in ("verificada", "no_verificada")
        assert all(0 < v["p"] <= 1 and v["rotacion"]["desplazamientos"] > 0
                   for v in d6["veredictos"])  # fmt: skip
        assert d6["veredictos"][0] == d9["veredictos"][0]  # la mirada de la semana 9 no cambia
        assert d6["semanas"][:9] == d9["semanas"]  # las semanas pasadas no cambian
        for f in d6["semanas"]:
            assert {"neto", "martes", "solo_largo", "swap_10", "swap_30", "pesos"} <= set(f)


def test_una_vela_revisada_para(tmp_path: Path) -> None:
    a, binance = _preparar(tmp_path)
    with Registro(a.raiz / "forja.sqlite") as reg:
        carpeta = nuevo_papel(a, reg, _cfg(), ahora=datetime(2015, 8, 5, 12, tzinfo=UTC))
        hoy = datetime(2015, 8, 26, 12, tzinfo=UTC)
        actualizar_papel(carpeta, a, reg, bajar=binance, ahora=hoy)
        t = binance.tablas["ETHUSDT"]
        cols = {c: t.column(c).to_numpy().copy() for c in t.column_names}
        cols["close"][150] *= 1.01
        binance.tablas["ETHUSDT"] = pa.table(cols, schema=t.schema)
        with pytest.raises(BarraRevisada):
            actualizar_papel(carpeta, a, reg, bajar=binance,
                             ahora=datetime(2015, 9, 2, 12, tzinfo=UTC))  # fmt: skip


def test_la_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from cli.main import main

    monkeypatch.setenv("FORJA_DATA_STORE", str(tmp_path / "almacen"))
    assert main(["papel-cartera"]) == 0
    assert "no hay ningún papel" in capsys.readouterr().out
    assert main(["papel-cartera", "nuevo"]) == 0
    assert "congelado" in capsys.readouterr().out
    assert main(["papel-cartera", "nuevo"]) == 1  # el mismo día, el mismo papel: ya existe


def test_alfa_nw_a_mano() -> None:
    from core.flujos.papel_cartera import alfa_nw

    rng = np.random.default_rng(0)
    x = rng.normal(0, 0.02, 500)
    y = 0.004 + 0.5 * x + rng.normal(0, 0.01, 500)  # alfa del 0,4 % semanal: se ve
    a_, t_, p = alfa_nw(y, x)
    assert a_ == pytest.approx(0.004, abs=0.001) and t_ > 5 and p < 1e-6
    a0, _, p0 = alfa_nw(0.5 * x + rng.normal(0, 0.01, 500), x)  # sin alfa: no se ve
    assert abs(a0) < 0.002 and p0 > 0.01
