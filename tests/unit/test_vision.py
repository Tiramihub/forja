"""Vision Lab como estrés (ADR-0016, plan de la fase 2 §6): caminos por bootstrap de semanas
del bróker y con GARCH(1,1), el EA sobre ellos y el diseño sobre el futuro proyectado."""

import json
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pytest

from cli.main import main
from core.data.tiempo import DIA_NS, Calendario
from core.optimize.optimizador import ConfigOptimizacion
from core.trials.registro import Registro
from core.validate.sinteticas import Ventaja, serie_sintetica
from core.validate.vision import (
    ConfigVision,
    Historia,
    ajustar_garch,
    camino,
    disenar,
    estres,
)
from tests.calibration import estrategias as e
from tests.unit.test_backtest_cli import entorno  # noqa: F401  (fixture)

FICHA = e.ficha_sintetica()
VENTAJA = Ventaja(hora=10, barras=4, delta=0.0015)


def historia(tabla: Any) -> Historia:
    return Historia.desde_tabla(tabla, FICHA, "H1")


@pytest.mark.parametrize("modelo", ["bloques", "garch"])
def test_camino_coherente_y_determinista(modelo: str) -> None:
    t = serie_sintetica(dias=3 * 260, semilla=3)
    h = historia(t)
    cfg = ConfigVision(modelo=modelo, horizonte_dias=90)
    c = camino(h, cfg, np.random.default_rng([1, 2]))
    x = {k: c.column(k).to_numpy() for k in c.column_names}
    ts = x["ts"]
    fin = int(t.column("ts")[-1].as_py())
    # Empieza después de la historia, sin huecos hacia atrás, y dura el horizonte.
    assert ts[0] > fin and np.all(np.diff(ts) > 0)
    assert ts[-1] - ts[0] <= 90 * DIA_NS and ts[-1] - ts[0] > 80 * DIA_NS
    assert np.all(x["high"] >= np.maximum(x["open"], x["close"]) - 1e-12)
    assert np.all(x["low"] <= np.minimum(x["open"], x["close"]) + 1e-12)
    assert np.all(x["ask_close"] >= x["close"])
    # Los días de la semana con barras son los de la historia (se remuestrean semanas enteras).
    cal = Calendario(FICHA.zona_sesion, FICHA.cierre_diario)
    assert set(np.unique(cal.dia_semana(ts))) <= set(
        np.unique(cal.dia_semana(t.column("ts").to_numpy()))
    )
    # Determinista con la semilla, y otra semilla da otro camino.
    assert c.equals(camino(h, cfg, np.random.default_rng([1, 2])))
    assert not c.equals(camino(h, cfg, np.random.default_rng([1, 3])))


@pytest.mark.parametrize("modelo", ["bloques", "garch"])
def test_caminos_ordenados_con_base_m15(modelo: str) -> None:
    """Con base M15, retrasar la hora una hora solapa cuatro barras, no una: el camino tiene que
    seguir en orden estricto (antes `forja estres` fallaba con «columna ts no está ordenada»)."""
    from core.data.ficha import fichas_ejemplo
    from core.data.formato import a_canonico
    from scripts.almacen_sintetico import tabla

    # La ficha real de XAUUSD: su bróker cambia de hora (EET), que es lo que solapa barras.
    h = Historia.desde_tabla(a_canonico(tabla(dias=400)), fichas_ejemplo()["XAUUSD"], "M15")
    cfg = ConfigVision(modelo=modelo, horizonte_dias=365)
    for k in range(20):
        ts = camino(h, cfg, np.random.default_rng([0, 10, k])).column("ts").to_numpy()
        assert np.all(np.diff(ts) > 0), f"camino {k} desordenado"
        assert ts[-1] - ts[0] > 350 * DIA_NS  # no se pierde el horizonte por el arreglo


def test_garch_recupera_sus_parametros() -> None:
    rng = np.random.default_rng(0)
    w, a, b = 2e-6, 0.10, 0.85
    n = 4000
    r = np.empty(n)
    s2 = w / (1 - a - b)
    for i in range(n):
        r[i] = np.sqrt(s2) * rng.standard_normal()
        s2 = w + a * r[i] ** 2 + b * s2
    g = ajustar_garch(r)
    assert g.alfa == pytest.approx(a, abs=0.04) and g.beta == pytest.approx(b, abs=0.06)
    assert g.alfa + g.beta < 1
    assert len(g.sigma2) == n


def test_bloques_conserva_la_forma_intradia(tmp_path: Path) -> None:
    """La ventaja plantada vive dentro del día: un bootstrap de semanas enteras la conserva."""
    con = serie_sintetica(dias=4 * 260, semilla=7, vol_diaria=0.005, ventaja=VENTAJA)
    sin = serie_sintetica(dias=4 * 260, semilla=7, vol_diaria=0.005)
    cfg = ConfigVision(caminos=30, horizonte_dias=180)
    netos = []
    for i, t in enumerate((con, sin)):
        with Registro(tmp_path / f"r{i}" / "forja.sqlite") as reg:
            r = estres(e.ventaja(), t, simbolo="SINT", ficha=FICHA, tf_base="H1", tf="H1",
                       registro=reg, config=cfg, semilla=0)  # fmt: skip
        netos.append(r.netos)
    assert np.median(netos[0]) > 0 and np.mean(netos[0] > 0) > 0.8
    assert np.median(netos[1]) < np.median(netos[0])


def test_estres_registro_y_resultado(tmp_path: Path) -> None:
    t = serie_sintetica(dias=3 * 260, semilla=4, vol_diaria=0.005, ventaja=VENTAJA)
    cfg = ConfigVision(caminos=12, horizonte_dias=60)
    with Registro(tmp_path / "forja.sqlite") as reg:
        r = estres(e.ventaja(), t, simbolo="SINT", ficha=FICHA, tf_base="H1", tf="H1",
                   registro=reg, config=cfg, semilla=5)  # fmt: skip
        filas = reg._con.execute(
            "SELECT count(*), sum(cuenta_seleccion), min(tramo), max(tramo) FROM prueba"
        ).fetchone()
        # Una prueba de robustez por camino, en el tramo simulado: no suman a la N.
        assert tuple(filas) == (12, 0, "simulado", "simulado")
        assert reg.aperturas("SINT") == 0
    assert len(r.netos) == len(r.dd_pct) == 12
    b = r.bandas_equity
    assert all(np.all(np.asarray(b[p]) <= np.asarray(b[q]) + 1e-9) for p, q in
               (("p5", "p25"), ("p25", "p50"), ("p50", "p75"), ("p75", "p95")))  # fmt: skip
    # Mismo resultado con la misma semilla.
    with Registro(tmp_path / "otro.sqlite") as reg:
        r2 = estres(e.ventaja(), t, simbolo="SINT", ficha=FICHA, tf_base="H1", tf="H1",
                    registro=reg, config=cfg, semilla=5)  # fmt: skip
    assert r2.netos.tolist() == r.netos.tolist()


def _empalme_holdout(t: Any, otra: Any) -> Any:
    ts = t.column("ts").to_numpy()
    corte = int(ts[int(len(ts) * 0.85)])
    a = t.filter(pa.array(ts < corte))
    b = otra.filter(pa.array(otra.column("ts").to_numpy() >= corte))
    return pa.concat_tables([a, b.select(a.column_names).cast(a.schema)])


def test_los_caminos_no_ven_el_holdout(tmp_path: Path) -> None:
    base = serie_sintetica(dias=3 * 260, semilla=4)
    cambiada = _empalme_holdout(base, serie_sintetica(dias=3 * 260, semilla=40))
    cfg = ConfigVision(caminos=4, horizonte_dias=30)
    netos = []
    for i, t in enumerate((base, cambiada)):
        with Registro(tmp_path / f"r{i}" / "forja.sqlite") as reg:
            r = estres(e.ventaja(), t, simbolo="SINT", ficha=FICHA, tf_base="H1", tf="H1",
                       registro=reg, config=cfg, semilla=0)  # fmt: skip
        netos.append(r.netos.tolist())
    assert netos[0] == netos[1]


def test_disenar_sobre_los_caminos_cuenta_como_seleccion(tmp_path: Path) -> None:
    t = serie_sintetica(dias=3 * 260, semilla=4, vol_diaria=0.005, ventaja=VENTAJA)
    cfg = ConfigVision(caminos=4, horizonte_dias=60)
    with Registro(tmp_path / "forja.sqlite") as reg:
        r = disenar(e.ventaja(), t, simbolo="SINT", ficha=FICHA, tf_base="H1", tf="H1",
                    registro=reg, config=cfg, optimizacion=ConfigOptimizacion(metodo="rejilla"),
                    semilla=0)  # fmt: skip
        filas = reg._con.execute(
            "SELECT tipo, tramo, cuenta_seleccion FROM prueba GROUP BY tipo, tramo"
        ).fetchall()
    assert [tuple(f) for f in filas] == [("optimizacion", "simulado", 1)]
    assert r.top and r.evaluadas == 25  # las 5 × 5 salidas por tiempo


def test_estres_cli(entorno: Path, capsys: pytest.CaptureFixture[str]) -> None:  # noqa: F811
    args = ["estres", "cruce.json", "--data", "XAUUSD", "--tf", "H1", "--caminos", "5"]
    assert main([*args, "--horizonte", "20"]) == 0
    salida = capsys.readouterr().out
    assert "Escenarios simulados a partir del pasado. No es una predicción." in salida
    assert "precisión" not in salida and "fiabilidad" not in salida
    carpeta = next((entorno / "almacen" / "resultados").glob("estres-*"))
    html = (carpeta / "reporte.html").read_text(encoding="utf-8")
    assert "No es una predicción" in html and "precisión" not in html
    datos = json.loads((carpeta / "estres.json").read_text(encoding="utf-8"))
    assert len(datos["netos"]) == 5 and datos["modelo"] == "bloques"
