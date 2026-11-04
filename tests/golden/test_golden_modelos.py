"""Golden de los modelos congelados contra lo que midió MT5 (plan de la fase 3 §8), sin terminal.
Los valores salen de `tests/paridad/test_modelos_real.py` con `FORJA_ACTUALIZAR_GOLDEN=1`."""

import gzip
from pathlib import Path

import pytest

from core.mql.modelos import Onnx, evaluar
from tests.paridad import modelos_referencia as r

RUTA = Path(__file__).parent / "datos" / "modelos.csv.gz"


@pytest.mark.skipif(not RUTA.exists(), reason="aún sin medir en MT5")
def test_python_da_lo_que_midio_mt5() -> None:
    rejilla = r.rejilla()
    modelos = r.todos()
    with gzip.open(RUTA, "rt", encoding="ascii") as f:
        filas = [x.split(",") for x in f.read().splitlines() if x]
    assert len(filas) == len(rejilla) * len(modelos)
    for nombre, i, valor in filas:
        x = rejilla[int(i)]
        m = modelos[nombre]
        esperado = r.referencia_onnx(x) if isinstance(m, Onnx) else evaluar(m, x)
        tolerancia = 1e-5 if isinstance(m, Onnx) else 1e-9
        assert abs(float(valor) - esperado) <= tolerancia * max(1.0, abs(esperado)), (nombre, x)
