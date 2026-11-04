"""Golden de los nodos contra lo que midió MT5 (plan de la fase 3, §4), sin terminal.

Los valores salen de `tests/paridad/test_golden_nodos.py` con `FORJA_ACTUALIZAR_GOLDEN=1`: el
modo diagnóstico del EA generado, en el Strategy Tester. Aquí se recalcula el motor sobre las
mismas barras y se compara: las señales, exactas; los números, con error relativo < 1e-6.
"""

import gzip
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import pytest

from core.data.ficha import FichaSimbolo
from core.engine.compilar import evaluar_series
from core.engine.mercado import construir
from core.graph.migrar import cargar_fichero
from core.mql.paridad import divergencias_de_nodos

RAIZ = Path(__file__).resolve().parents[2]
DATOS = Path(__file__).parent / "datos"
FAMILIAS = sorted((RAIZ / "tests" / "paridad" / "familias").glob("*.json"))
BASE = "M15"
MARGEN_NS = 30 * 86_400 * 10**9


@pytest.mark.parametrize("fichero", FAMILIAS, ids=lambda f: f.stem)
def test_familia(fichero: Path) -> None:
    ruta = DATOS / f"nodos_{fichero.stem}.csv.gz"
    if not ruta.exists():
        pytest.fail(f"falta el golden de {fichero.stem}: mídelo con FORJA_ACTUALIZAR_GOLDEN=1")
    g = cargar_fichero(fichero)
    simbolo = g.simbolo_por_defecto or "XAUUSD"
    ficha = FichaSimbolo.model_validate_json(
        (DATOS / f"ficha_{simbolo}.json").read_text(encoding="utf-8")
    )
    tabla = pq.read_table(DATOS / f"barras_{simbolo}_{BASE}.parquet")
    with gzip.open(ruta, "rt", encoding="ascii") as f:
        columnas = f.readline().strip().split(",")[1:]
    datos = np.loadtxt(ruta, delimiter=",", skiprows=1, ndmin=2)
    ts = datos[:, 0].astype(np.int64)
    mt5 = {c: datos[:, k + 1] for k, c in enumerate(columnas)}
    m = construir(tabla, BASE, g.timeframe, ficha)
    ev = evaluar_series(g, m)
    motor = {f"{n}.{p}": np.asarray(v, np.float64) for (n, p), v in ev.valores.items()}
    divergencias = divergencias_de_nodos(ts, mt5, m.barra.ts, motor, int(ts[0]) + MARGEN_NS)
    assert not divergencias, "\n".join(f"{k}: {v}" for k, v in divergencias.items())
