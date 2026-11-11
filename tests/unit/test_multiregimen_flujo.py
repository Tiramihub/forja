"""El diseñador multi-régimen de punta a punta (plan de la fase 7, §2; ADR-0051): solo dentro de
muestra, todo en el registro y la estrategia elegida con la N de la búsqueda."""

import json
from pathlib import Path

from core.data.almacen import Almacen
from core.flujos.backtest import a_ns
from core.flujos.multiregimen import cantera_biblioteca, multiregimen
from core.graph.hash import hash_familia
from core.graph.migrar import cargar_fichero
from core.graph.validar import validar
from core.optimize.multiregimen import ConfigMultiRegimen
from core.trials.registro import Registro
from core.validate.sinteticas import serie_sintetica

REF = Path(__file__).resolve().parents[1] / "paridad" / "estrategias"


def test_multiregimen_registrado(tmp_path: Path) -> None:
    Almacen(tmp_path).escribir({("XAUUSD", "H1"): serie_sintetica(dias=600, semilla=6)},
                               fuente="dukascopy")  # fmt: skip
    nombres = ("01_cruce_ema", "03_rsi_media", "08_sar_contraria", "20_dos_lados_atr")
    cand = {n: cargar_fichero(REF / f"{n}.json") for n in nombres}
    with Registro(tmp_path / "forja.sqlite") as reg:
        r = multiregimen("XAUUSD", "H1", almacen=Almacen(tmp_path), registro=reg, candidatas=cand,
                         config=ConfigMultiRegimen(min_operaciones=5))  # fmt: skip
        d = r.datos
        assert a_ns(d["tramo"]["hasta"]) < a_ns(d["tramo"]["corte_holdout"])
        assert len(d["estados"]) == 7 and d["candidatas"] == sorted(cand)
        if r.estrategia is not None:
            g = cargar_fichero(r.estrategia)
            assert validar(g) == []
            assert reg.contar(hash_familia(g)) >= len(d["combinaciones"]) + len(cand)
    guardado = json.loads((r.carpeta / "multiregimen.json").read_text(encoding="utf-8"))
    assert guardado["nota"] == "Resultados sobre datos pasados."


def test_la_cantera_de_la_biblioteca() -> None:
    c = cantera_biblioteca()
    assert "base-cruce_medias" in c and "ref-34_ia" not in c and "ref-11_ruptura_dia_oco" not in c


def test_la_n_llega_a_las_candidatas_de_otro_timeframe(tmp_path: Path) -> None:
    """Una candidata en H4 usada en H1 se registra en su familia de H1: el enlace de la búsqueda
    tiene que ir a esa (ADR-0051)."""
    Almacen(tmp_path).escribir({("XAUUSD", "H1"): serie_sintetica(dias=600, semilla=6)},
                               fuente="dukascopy")  # fmt: skip
    nombres = ("01_cruce_ema", "03_rsi_media", "08_sar_contraria")
    cand = {n: cargar_fichero(REF / f"{n}.json").model_copy(update={"timeframe": "H4"})
            for n in nombres}  # fmt: skip
    with Registro(tmp_path / "forja.sqlite") as reg:
        r = multiregimen("XAUUSD", "H1", almacen=Almacen(tmp_path), registro=reg, candidatas=cand,
                         config=ConfigMultiRegimen(min_operaciones=5))  # fmt: skip
        assert r.estrategia is not None
        g = cargar_fichero(r.estrategia)
        assert reg.contar(hash_familia(g)) >= len(r.datos["combinaciones"]) + len(cand)
