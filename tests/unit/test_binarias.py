"""El contrato binario (plan de la fase 10, §2): acierto sobre el precio medio, empates, punto de
equilibrio, rendimiento esperado, encendidos, tasa base y sin mirar más allá del vencimiento."""

from typing import Any

import numpy as np
import pyarrow as pa
import pytest

from core.binarias import (
    Resultados,
    encendidos,
    equilibrio,
    medir,
    rendimiento,
    resultados,
)
from core.data.ficha import fichas_ejemplo
from core.engine.mercado import construir
from core.validate.sinteticas import serie_sintetica


def _mercado(tabla: pa.Table) -> Any:
    return construir(tabla, "H1", "H1", fichas_ejemplo()["EURUSD"])


def _serie(dias: int = 200, semilla: int = 1) -> pa.Table:
    return serie_sintetica(dias=dias, semilla=semilla, precio0=1.1, spread=0.00015)


def test_equilibrio_y_rendimiento() -> None:
    assert equilibrio(0.8) == pytest.approx(1 / 1.8)
    assert rendimiento(0.6, 0.8) == pytest.approx(0.08)
    assert rendimiento(equilibrio(0.8), 0.8) == pytest.approx(0.0)


def test_cuenta_cada_encendido() -> None:
    s = np.array([0, 1, 1, 0, 1, 0, 1, 1, 1], bool)
    assert encendidos(s).nonzero()[0].tolist() == [1, 4, 6]


def test_sin_solapes() -> None:
    """Un contrato a 3 barras abierto tras la barra 0 vence al cierre de la 3: el siguiente puede
    salir de esa barra, no antes."""
    from core.binarias import contratos

    s = np.array([1, 0, 1, 0, 1, 0, 1, 0, 0, 0], bool)
    v = np.ones(10, bool)
    assert contratos(s, v, 1).nonzero()[0].tolist() == [0, 2, 4, 6]
    assert contratos(s, v, 3).nonzero()[0].tolist() == [0, 4]
    assert contratos(s, v, 5).nonzero()[0].tolist() == [0, 6]


def test_medida_a_mano() -> None:
    n = 400
    gana = np.zeros(n, bool)
    gana[::2] = True  # la base del largo: el 50 %
    r = Resultados(gana, ~gana, np.ones(n, bool), np.arange(n))
    senal = np.zeros(n, bool)
    senal[0:200:4] = True  # 50 encendidos, todos en barras pares: aciertan todos en largo
    m = medir(r, senal, +1, 0.8, np.ones(n, bool))
    assert (m.n, m.aciertos, m.acierto, m.base) == (50, 50, 1.0, 0.5)
    assert m.exigido == pytest.approx(1 / 1.8) and m.p < 1e-10
    assert m.rendimiento == pytest.approx(0.8)
    corto = medir(r, senal, -1, 0.8, np.ones(n, bool))
    assert corto.aciertos == 0 and corto.p == pytest.approx(1.0)


def test_la_tasa_base_sube_lo_exigido() -> None:
    """Si entrar en cualquier barra ya acierta el 70 %, la señal tiene que pasar del 70 %."""
    n = 1000
    gana = np.random.default_rng(0).random(n) < 0.7
    r = Resultados(gana, ~gana, np.ones(n, bool), np.arange(n))
    m = medir(r, np.arange(n) % 2 == 0, +1, 0.8, np.ones(n, bool))
    assert m.exigido == pytest.approx(m.base) and m.base > 0.65


def test_el_empate_pierde() -> None:
    t = _serie(10)
    cols = {k: t.column(k).to_numpy() for k in t.column_names}
    for k in cols:
        if k != "ts" and k != "tick_volume":
            cols[k] = np.full(len(cols[k]), 1.1 if not k.startswith("ask") else 1.1002)
    r = resultados(_mercado(pa.table(cols, schema=t.schema)), 3)
    assert r.valido.any() and not r.gana_largo.any() and not r.gana_corto.any()


def test_entra_en_la_apertura_siguiente_y_vence_al_cierre_de_t_mas_n() -> None:
    m = _mercado(_serie())
    b = m.barra
    for v in (1, 3, 5):
        r = resultados(m, v)
        t = 50
        assert r.gana_largo[t] == (b.mc()[t + v] > b.mo()[t + 1])
        assert r.fin[t] == t + v
        assert not r.valido[b.n - v :].any() and r.valido[b.n - v - 1]


def test_no_mira_mas_alla_del_vencimiento() -> None:
    t = _serie()
    m = _mercado(t)
    r = resultados(m, 3)
    k = 300  # se cambian los precios desde la barra 300: los contratos que vencen antes, igual
    cols = {c: t.column(c).to_numpy().copy() for c in t.column_names}
    for c in cols:
        if c not in ("ts", "tick_volume"):
            cols[c][k:] *= 1.05
    r2 = resultados(_mercado(pa.table(cols, schema=t.schema)), 3)
    antes = np.arange(m.barra.n) + 3 < k
    assert (r.gana_largo[antes] == r2.gana_largo[antes]).all()
