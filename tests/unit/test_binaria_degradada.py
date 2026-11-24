"""La ejecución degradada de una binaria (fase 19, ADR-0066): entra un minuto tarde (la apertura
de la M1 siguiente a la de entrada) pagando medio diferencial en contra, y el vencimiento se cuenta
desde esa entrada. Caso conocido, equivalencia sin retraso, huecos y sin mirar más allá del
vencimiento."""

from typing import Any

import numpy as np
import pyarrow as pa
import pytest

from core.binarias import CONTRATO_3, CONTRATO_4, resultados_de, resultados_degradados
from core.data.ficha import fichas_ejemplo
from core.engine.mercado import construir
from core.validate.sinteticas import serie_sintetica

MIN = 60 * 10**9


def _tabla(dias: int = 3, semilla: int = 3) -> pa.Table:
    return serie_sintetica(dias=dias, semilla=semilla, tf="M1", sub=4, precio0=1.1,
                           spread=0.00012)  # fmt: skip


def _mercado(t: pa.Table) -> Any:
    return construir(t, "M1", "M5", fichas_ejemplo()["EURUSD"])


@pytest.mark.parametrize("contrato", [CONTRATO_3, CONTRATO_4])
def test_sin_retraso_ni_diferencial_es_la_medida_de_siempre(contrato: str) -> None:
    m = _mercado(_tabla())
    for v in (1, 2, 3):
        r = resultados_de(m, v, contrato)
        d = resultados_degradados(m, v, contrato, retraso=0, medio_diferencial=False)
        ok = r.valido & d.valido
        assert ok.sum() > 0.9 * r.valido.sum()
        assert (d.gana_largo[ok] == r.gana_largo[ok]).all()
        assert (d.gana_corto[ok] == r.gana_corto[ok]).all()
        assert not (d.valido & ~r.valido).any()


def test_caso_conocido_a_mano() -> None:
    m = _mercado(_tabla())
    b = m.base
    mo, mc = b.mo(), b.mc()
    medio = (b.ao - b.o) / 2
    v = 2
    d = resultados_degradados(m, v, CONTRATO_3)
    t = 40
    e = int(m.i1[t]) + 1  # un minuto después de la apertura de t + 1
    assert b.ts[e] == m.barra.ts[t + 1] + MIN
    j = int(np.searchsorted(b.ts, b.ts[e] + v * 5 * MIN - MIN))
    assert b.ts[j] == b.ts[e] + v * 5 * MIN - MIN  # la M1 que cierra al vencer
    assert d.valido[t]
    assert d.gana_largo[t] == (mc[j] > mo[e] + medio[e])
    assert d.gana_corto[t] == (mc[j] < mo[e] - medio[e])


def test_el_medio_diferencial_solo_puede_restar_aciertos() -> None:
    m = _mercado(_tabla(dias=10))
    sin = resultados_degradados(m, 2, CONTRATO_3, medio_diferencial=False)
    con = resultados_degradados(m, 2, CONTRATO_3)
    assert not (con.gana_largo & ~sin.gana_largo).any()
    assert not (con.gana_corto & ~sin.gana_corto).any()
    assert con.gana_largo.sum() + con.gana_corto.sum() < sin.gana_largo.sum() + sin.gana_corto.sum()


def test_sin_la_m1_de_entrada_o_de_vencimiento_no_vale() -> None:
    t = _tabla()
    m = _mercado(t)
    e = int(m.i1[40]) + 1
    quitar = np.ones(t.num_rows, bool)
    quitar[e] = False  # falta la M1 de la entrada retrasada
    m2 = _mercado(t.filter(pa.array(quitar)))
    d = resultados_degradados(m2, 2, CONTRATO_3)
    k = int(np.searchsorted(m2.barra.ts, m.barra.ts[40]))
    assert m2.barra.ts[k] == m.barra.ts[40] and not d.valido[k]


def test_no_mira_mas_alla_del_vencimiento_retrasado() -> None:
    t = _tabla(dias=5)
    m = _mercado(t)
    v = 3
    d = resultados_degradados(m, v, CONTRATO_3)
    k = 900  # desde la M1 900 se cambian los precios
    cols = {c: t.column(c).to_numpy().copy() for c in t.column_names}
    for c in cols:
        if c not in ("ts", "tick_volume"):
            cols[c][k:] *= 1.05
    d2 = resultados_degradados(_mercado(pa.table(cols, schema=t.schema)), v, CONTRATO_3)
    ts_k = m.base.ts[k]
    # el contrato de t entra en ts[t+1] + 1 min y vence al cierre de la M1 de ts[t+1] + v·5 min
    fin = m.barra.ts[1:] + v * 5 * MIN
    antes = np.r_[fin < ts_k, False]
    assert antes.sum() > 50
    assert (d.gana_largo[antes] == d2.gana_largo[antes]).all()
    assert (d.valido[antes] == d2.valido[antes]).all()


def test_pide_m1_de_base() -> None:
    t = serie_sintetica(dias=3, semilla=1, tf="M5", sub=4, precio0=1.1, spread=0.00012)
    m = construir(t, "M5", "M15", fichas_ejemplo()["EURUSD"])
    with pytest.raises(ValueError, match="M1"):
        resultados_degradados(m, 2, CONTRATO_3)
