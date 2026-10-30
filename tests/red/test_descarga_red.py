"""Pruebas con red del descargador (marca `red`; se omiten en CI).

    uv run pytest -m red tests/red

Comparan lo que baja Dukascopy con los datasets del vault que ya están en el almacén:
EURUSD, GBPUSD, USDJPY, XAUUSD y GDAXI en M15, ES y NQ en M1. El divisor, la hora y los lados
bid y ask tienen que coincidir casi exactamente; si no, se para (docs/datos.md).
"""

import json
import os
from datetime import date
from pathlib import Path

import pytest

from core.data.almacen import Almacen
from core.data.descargar import Limitador, pedir
from core.data.descargar.binance import Descargador as DescargadorBinance
from core.data.descargar.binance import Opciones as OpcionesBinance
from core.data.descargar.catalogo import buscar, cargar
from core.data.descargar.comparar import a_marco, comparar_barras, remuestrear_utc
from core.data.descargar.dukascopy import API, CABECERAS, Descargador, Opciones
from scripts.comparar_descarga import SIETE, comparar_mes, dataset_vault

pytestmark = pytest.mark.red

ALMACEN = Path(os.environ.get("FORJA_ALMACEN_REFERENCIA", r"D:\forja\data_store"))
MES = date(2024, 3, 1)
MIN_PCT_IGUALES = 99.9  # «casi exactamente»; en la práctica sale 100


@pytest.fixture(scope="module")
def almacen() -> Almacen:
    if not (ALMACEN / "datasets").is_dir():
        pytest.skip(f"no hay almacén de referencia en {ALMACEN}")
    return Almacen(ALMACEN)


@pytest.mark.parametrize("simbolo", SIETE)
def test_un_mes_coincide_barra_a_barra_con_el_vault(
    simbolo: str, almacen: Almacen, tmp_path: Path
) -> None:
    try:
        dataset_vault(almacen, simbolo)
    except SystemExit:
        pytest.skip(f"el almacén de referencia no tiene {simbolo}")
    c, _ = comparar_mes(simbolo, MES, almacen, tmp_path / "cache")
    assert c.comunes > 1000
    assert c.pct_iguales >= MIN_PCT_IGUALES, c.por_columna
    # Solo puede diferir en las pausas diarias (barras sin volumen que el vault conserva)
    assert c.solo_descargadas <= 0.01 * c.comunes
    assert c.solo_referencia <= 0.01 * c.comunes


def test_la_escala_del_catalogo_es_la_que_dice_dukascopy_hoy() -> None:
    datos = pedir(f"{API}/instruments", cabeceras=CABECERAS, limitador=Limitador(0))
    assert datos is not None
    vivos = {i["code"]: i for i in json.loads(datos)["instruments"]}
    errores = []
    for m in cargar().mercados:
        if m.fuente != "dukascopy":
            continue
        if m.codigo not in vivos:
            errores.append(f"{m.simbolo}: {m.codigo} ya no existe")
        elif vivos[m.codigo]["priceScale"] != m.escala:
            errores.append(
                f"{m.simbolo}: catálogo {m.escala}, Dukascopy {vivos[m.codigo]['priceScale']}"
            )
    assert not errores, errores


def test_los_ticks_agregados_dan_las_velas_del_dia(tmp_path: Path) -> None:
    """El plan B del descargador (ticks) coincide con las velas diarias."""
    m = buscar(cargar(), "EURUSD")
    d = Descargador(m.codigo, tmp_path, escala_esperada=m.escala,
                    opciones=Opciones(intervalo_s=0.1, minimo_disco_bytes=1))  # fmt: skip
    dia = date(2024, 1, 3)
    velas = d.bajar_dia(dia)
    bid, ask, _ = d._dia_por_ticks(dia)
    assert velas.bid is not None and bid is not None and ask is not None and velas.ask is not None
    n = {int(t): i for i, t in enumerate(velas.bid.ts)}
    for k, t in enumerate(bid.ts):
        i = n[int(t)]
        assert bid.close[k] == velas.bid.close[i] and bid.high[k] == velas.bid.high[i]
        assert ask.open[k] == velas.ask.open[i] and ask.low[k] == velas.ask.low[i]


def test_binance_un_mes_de_btcusdt_con_su_checksum(tmp_path: Path) -> None:
    d = DescargadorBinance("BTCUSDT", tmp_path, opciones=OpcionesBinance(minimo_disco_bytes=1))
    r = d.descargar(date(2024, 1, 1), date(2024, 2, 1))
    assert r.tabla.num_rows == 31 * 24 * 60
    cierre = a_marco(r.tabla)["close"]
    assert 35_000 < cierre.min() < cierre.max() < 50_000  # BTC en enero de 2024


def test_remuestreo_de_una_semana_cuadra_con_el_vault(almacen: Almacen, tmp_path: Path) -> None:
    """Misma comprobación que arriba con otra ventana (2020-03, el mes del pánico), para el
    EURUSD: un divisor o una hora desplazada se verían en una semana volátil."""
    m = buscar(cargar(), "EURUSD")
    d = Descargador(m.codigo, tmp_path, escala_esperada=m.escala,
                    opciones=Opciones(intervalo_s=0.1, minimo_disco_bytes=1))  # fmt: skip
    bajado = remuestrear_utc(a_marco(d.descargar(date(2020, 3, 9), date(2020, 3, 14)).tabla), 15)
    try:
        dataset_id, tf = dataset_vault(almacen, "EURUSD")
    except SystemExit:
        pytest.skip("el almacén de referencia no tiene EURUSD")
    ref = a_marco(almacen.leer(dataset_id, "EURUSD", tf))
    ref = ref.filter((ref["ts"] >= bajado["ts"].min()) & (ref["ts"] <= bajado["ts"].max()))
    c = comparar_barras(bajado, ref, simbolo="EURUSD", punto=1e-5)
    assert c.comunes > 400 and c.pct_iguales >= MIN_PCT_IGUALES
