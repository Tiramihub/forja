"""GenomeLab de punta a punta (plan de la fase 7, §1; ADR-0051): solo dentro de muestra, cada
individuo en el registro con la familia de la base, y los ganadores heredan esa N."""

import json
from pathlib import Path

import pytest

from core.data.almacen import Almacen
from core.flujos.backtest import a_ns
from core.flujos.genoma import genoma_estrategia
from core.genome import ConfigGenoma
from core.graph.hash import hash_familia
from core.graph.migrar import cargar_fichero
from core.optimize.objetivo import Objetivo
from core.trials.registro import Registro
from core.validate.sinteticas import Ventaja, serie_sintetica
from tests.calibration import estrategias as e


@pytest.fixture
def almacen(tmp_path: Path) -> Path:
    t = serie_sintetica(dias=400, semilla=3, ventaja=Ventaja(hora=10, barras=4, delta=0.004))
    Almacen(tmp_path).escribir({("XAUUSD", "H1"): t}, fuente="dukascopy")
    return tmp_path


def test_genoma_registrado_y_ganadores_con_la_n_de_la_busqueda(almacen: Path) -> None:
    base = e.ventaja()
    cfg = ConfigGenoma(poblacion=8, generaciones=2, top=3)
    with Registro(almacen / "forja.sqlite") as reg:
        avances: list[tuple[int, int]] = []
        r = genoma_estrategia(base, "XAUUSD", almacen=Almacen(almacen), registro=reg, config=cfg,
                              objetivo=Objetivo(min_operaciones=5), semilla=1,
                              progreso=lambda a: avances.append((a.paso, a.pasos)))  # fmt: skip
        assert avances == [(1, 3), (2, 3), (3, 3)]
        d = r.datos
        assert a_ns(d["tramo"]["hasta"]) < a_ns(d["tramo"]["corte_holdout"])  # solo entreno
        familia = hash_familia(base)
        assert reg.contar(familia) == d["evaluados"] == r.pruebas
        assert r.ganadores
        for ruta in r.ganadores:
            g = cargar_fichero(ruta)
            # El ganador hereda la N de toda la búsqueda (ADR-0051).
            assert reg.contar(hash_familia(g)) >= d["evaluados"]
        # Repetirlo no suma: las mismas pruebas.
        r2 = genoma_estrategia(base, "XAUUSD", almacen=Almacen(almacen), registro=reg, config=cfg,
                               objetivo=Objetivo(min_operaciones=5), semilla=1)  # fmt: skip
        assert reg.contar(familia) == d["evaluados"]
        assert r2.datos["top"] == d["top"]
    guardado = json.loads((r.carpeta / "genoma.json").read_text(encoding="utf-8"))
    assert guardado["nota"] == "Resultados sobre datos pasados."
    assert len(guardado["historia"]) == cfg.generaciones + 1


def test_la_familia_madre_no_da_vueltas(tmp_path: Path) -> None:
    with Registro(tmp_path / "forja.sqlite") as reg:
        reg.enlazar_familia("a" * 64, "b" * 64, "prueba")
        reg.enlazar_familia("b" * 64, "a" * 64, "prueba")
        reg.enlazar_familia("c" * 64, "c" * 64, "prueba")  # consigo misma: nada
        assert reg.familias_de("a" * 64) == ["a" * 64, "b" * 64]
        assert reg.familias_de("c" * 64) == ["c" * 64]
