"""Series sintéticas de la calibración (§14): OHLC coherente, determinismo y lo plantado."""

import numpy as np
import pyarrow as pa
import pytest

from core.data.tiempo import DIA_NS, Calendario
from core.validate.sinteticas import Ventaja, serie_sintetica

CAL = Calendario()


def columnas(t: pa.Table) -> dict[str, np.ndarray]:
    return {c: t.column(c).to_numpy() for c in t.column_names}


def test_ohlc_coherente_y_continuo() -> None:
    x = columnas(serie_sintetica(dias=40, semilla=1))
    assert len(x["ts"]) == 40 * 24
    assert np.all(x["high"] >= np.maximum(x["open"], x["close"]))
    assert np.all(x["low"] <= np.minimum(x["open"], x["close"]))
    # Sin gaps: cada barra abre en el cierre anterior (camino continuo).
    assert np.allclose(x["open"][1:], x["close"][:-1])
    assert np.allclose(x["ask_close"] - x["close"], 0.02)
    # Sin barras en el fin de semana del bróker.
    assert not CAL.fin_de_semana(x["ts"]).any()
    assert len(np.unique(CAL.dia(x["ts"]))) == 40


def test_determinista_por_semilla() -> None:
    a = serie_sintetica(dias=10, semilla=7)
    assert a.equals(serie_sintetica(dias=10, semilla=7))
    assert not a.equals(serie_sintetica(dias=10, semilla=8))


def test_deriva_plantada() -> None:
    sube = columnas(serie_sintetica(dias=2600, semilla=3, deriva_anual=0.3))["close"]
    plana = columnas(serie_sintetica(dias=2600, semilla=3))["close"]
    # 10 años con +30 % anual de deriva en el log: unos +3 sobre el camino sin deriva.
    assert np.log(sube[-1] / plana[-1]) == pytest.approx(3.0, abs=1e-6)


def test_ventaja_plantada_en_su_hora() -> None:
    """A las 10 del bróker, las 4 barras siguientes siguen a la barra anterior: en media,
    +0,001 por barra a favor; fuera de esa ventana no hay nada."""
    v = Ventaja(hora=10, barras=4, delta=0.004)
    x = columnas(serie_sintetica(dias=1000, semilla=5, vol_diaria=0.005, ventaja=v))
    hora = (CAL.broker(x["ts"]) % DIA_NS) // (3600 * 10**9)
    r = np.log(x["close"] / x["open"])
    k = np.flatnonzero(hora == 10)
    k = k[(k > 0) & (k + 4 <= len(r))]
    signo = np.sign(r[k - 1])
    a_favor = np.concatenate([signo * r[k + b] for b in range(4)])
    assert a_favor.mean() == pytest.approx(0.001, abs=2e-4)
    dentro = (hora >= 10) & (hora < 14)
    assert abs(r[~dentro].mean()) < 1e-4
    assert abs(r[dentro].mean()) < 2e-4  # sin dirección fija: no es una deriva


def test_errores() -> None:
    with pytest.raises(ValueError):
        serie_sintetica(dias=0, semilla=1)
    with pytest.raises(ValueError):
        serie_sintetica(dias=5, semilla=1, sub=1)
