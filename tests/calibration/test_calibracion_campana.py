"""Calibración de la campaña (plan de la fase 9, §8): la prueba que decide si se sigue.

- **Sin nada que encontrar:** 20 paseos aleatorios por toda la cadena (descubrimiento, corrección
  sobre toda la campaña, confirmación). Como mucho un 5 % de las hipótesis acaban confirmadas, más
  tres desviaciones binomiales, y menos aún pasan el coste.
- **Con un efecto plantado:** una hora con sesgo al alza y otra a la baja (sin deriva neta) en
  algunas series, que la cadena encuentra, confirma y ve que cubre costes; y una reversión tras
  una racha, cuya estrategia además pasa la validación completa.
"""

import math
from pathlib import Path
from typing import Any

import pyarrow as pa
import pytest

from core.campana import medir
from core.campana.patrones import grafo, patrones
from core.data.ficha import fichas_ejemplo
from core.engine.mercado import construir
from core.trials.registro import Registro
from core.validate.sinteticas import serie_sintetica
from tests.unit.test_campana import con_reversion_tras_racha, con_sesgo_horario

FICHA = fichas_ejemplo()["EURUSD"]
SERIES = 20
DIAS = 1300  # unos 5 años de lunes a viernes, como un activo real en H1


def _serie(semilla: int, sesgo: dict[int, float] | None = None) -> pa.Table:
    t = serie_sintetica(dias=DIAS, semilla=semilla, precio0=1.1, spread=0.00015)
    return con_sesgo_horario(t, sesgo) if sesgo else t


def _antes_del_holdout(t: pa.Table) -> pa.Table:
    return t.slice(0, int(t.num_rows * 0.8))  # el holdout de la suite es el último 20 %


def _campana(tablas: list[pa.Table]) -> list[tuple[int, medir.Descubierto, medir.Confirmado]]:
    pats = patrones("H1")
    filas: list[tuple[int, Any, Any, medir.Descubierto]] = []
    for k, t in enumerate(tablas):
        m = construir(_antes_del_holdout(t), "H1", "H1", FICHA)
        tr = medir.tramos(m)
        sen = medir.senales(m, pats)
        filas += [(k, m, tr, f) for f in medir.descubrir(m, pats, tr, sen)]
    medir.corregir([f for *_, f in filas])
    out = []
    for k, m, tr, f in filas:
        if f.hipotesis:
            p = next(x for x in pats if x.clave == f"{f.seccion}:{f.patron}")
            sen = medir.senales(m, [p])[p.clave]
            out.append((k, f, medir.confirmar(m, FICHA, tr, sen, 1 if f.ventaja > 0 else -1)))
    medir.corregir_confirmaciones([c for *_, c in out])
    return out


def test_sin_nada_que_encontrar_casi_nada_se_confirma() -> None:
    hip = _campana([_serie(100 + k) for k in range(SERIES)])
    n = len(hip)
    confirmadas = sum(c.confirmada for *_, c in hip)
    if n:
        tope = 0.05 + 3 * math.sqrt(0.05 * 0.95 / n)
        assert confirmadas / n <= tope, (confirmadas, n)
    assert sum(c.confirmada and c.cubre_coste for *_, c in hip) <= 1


def test_un_efecto_de_hora_plantado_se_encuentra_y_confirma() -> None:
    sesgo = {14: 0.0015, 15: -0.0015}
    tablas = [_serie(200 + k, sesgo if k < 3 else None) for k in range(8)]
    hip = _campana(tablas)
    buenas = {(k, f.patron, 1 if f.ventaja > 0 else -1)
              for k, f, c in hip if c.confirmada and c.cubre_coste}  # fmt: skip
    for k in range(3):
        assert (k, "14:00", 1) in buenas and (k, "15:00", -1) in buenas
    assert not any(k >= 3 for k, *_ in buenas)  # nada en las series sin efecto


def test_un_efecto_de_estado_plantado_se_encuentra_confirma_y_valida(tmp_path: Path) -> None:
    """Tras tres barras al alza, la siguiente baja (y al revés): la cadena lo encuentra y su
    estrategia pasa la suite completa (configuración de CI)."""
    plantada = con_reversion_tras_racha(_serie(201), 3, 0.0015)
    hip = _campana([plantada] + [_serie(210 + k) for k in range(3)])
    buenas = {(k, f.patron, 1 if f.ventaja > 0 else -1)
              for k, f, c in hip if c.confirmada and c.cubre_coste}  # fmt: skip
    assert (0, "tras 3 barras al alza", -1) in buenas
    assert (0, "tras 3 barras a la baja", 1) in buenas
    assert not any(k >= 1 for k, *_ in buenas)
    from core.validate.suite import ConfigValidacion, validar

    p = next(x for x in patrones("H1") if x.clave == "rachas:tras 3 barras al alza")
    with Registro(tmp_path / "forja.sqlite") as reg:
        cfg = ConfigValidacion.rapida()
        inf = validar(grafo(p, "corto", "H1"), plantada, simbolo="EURUSD", ficha=FICHA,
                      tf_base="H1", tf="H1", registro=reg, config=cfg)  # fmt: skip
    assert inf.veredicto in ("robusto", "moderado"), (inf.veredicto, inf.motivos)


@pytest.mark.parametrize("semilla", [1, 2])
def test_la_cadena_es_determinista(semilla: int) -> None:
    tablas = [_serie(300 + semilla), _serie(400 + semilla, {10: 0.002})]
    a, b = _campana(tablas), _campana(tablas)
    assert [(k, f.a_dict(), c.a_dict()) for k, f, c in a] == [
        (k, f.a_dict(), c.a_dict()) for k, f, c in b
    ]
