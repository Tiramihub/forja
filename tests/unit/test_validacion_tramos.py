"""Capas 1-3 de la suite (§9): métricas por tramo, walk-forward y embudo."""

import itertools
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from core.data.remuestreo import TF_NS
from core.trials.registro import Registro
from core.validate.config import ConfigValidacion, ConfigWalkForward, Umbrales
from core.validate.contexto import Contexto
from core.validate.embudo import embudo
from core.validate.sinteticas import Ventaja, serie_sintetica
from core.validate.tramos import MetricasTramo, metricas_tramo
from core.validate.walkforward import ventanas, walkforward
from tests.calibration import estrategias as e

ANIO = int(365.25 * 86_400 * 10**9)
H1 = TF_NS["H1"]

_ABIERTOS: list[Registro] = []


def _abrir(ruta: Path) -> Registro:
    r = Registro(ruta)
    _ABIERTOS.append(r)
    return r


@pytest.fixture(autouse=True)
def _cerrar_registros() -> Iterator[None]:
    yield
    while _ABIERTOS:
        _ABIERTOS.pop().cerrar()


def contexto(tmp_path: Path, tabla: Any, grafo: Any, **k: Any) -> Contexto:
    ts = tabla.column("ts").to_numpy()
    reg = Registro(tmp_path / "forja.sqlite")
    return Contexto(
        grafo=grafo,
        tabla=tabla,
        simbolo="SINT",
        ficha=e.ficha_sintetica(),
        tf_base="H1",
        tf="H1",
        registro=reg,
        raiz=tmp_path,
        corte_ns=int(ts[-1]) + H1,
        **k,
    )


# --- ventanas ---------------------------------------------------------------------


def test_ventanas_rodantes_y_ancladas() -> None:
    cfg = ConfigWalkForward(is_anios=4, oos_anios=1)
    rod, reducidas = ventanas(0, 11 * ANIO, cfg, "rodante")
    assert not reducidas and len(rod) == 7
    assert (rod[0].is_desde, rod[0].is_hasta, rod[0].oos_desde, rod[0].oos_hasta) == (
        0,
        4 * ANIO,
        4 * ANIO,
        5 * ANIO,
    )
    assert rod[-1].oos_hasta == 11 * ANIO
    # Los tramos de prueba van seguidos, sin huecos ni solapes.
    assert all(a.oos_hasta == b.oos_desde for a, b in itertools.pairwise(rod))
    assert all(v.is_hasta - v.is_desde == 4 * ANIO for v in rod)
    anc, _ = ventanas(0, 11 * ANIO, cfg, "anclado")
    assert all(v.is_desde == 0 and v.is_hasta == v.oos_desde for v in anc)
    assert [v.oos_desde for v in anc] == [v.oos_desde for v in rod]


def test_ventanas_reducidas_si_no_caben() -> None:
    """Con menos historia que 4 + 3 años, se mantiene la proporción 4:1 con 3 ventanas."""
    cfg = ConfigWalkForward(is_anios=4, oos_anios=1, min_ventanas=3)
    vs, reducidas = ventanas(0, 7 * ANIO // 2, cfg, "rodante")
    assert reducidas and len(vs) == 3
    largo = vs[0].oos_hasta - vs[0].oos_desde
    assert vs[0].is_hasta - vs[0].is_desde == pytest.approx(4 * largo, abs=4)
    assert vs[-1].oos_hasta <= 7 * ANIO // 2


# --- métricas por tramo -----------------------------------------------------------


def test_metricas_por_tramo_cuadran_con_el_total(tmp_path: Path) -> None:
    tabla = serie_sintetica(dias=600, semilla=4)
    ctx = contexto(tmp_path, tabla, e.azar(1, "ambos", probabilidad=0.05))
    ej = ctx.ejecutar(None, ctx.desde, ctx.fin)
    medio = ctx.desde + (ctx.fin - ctx.desde) // 2
    a, b = metricas_tramo(ej, ctx.desde, medio), metricas_tramo(ej, medio, ctx.fin)
    total = metricas_tramo(ej, ctx.desde, ctx.fin)
    assert a.operaciones + b.operaciones == total.operaciones > 50
    assert a.neto + b.neto == pytest.approx(total.neto)
    neto = ej.operaciones.column("neto").to_numpy()
    pf = neto[neto > 0].sum() / -neto[neto < 0].sum()
    assert total.pf == pytest.approx(pf)
    # Sin el mejor año y sin el 5 % de mejores operaciones.
    mejores = np.sort(neto)[::-1][: int(np.ceil(0.05 * len(neto)))]
    assert total.neto_sin_mejores_5pct == pytest.approx(neto.sum() - mejores.sum())
    assert total.neto_sin_mejor_anio <= total.neto


def test_el_holdout_no_entra_en_el_contexto(tmp_path: Path) -> None:
    tabla = serie_sintetica(dias=50, semilla=1)
    ts = tabla.column("ts").to_numpy()
    with pytest.raises(ValueError, match="holdout"):
        Contexto(
            grafo=e.ventaja(),
            tabla=tabla,
            simbolo="SINT",
            ficha=e.ficha_sintetica(),
            tf_base="H1",
            tf="H1",
            registro=_abrir(tmp_path / "r.sqlite"),
            raiz=tmp_path,
            corte_ns=int(ts[-10]),
        )


# --- walk-forward -----------------------------------------------------------------


def test_walkforward_con_ventaja_plantada(tmp_path: Path) -> None:
    v = Ventaja(hora=10, barras=4, delta=0.0008)
    tabla = serie_sintetica(dias=6 * 260, semilla=7, vol_diaria=0.005, ventaja=v)
    ctx = contexto(tmp_path, tabla, e.ventaja())
    cfg = ConfigValidacion.rapida()
    res = walkforward(ctx, cfg.walkforward, cfg.optimizacion)
    rod = res["rodante"]
    assert rod.reducidas and len(rod.ventanas) == 3
    assert rod.pct_rentables >= 60
    assert rod.wfe is not None and rod.wfe > 0.5
    assert len(rod.dias_oos) == len(rod.retornos_oos) > 200
    # Cada ventana se reoptimizó en su tramo de entrenamiento y quedó en el registro.
    tramos = {f["tramo"] for f in ctx.registro._con.execute("SELECT tramo FROM prueba")}
    assert {"wf_0", "wf_1", "wf_2"} <= tramos
    ultima = ctx.registro._con.execute("SELECT max(hasta) FROM prueba").fetchone()[0]
    assert ultima is not None


# --- embudo -----------------------------------------------------------------------


def tramo(**k: Any) -> MetricasTramo:
    base = {
        "desde": 0,
        "hasta": 1,
        "operaciones": 200,
        "neto": 1000.0,
        "pf": 1.5,
        "sharpe": 1.0,
        "retorno_anual_pct": 10.0,
        "max_dd_pct": 10.0,
        "neto_sin_mejor_anio": 500.0,
        "neto_sin_mejores_5pct": 300.0,
    }
    return MetricasTramo(**(base | k))


def test_embudo_aprueba_y_muere_en_el_primer_fallo() -> None:
    u = Umbrales()
    ok = embudo(tramo(), tramo(operaciones=60), tramo(operaciones=260), None, u)
    assert ok.superado and ok.primer_fallo is None
    estados = {f.clave: f.estado for f in ok.filtros}
    assert estados["antisobreajuste_abajo"] == estados["walkforward"] == "no_aplica"
    # Sharpe fuera de muestra bajo: muere ahí, y los filtros siguientes no se evalúan.
    malo = embudo(tramo(), tramo(sharpe=0.3), tramo(), None, u)
    assert not malo.superado and malo.primer_fallo == "rendimiento_oos"
    assert malo.filtros[-1].clave == "rendimiento_oos"


@pytest.mark.parametrize(
    ("is_", "oos", "total", "clave"),
    [
        ({}, {}, {"max_dd_pct": 40.0}, "riesgo"),
        ({}, {"operaciones": 20}, {}, "muestra"),
        ({}, {}, {"operaciones": 90}, "muestra"),
        ({"sharpe": -0.1}, {}, {}, "base"),
        ({}, {}, {"pf": 1.1}, "costes"),
        ({}, {}, {"neto_sin_mejor_anio": -1.0}, "concentracion"),
        ({}, {}, {"neto_sin_mejores_5pct": -1.0}, "concentracion"),
    ],
)
def test_embudo_filtros_que_matan(
    is_: dict[str, Any], oos: dict[str, Any], total: dict[str, Any], clave: str
) -> None:
    r = embudo(tramo(**is_), tramo(**oos), tramo(**total), None, Umbrales())
    assert r.primer_fallo == clave


def test_embudo_advertencias_no_matan() -> None:
    # Sharpe fuera de muestra de 3,5 con 80 operaciones: sospecha de suerte; 3,5 / 1,0 > 1,5.
    r = embudo(tramo(), tramo(sharpe=3.5, operaciones=80), tramo(), None, Umbrales())
    estados = {f.clave: f.estado for f in r.filtros}
    assert r.superado
    assert estados["suerte"] == "advertencia" and estados["antisobreajuste_arriba"] == "advertencia"


def test_embudo_con_walkforward() -> None:
    class WF:
        def __init__(self, wfe: float | None, pct: float) -> None:
            self.wfe, self.pct_rentables = wfe, pct

    u = Umbrales()
    assert embudo(tramo(), tramo(), tramo(), {"rodante": WF(0.8, 70)}, u).superado
    r = embudo(tramo(), tramo(), tramo(), {"rodante": WF(0.3, 70)}, u)
    assert r.primer_fallo == "antisobreajuste_abajo"
    r = embudo(tramo(), tramo(), tramo(), {"rodante": WF(0.8, 70), "anclado": WF(0.8, 50)}, u)
    assert r.primer_fallo == "walkforward"
    assert embudo(tramo(), tramo(), tramo(), {"rodante": WF(None, 70)}, u).primer_fallo == (
        "antisobreajuste_abajo"
    )
