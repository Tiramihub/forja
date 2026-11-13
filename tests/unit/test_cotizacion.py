"""La vigilancia de la cotización (plan de la fase 11, §1): un spread que se abre más por un lado a
una hora fija crea un contrato falso sobre el precio medio; con la vigilancia sale marcado y, sin
esas barras, desaparece. Sin picos no se marca nada, y la referencia solo mira hacia atrás."""

from typing import Any

import numpy as np
import pyarrow as pa

from core.binarias import medir, resultados
from core.binarias.cotizacion import MIN_PREVIOS, SOSPECHOSA, anomalas, contrato_anomalo
from core.data.ficha import fichas_ejemplo
from core.engine.mercado import construir
from core.validate.sinteticas import serie_sintetica

SPREAD = 0.00015


def _mercado(tabla: pa.Table) -> Any:
    return construir(tabla, "H1", "H1", fichas_ejemplo()["EURUSD"])


def _con_rollover(tabla: pa.Table, hora: int = 0, pico: float = 20 * SPREAD) -> pa.Table:
    """El ask de la apertura se dispara en la barra de las `hora`:00 del bróker y vuelve a su sitio
    al cierre: el precio medio de la apertura sube sin que el mercado se mueva."""
    m = _mercado(tabla)
    sel = m.barra.hora_broker == hora * 60
    cols = {c: tabla.column(c).to_numpy().copy() for c in tabla.column_names}
    cols["ask_open"][sel] += pico
    cols["ask_high"][sel] = np.maximum(cols["ask_high"][sel], cols["ask_open"][sel])
    return pa.table(cols, schema=tabla.schema)


def _antes_de(m: Any, hora: int) -> np.ndarray:
    """La señal «la barra siguiente es la de las `hora`:00»: se enciende al cierre de la previa."""
    h = m.barra.hora_broker
    return np.r_[h[1:] == hora * 60, False]


def test_el_rollover_asimetrico_se_marca_y_sin_el_no_hay_contrato() -> None:
    m = _mercado(_con_rollover(serie_sintetica(dias=200, semilla=3, precio0=1.1, spread=SPREAD)))
    apertura, cierre = anomalas(m.barra)
    pico = m.barra.hora_broker == 0
    # Las primeras barras de la franja no tienen referencia; después, todas las del pico.
    assert apertura[pico][MIN_PREVIOS:].all() and not apertura[~pico].any() and not cierre.any()
    senal = _antes_de(m, 0)
    todo = np.ones(m.barra.n, bool)
    falso = medir(resultados(m, 1), senal, -1, 0.8, todo)
    assert falso.acierto > 0.7 and falso.p < 1e-6  # el artefacto: corto «gana» casi siempre
    anom = contrato_anomalo(m, 1)
    assert anom[senal].mean() > SOSPECHOSA
    limpio = medir(resultados(m, 1, sin_anomalas=True), senal, -1, 0.8, todo)
    assert limpio.n <= MIN_PREVIOS and limpio.p == 1.0  # sin esas barras no queda nada


def test_sin_picos_no_se_marca_nada() -> None:
    m = _mercado(serie_sintetica(dias=120, semilla=4, precio0=1.1, spread=SPREAD))
    apertura, cierre = anomalas(m.barra)
    assert not apertura.any() and not cierre.any()
    r = resultados(m, 3)
    assert r.anomalo is not None and not r.anomalo.any()
    assert (resultados(m, 3, sin_anomalas=True).valido == r.valido).all()


def test_la_referencia_solo_mira_hacia_atras() -> None:
    t = _con_rollover(serie_sintetica(dias=120, semilla=5, precio0=1.1, spread=SPREAD))
    m = _mercado(t)
    a1, c1 = anomalas(m.barra)
    k = m.barra.n // 2
    cols = {c: t.column(c).to_numpy().copy() for c in t.column_names}
    for c in ("ask_open", "ask_high", "ask_low", "ask_close"):
        cols[c][k:] += 50 * SPREAD  # el spread de después cambia mucho
    a2, c2 = anomalas(_mercado(pa.table(cols, schema=t.schema)).barra)
    assert (a1[:k] == a2[:k]).all() and (c1[:k] == c2[:k]).all()


def test_un_vencimiento_que_cae_en_el_pico() -> None:
    """El contrato a 3 barras que vence en el cierre de una barra anómala también es anómalo."""
    t = serie_sintetica(dias=80, semilla=6, precio0=1.1, spread=SPREAD)
    m = _mercado(t)
    sel = m.barra.hora_broker == 10 * 60
    cols = {c: t.column(c).to_numpy().copy() for c in t.column_names}
    cols["ask_close"][sel] += 20 * SPREAD
    cols["ask_high"][sel] = np.maximum(cols["ask_high"][sel], cols["ask_close"][sel])
    m = _mercado(pa.table(cols, schema=t.schema))
    _, cierre = anomalas(m.barra)
    anom = contrato_anomalo(m, 3)
    idx = np.flatnonzero(cierre)
    assert len(idx) > 10 and anom[idx - 3].all()
    assert not anom[idx - 2].any()  # vence una barra después: ni entra ni vence en el pico
