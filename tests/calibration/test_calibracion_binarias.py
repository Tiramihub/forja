"""Calibración de la campaña binaria (plan de la fase 10, §7).

- **Sin nada que encontrar:** paseos aleatorios por la cadena entera (descubrimiento, corrección,
  parejas y confirmación): ningún contrato confirmado por encima del punto de equilibrio.
- **Con un efecto plantado** de acierto conocido (tras tres barras al alza la siguiente baja, cerca
  del 65 % de las veces): lo encuentra y lo confirma solo donde está.
"""

from typing import Any

import pyarrow as pa
import pytest

from core.binarias import campana as cb
from core.campana import medir
from core.campana.patrones import patrones
from core.data.ficha import fichas_ejemplo
from core.engine.mercado import construir
from core.validate.sinteticas import serie_sintetica
from tests.unit.test_campana import con_reversion_tras_racha

FICHA = fichas_ejemplo()["EURUSD"]
TF = "M15"
DIAS = 900
PAGO = 0.8


def _serie(semilla: int) -> pa.Table:
    return serie_sintetica(dias=DIAS, semilla=semilla, tf=TF, precio0=1.1, spread=0.00015)


def _cadena(tablas: list[pa.Table]) -> list[tuple[int, cb.FilaBinaria, Any, bool]]:
    pats = patrones(TF)
    por: list[tuple[int, Any, Any, dict[str, Any], list[cb.FilaBinaria]]] = []
    todas: list[cb.FilaBinaria] = []
    for k, t in enumerate(tablas):
        m = construir(t.slice(0, int(t.num_rows * 0.8)), TF, TF, FICHA)
        tr = medir.tramos(m)
        sen = medir.senales(m, pats)
        filas = cb.descubrir(m, pats, tr, sen, (1, 3, 5), PAGO)
        por.append((k, m, tr, sen, filas))
        todas += filas
    cb.corregir(todas)
    pares_todas: list[tuple[int, cb.FilaBinaria]] = []
    for k, m, tr, sen, filas in por:
        pares_todas += [
            (k, p) for p in cb.parejas(m, [f for f in filas if f.hipotesis], tr, sen, PAGO)
        ]
    cb.corregir([p for _, p in pares_todas])
    hip = [(k, f) for k, _, _, _, filas in por for f in filas if f.hipotesis]
    hip += [(k, p) for k, p in pares_todas if p.hipotesis]
    medidas = []
    for k, f in hip:
        _, m, tr, sen, _ = por[k]
        medidas.append(cb.confirmar(m, f, tr, sen, PAGO))
    ok = cb.corregir_confirmaciones(medidas)
    return [(k, f, x, o) for (k, f), x, o in zip(hip, medidas, ok, strict=True)]


def test_sin_nada_que_encontrar_no_se_confirma_ningun_contrato() -> None:
    res = _cadena([_serie(500 + k) for k in range(6)])
    assert not [r for r in res if r[3]], [(r[1].patron, r[1].vencimiento) for r in res if r[3]]


@pytest.mark.parametrize("semilla", [601])
def test_un_efecto_plantado_se_encuentra_y_confirma(semilla: int) -> None:
    plantada = con_reversion_tras_racha(_serie(semilla), 3, 0.0004)
    res = _cadena([plantada, _serie(semilla + 1), _serie(semilla + 2)])
    buenas = {(k, f.patron, f.vencimiento, f.direccion) for k, f, x, ok in res if ok}
    assert (0, "tras 3 barras al alza", 1, -1) in buenas
    assert (0, "tras 3 barras a la baja", 1, 1) in buenas
    assert not any(k >= 1 for k, *_ in buenas)
    x = next(x for k, f, x, ok in res if ok and f.patron == "tras 3 barras al alza" and k == 0
             and f.vencimiento == 1)  # fmt: skip
    assert x.acierto > 0.6 > x.exigido and x.rendimiento > 0
