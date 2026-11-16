"""Regresión del contrato binario de hoy (versión 3, ADR-0057) con AUDNZD M5 (fase 15, §7.1).

La regla: «tras una barra grande a la baja + RSI < 30», largo a 3 barras, con el pago del 80 %. Las
cifras son las de la campaña binaria v3 y las de `forja binaria` de la fase 10 y 11
(`docs/banco/reproduccion-contrato-v3.md`). Si un cambio del contrato las mueve, esta prueba falla:
el contrato 3 no se toca (el seguimiento de AUDNZD sigue con él).

Es local: necesita el dataset de Dukascopy de AUDNZD en `data_store/`. Sin él, se salta. Solo mira
los datos anteriores al corte del holdout (2022-11-13T22:23:24Z): no abre ningún holdout.
"""

from pathlib import Path

import pytest

from core.binarias import medir, resultados, tramo_de_contratos
from core.campana import medir as cm
from core.campana.patrones import grafo, juntar, patrones
from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo
from core.data.remuestreo import TF_NS
from core.engine.mercado import construir
from core.flujos.backtest import a_ns, serie_conversion
from core.flujos.binarias import senal_y_direccion
from core.flujos.quantlab import recortar

RAIZ = Path(__file__).resolve().parents[2] / "data_store"
DATASET = "beb0dcc5f6dde441"  # el de la campaña v3 y el del seguimiento de AUDNZD
CORTE = "2022-11-13T22:23:24Z"  # el corte del holdout de AUDNZD, ya fijado en el registro
CLAVES = ("momentum:tras una barra grande a la baja", "senales:RSI < 30")

# (contratos, aciertos, acierto, base, p) por tramo. Sin filtro de spread (contrato 2) y con él (3).
ESPERADO = {
    "sin_anomalas=False": {
        "descubrimiento": (
            2424,
            1468,
            0.6056105610561056,
            0.4970005451000006,
            3.505375868697767e-07,
        ),
        "confirmacion": (
            2002,
            1211,
            0.6048951048951049,
            0.49936847856925193,
            4.5108053716278574e-06,
        ),
        "todo": (
            4426,
            2679,
            0.605286940804338,
            0.4979505470540587,
            1.2521276057482017e-11,
        ),
    },
    "sin_anomalas=True": {
        "descubrimiento": (
            2182,
            1305,
            0.5980751604032998,
            0.49711971710488795,
            3.30699555911681e-05,
        ),
        "confirmacion": (
            1619,
            971,
            0.5997529339098209,
            0.4994760514162252,
            0.00018060056287242206,
        ),
        "todo": (
            3801,
            2276,
            0.5987897921599579,
            0.4980532159281851,
            3.9806134134427843e-08,
        ),
    },
}


@pytest.fixture(scope="module")
def audnzd() -> tuple:
    almacen = Almacen(RAIZ)
    if not (RAIZ / "datasets" / DATASET).exists():
        pytest.skip(f"falta el dataset {DATASET} de AUDNZD (forja datos importar)")
    base = almacen.tf_base(almacen.manifiesto(DATASET), "AUDNZD")
    tabla = almacen.leer(DATASET, "AUDNZD", base)
    ts = tabla.column("ts").to_numpy()
    tabla = recortar(tabla, int(ts[0]), a_ns(CORTE), TF_NS[base])
    ficha = fichas_ejemplo()["AUDNZD"]
    m = construir(tabla, base, "M5", ficha, conversion=serie_conversion(almacen, ficha),
                  dataset_id=DATASET)  # fmt: skip
    pats = {p.clave: p for p in patrones("M5")}
    g = grafo(juntar([pats[c] for c in CLAVES]), "largo", "M5", simbolo="AUDNZD")
    senal, d = senal_y_direccion(g, m)
    return m, senal, d, cm.tramos(m, cm.REPARTO)


@pytest.mark.parametrize("sin_anomalas", [False, True])
def test_audnzd_m5_con_el_contrato_de_hoy(audnzd: tuple, sin_anomalas: bool) -> None:
    m, senal, d, t = audnzd
    assert d == 1 and int(senal.sum()) == 4970
    r = resultados(m, 3, sin_anomalas=sin_anomalas)
    tramos = {
        "descubrimiento": tramo_de_contratos(m, t.descubrimiento, t.frontera_ns, True, 3),
        "confirmacion": tramo_de_contratos(m, t.confirmacion, t.frontera_ns, False, 3),
        "todo": r.valido.copy(),
    }
    for nombre, tramo in tramos.items():
        x = medir(r, senal, d, 0.8, tramo)
        n, k, acierto, base, p = ESPERADO[f"sin_anomalas={sin_anomalas}"][nombre]
        assert (x.n, x.aciertos) == (n, k), nombre
        assert x.acierto == pytest.approx(acierto, rel=1e-12)
        assert x.base == pytest.approx(base, rel=1e-12)
        assert x.exigido == pytest.approx(1 / 1.8, rel=1e-12)
        assert x.p == pytest.approx(p, rel=1e-9)
