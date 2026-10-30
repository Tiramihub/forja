"""Meta de rendimiento de la Fase 2 (plan §9): 1.000 combinaciones de 10 años en H1, sobre la
base M15 real de XAUUSD, en menos de 30 s. Es local: necesita el dataset del almacén."""

import os
import time
from pathlib import Path

import pytest

from cli.config import raiz_almacen
from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo
from core.flujos.descarga import PREFIJO_NOTA
from core.optimize.espacio import Espacio
from core.optimize.evaluador import EvaluadorBacktest, Tarea
from core.optimize.metodos import sobol
from core.validate.particion import recortar
from tests.unit.test_optimizador import grafo

META_S = 30.0
DIEZ_ANIOS = 10 * 365 * 86_400 * 10**9


def _xauusd() -> object:
    almacen = Almacen(Path(raiz_almacen()))
    # La base M15 importada del vault, no un dataset descargado después en M1.
    candidatos = [
        m
        for m in almacen.listar()
        if "XAUUSD" in m.simbolos
        and m.fuente == "dukascopy"
        and not (m.nota or "").startswith(PREFIJO_NOTA)
    ]
    if not candidatos:
        pytest.skip("falta el dataset de XAUUSD (forja datos importar)")
    m = max(candidatos, key=lambda x: (x.creado, x.dataset_id))
    return almacen.leer(m.dataset_id, "XAUUSD", "M15")


@pytest.mark.skipif(
    os.environ.get("NUMBA_DISABLE_JIT") == "1", reason="sin compilar no se mide el rendimiento"
)
def test_mil_combinaciones_de_10_anios() -> None:
    t = _xauusd()
    ts = t.column("ts").to_numpy()  # type: ignore[attr-defined]
    t = recortar(t, int(ts[0]), int(ts[0]) + DIEZ_ANIOS, 15 * 60 * 10**9)  # type: ignore[arg-type]
    g = grafo(
        rapida={"valor": 10, "min": 5, "max": 50, "paso": 1, "optimizable": True},
        lenta={"valor": 100, "min": 60, "max": 300, "paso": 5, "optimizable": True},
        stop={"valor": 5.0, "min": 1.0, "max": 20.0, "paso": 0.5, "optimizable": True},
    )
    combos = sobol(Espacio.desde_grafo(g), 1000, 0)
    procesos = max(1, (os.cpu_count() or 2) // 2)
    inicio = time.perf_counter()
    with EvaluadorBacktest(Tarea(g, t, "M15", "H1", fichas_ejemplo()["XAUUSD"]), procesos) as ev:
        r = ev(combos)
    total = time.perf_counter() - inicio
    print(f"\n{len(r)} combinaciones de {t.num_rows} barras M15: {total:.1f} s")
    assert total < META_S, f"{total:.1f} s > {META_S} s"
