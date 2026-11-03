"""La conversión de divisa en todos los flujos (ADR-0028): un activo que gana en EUR con una
cuenta en USD se puede probar por cualquier comando, el manifiesto dice qué par convirtió y
el Vision Lab no ve los tipos de cambio del holdout."""

import json
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pytest

from cli.main import main
from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo
from core.engine.mercado import SerieConversion, construir
from core.engine.motor import ejecutar
from core.flujos.backtest import ErrorBacktest, serie_conversion
from core.graph.migrar import cargar_fichero
from core.trials.manifiesto import Manifiesto
from core.trials.registro import Registro
from core.validate.sinteticas import serie_sintetica
from core.validate.vision import ConfigVision, estres
from tests.calibration import estrategias as e

RAIZ = Path(__file__).resolve().parents[2]
FIXTURES = RAIZ / "tests" / "fixtures"
M15 = 15 * 60 * 10**9
T0 = 1_704_672_000 * 10**9  # lunes 2024-01-08 00:00 UTC
N = 96 * 120


def tabla(p0: float, semilla: int, vol: float, sp: float, valor: float | None = None) -> pa.Table:
    """Una serie M15; con `valor`, plana a ese precio (un tipo de cambio constante)."""
    rng = np.random.Generator(np.random.PCG64(semilla))
    c = p0 + np.cumsum(rng.normal(0, vol, N)) if valor is None else np.full(N, valor)
    o = np.r_[c[0], c[:-1]]
    r = np.abs(rng.normal(0, vol / 2, N)) if valor is None else np.zeros(N)
    h, lo = np.maximum(o, c) + r, np.minimum(o, c) - r
    return pa.table(
        {
            "ts": T0 + np.arange(N) * M15,
            "open": o, "high": h, "low": lo, "close": c,
            "ask_open": o + sp, "ask_high": h + sp, "ask_low": lo + sp, "ask_close": c + sp,
            "tick_volume": np.ones(N),
        }
    )  # fmt: skip


@pytest.fixture
def almacen(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Almacen:
    a = Almacen(tmp_path / "almacen")
    a.escribir({("GDAXI", "M15"): tabla(16_000.0, 1, 4.0, 1.0)}, fuente="dukascopy")
    a.escribir({("EURUSD", "M15"): tabla(1.1, 2, 0.0002, 0.0001)}, fuente="dukascopy")
    monkeypatch.setenv("FORJA_DATA_STORE", str(a.raiz))
    monkeypatch.chdir(tmp_path)
    fuente = FIXTURES / "grafos" / "valido_cruce_ema.json"
    (tmp_path / "cruce.json").write_text(fuente.read_text(encoding="utf-8"), encoding="utf-8")
    return a


def test_de_donde_sale_la_serie(almacen: Almacen) -> None:
    f = fichas_ejemplo()
    assert serie_conversion(almacen, f["XAUUSD"]) is None  # ya gana en USD
    assert serie_conversion(almacen, f["USDJPY"]) is None  # se convierte con su propio par
    s = serie_conversion(almacen, f["GDAXI"])
    assert s is not None and s.par == "EURUSD" and not s.invertida
    assert s.dataset_id == next(m.dataset_id for m in almacen.listar() if "EURUSD" in m.simbolos)
    assert s.valor[0] == pytest.approx(1.1, abs=0.01)
    # Con el dataset fijado, ese y no el más reciente.
    otra = tabla(0.0, 3, 0.0, 0.0, valor=2.0)
    nuevo = almacen.escribir({("EURUSD", "M15"): otra}, fuente="dukascopy")
    assert serie_conversion(almacen, f["GDAXI"], dataset_id=s.dataset_id).dataset_id == s.dataset_id  # type: ignore[union-attr]
    assert serie_conversion(almacen, f["GDAXI"]).dataset_id == nuevo.dataset_id  # type: ignore[union-attr]
    # Sin el par en el almacén, un error que dice cuál falta.
    with pytest.raises(ErrorBacktest, match="GBPUSD"):
        serie_conversion(
            almacen,
            f["GBPUSD"].model_copy(update={"divisa_beneficio": "GBP", "divisa_base": "EUR"}),
        )


def test_el_par_al_reves_se_invierte(tmp_path: Path) -> None:
    a = Almacen(tmp_path / "a")
    a.escribir({("USDCAD", "M15"): tabla(0.0, 1, 0.0, 0.0, valor=1.25)}, fuente="dukascopy")
    ficha = fichas_ejemplo()["XAUUSD"].model_copy(update={"divisa_beneficio": "CAD"})
    s = serie_conversion(a, ficha)
    assert s is not None and s.par == "USDCAD" and s.invertida
    assert s.valor[0] == pytest.approx(0.8)


def test_el_tipo_de_cambio_se_aplica_al_beneficio() -> None:
    # Con lote fijo: con riesgo en % el tamaño compensaría el tipo de cambio.
    g = cargar_fichero(RAIZ / "tests" / "paridad" / "estrategias" / "20_dos_lados_atr.json")
    t, f = tabla(16_000.0, 1, 4.0, 1.0), fichas_ejemplo()["GDAXI"]
    ts = t.column("ts").to_numpy()

    def neto(k: float) -> Any:
        conv = SerieConversion(ts, np.full(N, k))
        return ejecutar(g, construir(t, "M15", "H1", f, conversion=conv)).operaciones.column("neto")

    uno, dos = neto(1.0).to_numpy(), neto(2.0).to_numpy()
    assert len(uno) > 0 and dos == pytest.approx(2 * uno)


def test_hasta_corta_sin_mirar_adelante() -> None:
    s = SerieConversion(np.array([10, 20, 30], np.int64), np.array([1.0, 2.0, 3.0]), "EURUSD", "d")
    c = s.hasta(25)
    assert c.ts.tolist() == [10, 20] and c.par == "EURUSD" and c.dataset_id == "d"
    # Después del corte se queda con el último conocido.
    assert c.alinear(np.array([15, 28, 99], np.int64)).tolist() == [1.0, 2.0, 2.0]


def test_todos_los_flujos_con_un_activo_en_eur(
    almacen: Almacen, capsys: pytest.CaptureFixture[str]
) -> None:
    base = ["cruce.json", "--data", "GDAXI", "--tf", "H1"]
    assert main(["backtest", *base]) == 0
    assert main(["optimizar", *base, "--metodo", "sobol", "--presupuesto", "20",
                 "--min-operaciones", "0", "--procesos", "1"]) == 0  # fmt: skip
    assert main(["autopro", *base, "--presupuesto", "40", "--min-operaciones", "0",
                 "--procesos", "1"]) == 0  # fmt: skip
    assert "idénticos" in capsys.readouterr().out  # reproducible, con la misma conversión
    assert main(["validar", *base, "--rapida", "--procesos", "1"]) == 0
    assert main(["estres", *base, "--caminos", "3", "--horizonte", "20"]) == 0
    capsys.readouterr()

    eurusd = next(m.dataset_id for m in almacen.listar() if "EURUSD" in m.simbolos)
    carpetas = [p for p in (almacen.raiz / "resultados").iterdir() if p.is_dir()]
    manifiestos = [c / "manifest.json" for c in carpetas if (c / "manifest.json").exists()]
    assert len(manifiestos) >= 4
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        for ruta in manifiestos:
            m = Manifiesto.leer(ruta)
            assert m.conversion is not None, ruta
            assert (m.conversion.par, m.conversion.dataset_id) == ("EURUSD", eurusd)
            problemas = m.verificar(almacen=almacen, base=almacen.raiz.parent, registro=reg)
            assert not [p for p in problemas if p.startswith("conversion")], problemas
    validacion = next(c for c in carpetas if c.name.startswith("validacion-"))
    informe = json.loads((validacion / "informe.json").read_text(encoding="utf-8"))
    assert informe["conversion"]["dataset_id"] == eurusd


def test_el_manifiesto_detecta_un_par_que_ya_no_esta(almacen: Almacen) -> None:
    assert main(["backtest", "cruce.json", "--data", "GDAXI", "--tf", "H1"]) == 0
    ruta = next((almacen.raiz / "resultados").glob("*/manifest.json"))
    m = Manifiesto.leer(ruta)
    assert m.conversion is not None
    roto = m.model_copy(update={"conversion": m.conversion.model_copy(update={"dataset_id": "no"})})
    problemas = roto.verificar(almacen=almacen, base=almacen.raiz.parent)
    assert any(p.startswith("conversion") for p in problemas)


def test_un_activo_en_usd_no_lleva_conversion(almacen: Almacen) -> None:
    almacen.escribir({("XAUUSD", "M15"): tabla(2000.0, 4, 2.0, 0.3)}, fuente="dukascopy")
    assert main(["backtest", "cruce.json", "--data", "XAUUSD", "--tf", "H1"]) == 0
    ruta = next((almacen.raiz / "resultados").glob("*/manifest.json"))
    assert Manifiesto.leer(ruta).conversion is None


def test_el_vision_lab_no_ve_los_tipos_de_cambio_del_holdout(tmp_path: Path) -> None:
    """Los caminos caen después del corte: sin recortar, tomarían tipos de cambio reales de
    dentro del holdout. Con otros tipos después del corte, el resultado es el mismo."""
    t = serie_sintetica(dias=3 * 260, semilla=4)
    ts = t.column("ts").to_numpy()
    ficha = e.ficha_sintetica().model_copy(update={"divisa_beneficio": "EUR"})
    cfg = ConfigVision(caminos=3, horizonte_dias=30)
    corte = int(ts[0] + (ts[-1] - ts[0]) * 0.8)

    def netos(despues: float, antes: float, nombre: str) -> list[float]:
        valor = np.where(ts < corte - 7 * 86_400 * 10**9, 1.1, antes)
        valor = np.where(ts >= corte, despues, valor)
        with Registro(tmp_path / nombre / "forja.sqlite") as reg:
            r = estres(e.ventaja(), t, simbolo="SINT", ficha=ficha, tf_base="H1", tf="H1",
                       registro=reg, config=cfg, conversion=SerieConversion(ts, valor))  # fmt: skip
        out: list[float] = r.netos.tolist()
        return out

    base = netos(1.2, 1.2, "a")
    assert netos(9.0, 1.2, "b") == base  # lo de después del corte no entra
    assert netos(1.2, 1.5, "c") != base  # lo de antes, sí: la conversión se está usando
