"""Lookahead del clasificador provisional de régimen (capa 7): con los datos cortados en t,
el régimen de cada barra hasta t sale idéntico."""

import numpy as np
import pytest

from core.engine.mercado import construir
from core.validate.config import ConfigRegimen
from core.validate.regimen import clasificar
from core.validate.sinteticas import serie_sintetica
from tests.calibration.estrategias import ficha_sintetica


@pytest.mark.parametrize("tf", ["H1", "H4"])
def test_regimen_sin_lookahead(tf: str) -> None:
    t = serie_sintetica(dias=500, semilla=21)
    cfg = ConfigRegimen()
    completo = clasificar(construir(t, "H1", tf, ficha_sintetica()), cfg)
    for corte in (2000, 5000, t.num_rows - 7):
        m = construir(t.slice(0, corte), "H1", tf, ficha_sintetica())
        parcial = clasificar(m, cfg)
        n = m.barra.n - 1  # la última barra del corte puede estar incompleta
        for campo in ("tendencia", "vol_alta", "valido"):
            a, b = getattr(parcial, campo)[:n], getattr(completo, campo)[:n]
            assert np.array_equal(a, b), (tf, corte, campo)
