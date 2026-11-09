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


def _markov(rng: np.random.Generator, n: int, entrar: float, seguir: float) -> np.ndarray:
    s = np.zeros(n, bool)
    for t in range(1, n):
        s[t] = rng.random() < (seguir if s[t - 1] else entrar)
    return s


def test_una_senal_en_rachas_no_cuenta_cada_barra() -> None:
    """Revisión del cierre de la 5a: una señal al azar que dura varias barras (Markov, ~16 % de
    las barras encendidas) daba significación en uno de cada tres casos. Contando los encendidos,
    sale sin ventaja como una señal al azar cualquiera."""
    sin_ventaja = 0
    casos = 60
    for k in range(casos):
        rng = np.random.default_rng(5000 + k)
        m = mercado(2000 + np.cumsum(rng.normal(0, 1.0, 24 * 120)))
        senal = _markov(rng, m.barra.n, 0.03, 0.85)
        e = estudiar(m, senal, direccion=1, atr=_atr(m), regimen=None, coste=0.0001,
                     n_variantes=1, n_perm=200, semilla=k)  # fmt: skip
        sin_ventaja += e.veredicto == "sin_ventaja"
    assert sin_ventaja >= 0.9 * casos, f"{sin_ventaja} de {casos}"


def test_la_tendencia_del_tramo_final_no_pasa_por_ventaja() -> None:
    """Revisión del cierre de la 5a: con el 30 % final alcista, una compra al azar pasaba el
    control fuera de muestra porque se comparaba con la base de todo el periodo."""
    pasan_fuera = 0
    casos = 30
    for k in range(casos):
        rng = np.random.default_rng(7000 + k)
        n = 24 * 120
        pasos = rng.normal(0, 1.0, n)
        pasos[int(0.7 * n) :] += 0.4
        m = mercado(2000 + np.cumsum(pasos))
        senal = rng.random(m.barra.n) < 0.04
        e = estudiar(m, senal, direccion=1, atr=_atr(m), regimen=None, coste=0.0001,
                     n_variantes=1, n_perm=200, semilla=k)  # fmt: skip
        oos = e.is_oos[1]
        pasan_fuera += oos.p is not None and oos.p < 0.05 and (oos.ventaja or 0) > 0
    assert pasan_fuera <= 0.15 * casos, f"{pasan_fuera} de {casos}"
