"""Calibración del Quant Lab (plan de la fase 5, §7): una señal al azar sale «sin ventaja» en al
menos el 95 % de los casos. Paseos aleatorios distintos, señales al azar de frecuencia variable y
las dos direcciones; todo determinista por semilla."""

import numpy as np

from core.quantlab import estudiar
from tests.unit.test_quantlab import _atr, mercado

CASOS = 100


def test_las_senales_al_azar_salen_sin_ventaja() -> None:
    sin_ventaja = 0
    for k in range(CASOS):
        rng = np.random.default_rng(1000 + k)
        m = mercado(2000 + np.cumsum(rng.normal(0, 1.0, 24 * 120)))
        senal = rng.random(m.barra.n) < rng.uniform(0.01, 0.08)
        e = estudiar(m, senal, direccion=1 if k % 2 else -1, atr=_atr(m), regimen=None,
                     coste=0.0001, n_variantes=1, n_perm=200, semilla=k)  # fmt: skip
        sin_ventaja += e.veredicto == "sin_ventaja"
    assert sin_ventaja >= 0.95 * CASOS, f"{sin_ventaja} de {CASOS}"
