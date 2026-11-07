"""Descargador de Dukascopy sin red: decodificadores con muestras reales, agregación de ticks,
caché, reanudación y comprobación del divisor."""

import gzip
import json
import urllib.error
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from core.data.descargar import Cache
from core.data.descargar.dukascopy import (
    Descargador,
    EscalaInconsistente,
    Opciones,
    agregar_ticks_m1,
    decodificar_ticks_bi5,
    decodificar_ticks_json,
    decodificar_velas_bi5,
    decodificar_velas_json,
    escala_de,
    metadatos_instrumento,
    primer_dia_m1,
)
from tests.unit.test_descargar_comun import Respuesta, error_http

F = Path(__file__).parents[1] / "fixtures" / "dukascopy"
DIA = date(2024, 1, 2)
MS_DIA = int(datetime(2024, 1, 2, tzinfo=UTC).timestamp() * 1000)


def fx(nombre: str) -> bytes:
    return (F / nombre).read_bytes()


# --------------------------------------------------------------------------------------
# Decodificadores: muestras reales de EUR/USD del 2024-01-02
# --------------------------------------------------------------------------------------


def test_escala_de_acepta_el_ruido_de_los_float() -> None:
    assert escala_de(1e-5) == 5
    assert escala_de(0.001) == 3
    assert escala_de(0.1) == 1
    assert escala_de(0.010000000000000002) == 2
    with pytest.raises(ValueError, match="potencia de diez"):
        escala_de(0.3)
    with pytest.raises(ValueError, match="no válido"):
        escala_de(0.0)


def test_velas_bi5_orden_ohlc_y_divisor() -> None:
    """El `.bi5` guarda open, CLOSE, low, high (en ese orden) como enteros de 1e-5."""
    v = decodificar_velas_bi5(fx("EURUSD_2024-01-02_BID_candles_min_1_60.bi5"), DIA, 5)
    assert len(v) == 60
    assert v.ts[0] == MS_DIA * 10**6
    assert v.ts[1] - v.ts[0] == 60 * 10**9
    # Primera barra: registro (0, 110366, 110374, 110366, 110376, 102.37)
    assert (v.open[0], v.close[0], v.low[0], v.high[0]) == (1.10366, 1.10374, 1.10366, 1.10376)
    assert v.volumen[0] == pytest.approx(102.37, rel=1e-6)
    assert np.all(v.low <= np.minimum(v.open, v.close))
    assert np.all(v.high >= np.maximum(v.open, v.close))
    assert v.volumen.sum() == pytest.approx(3844.35, rel=1e-6)


def test_velas_bi5_ask_es_mayor_que_bid() -> None:
    bid = decodificar_velas_bi5(fx("EURUSD_2024-01-02_BID_candles_min_1_60.bi5"), DIA, 5)
    ask = decodificar_velas_bi5(fx("EURUSD_2024-01-02_ASK_candles_min_1_60.bi5"), DIA, 5)
    assert np.all(ask.close >= bid.close)
    assert ask.open[0] == 1.1037


def test_velas_bi5_con_otro_divisor_da_otros_precios() -> None:
    """Un divisor mal puesto no da error, solo precios falsos: por eso se comprueba."""
    v = decodificar_velas_bi5(fx("EURUSD_2024-01-02_BID_candles_min_1_60.bi5"), DIA, 3)
    assert v.open[0] == pytest.approx(110.366)


def test_velas_bi5_rechaza_un_fichero_truncado() -> None:
    import lzma

    crudo = lzma.compress(b"\x00" * 25)
    with pytest.raises(ValueError, match="múltiplo de 24"):
        decodificar_velas_bi5(crudo, DIA, 5)
    assert len(decodificar_velas_bi5(b"", DIA, 5)) == 0


def test_velas_json_igual_que_bi5() -> None:
    """Las dos fuentes de Dukascopy dan las mismas barras."""
    obj = json.loads(fx("EURUSD_2024-01-02_BID_candles_60.json"))
    j, escala = decodificar_velas_json(obj)
    b = decodificar_velas_bi5(fx("EURUSD_2024-01-02_BID_candles_min_1_60.bi5"), DIA, 5)
    assert escala == 5
    assert np.array_equal(j.ts, b.ts)
    for c in ("open", "high", "low", "close"):
        assert np.array_equal(getattr(j, c), getattr(b, c)), c
    assert np.allclose(j.volumen, b.volumen, atol=1e-4)


def test_velas_json_vacio() -> None:
    v, escala = decodificar_velas_json({"times": []})
    assert len(v) == 0 and escala == 0


def test_ticks_bi5_y_json_coinciden() -> None:
    t5 = decodificar_ticks_bi5(
        fx("EURUSD_2024-01-02_10h_ticks_300.bi5"), datetime(2024, 1, 2, 10, tzinfo=UTC), 5
    )
    tj, escala = decodificar_ticks_json(json.loads(fx("EURUSD_2024-01-02_10h_ticks_300.json")))
    assert escala == 5
    assert len(t5.ts_ms) == 300
    assert t5.ts_ms[0] == MS_DIA + 10 * 3_600_000 + 224
    assert (t5.ask[0], t5.bid[0]) == (1.1015, 1.10149)
    assert np.array_equal(t5.ts_ms, tj.ts_ms)
    assert np.array_equal(t5.ask, tj.ask) and np.array_equal(t5.bid, tj.bid)
    assert np.allclose(t5.vol_bid, tj.vol_bid, rtol=1e-6)
    assert np.allclose(t5.vol_ask, tj.vol_ask, rtol=1e-6)


def test_agregar_ticks_m1_con_resultado_conocido() -> None:
    """Los 300 primeros ticks de las 10:00 caen en 4 minutos. Valores calculados a mano."""
    t = decodificar_ticks_bi5(
        fx("EURUSD_2024-01-02_10h_ticks_300.bi5"), datetime(2024, 1, 2, 10, tzinfo=UTC), 5
    )
    bid = agregar_ticks_m1(t.ts_ms, t.bid, t.vol_bid)
    assert len(bid) == 4
    assert bid.ts[0] == (MS_DIA + 10 * 3_600_000) * 10**6
    assert bid.open.tolist() == [1.10149, 1.10164, 1.10144, 1.10138]
    assert bid.high.tolist() == [1.1017, 1.10164, 1.10147, 1.10139]
    assert bid.low.tolist() == [1.10144, 1.10137, 1.10135, 1.10121]
    assert bid.close.tolist() == [1.10166, 1.10144, 1.10137, 1.10121]
    assert bid.volumen == pytest.approx([320.97, 498.87, 405.27, 146.34], rel=1e-5)
    ask = agregar_ticks_m1(t.ts_ms, t.ask, t.vol_ask)
    assert ask.open[0] == 1.1015 and ask.close[3] == 1.10123


def test_agregar_ticks_m1_pequeno_y_con_minuto_vacio() -> None:
    ts = np.array([0, 10_000, 59_999, 180_000, 200_000], np.int64)  # el minuto 2 no tiene ticks
    precio = np.array([5.0, 7.0, 4.0, 6.0, 8.0])
    v = agregar_ticks_m1(ts, precio, np.ones(5))
    assert v.ts.tolist() == [0, 180_000 * 10**6]
    assert v.open.tolist() == [5.0, 6.0] and v.close.tolist() == [4.0, 8.0]
    assert v.high.tolist() == [7.0, 8.0] and v.low.tolist() == [4.0, 6.0]
    assert v.volumen.tolist() == [3.0, 2.0]
    assert len(agregar_ticks_m1(np.empty(0, np.int64), np.empty(0), np.empty(0))) == 0


# --------------------------------------------------------------------------------------
# Servidor falso: sirve la muestra de EUR/USD con la fecha del día pedido
# --------------------------------------------------------------------------------------


class Servidor:
    """`urlopen` falso de la API de exportación. `dias_sin_datos` responde 404; el ask va
    unos puntos por encima del bid."""

    def __init__(
        self,
        escala: int = 5,
        sin_datos: set[str] | None = None,
        ticks_en: set[str] | None = None,
    ) -> None:
        self.peticiones: list[str] = []
        self.escala = escala
        self.sin_datos = sin_datos or set()
        self.ticks_en = ticks_en or set()  # días «sin velas pero con ticks»
        self.velas = json.loads(fx("EURUSD_2024-01-02_BID_candles_60.json"))
        self.ticks = json.loads(fx("EURUSD_2024-01-02_10h_ticks_300.json"))

    def __call__(self, peticion: Any, timeout: float = 0) -> Respuesta:
        url: str = peticion.full_url
        self.peticiones.append(url)
        partes = url.split("/")
        if "/candles/minute/" in url:
            lado, a, m, d = partes[-4], int(partes[-3]), int(partes[-2]), int(partes[-1])
            dia = date(a, m, d)
            if dia.isoformat() in self.sin_datos or dia.isoformat() in self.ticks_en:
                raise error_http(404)
            obj = dict(self.velas)
            obj["timestamp"] = int(datetime(a, m, d, tzinfo=UTC).timestamp() * 1000)
            obj["multiplier"] = 10.0**-self.escala
            if lado == "ASK":
                for k in ("open", "high", "low", "close"):
                    obj[k] = obj[k] + 4e-5
            return Respuesta(json.dumps(obj).encode())
        if "/ticks/" in url:
            a, m, d, h = (int(x) for x in partes[-4:])
            if date(a, m, d).isoformat() not in self.ticks_en or h not in (11, 12):
                raise error_http(404)
            obj = dict(self.ticks)
            obj["timestamp"] = int(datetime(a, m, d, h, tzinfo=UTC).timestamp() * 1000)
            return Respuesta(json.dumps(obj).encode())
        if "/instruments/" in url:
            return Respuesta(
                json.dumps(
                    {
                        "code": partes[-1],
                        "priceScale": 5,
                        "pipValue": 1e-4,
                        "holidays": [1, 2, 3],
                        "histories": [
                            {"period": "TICK", "from": 1052074800000},
                            {"period": "MINUTE", "from": 1052074800000},
                        ],
                    }
                ).encode()
            )
        raise AssertionError(f"URL inesperada: {url}")


def descargador(
    tmp_path: Path, srv: Servidor, escala_esperada: int | None = 5, **kw: Any
) -> Descargador:
    return Descargador(
        "EUR-USD",
        tmp_path / "cache",
        escala_esperada=escala_esperada,
        opciones=Opciones(intervalo_s=0, hilos=2, minimo_disco_bytes=1, **kw),
        abrir=srv,
        dormir=lambda s: None,
        hoy=date(2024, 6, 1),
    )


def test_descarga_junta_bid_y_ask_por_hora(tmp_path: Path) -> None:
    srv = Servidor()
    r = descargador(tmp_path, srv).descargar(date(2024, 1, 2), date(2024, 1, 4))
    t = r.tabla
    assert t.num_rows == 120  # dos días de 60 barras de muestra
    assert t.schema.names == [
        "ts", "open", "high", "low", "close", "ask_open", "ask_high",
        "ask_low", "ask_close", "tick_volume", "spread",
    ]  # fmt: skip
    bid, ask = t.column("open").to_numpy(), t.column("ask_open").to_numpy()
    assert bid[0] == 1.10366 and ask[0] == pytest.approx(1.10370)
    assert np.all(np.diff(t.column("ts").to_numpy()) > 0)
    assert r.informe["dias_con_datos"] == 2 and r.informe["escala_decimales"] == 5
    assert r.informe["barras_sin_ask"] == 0
    assert len(srv.peticiones) == 4  # 2 días × (bid + ask)


def test_reanuda_desde_la_cache_sin_pedir_nada(tmp_path: Path) -> None:
    srv = Servidor()
    primera = descargador(tmp_path, srv).descargar(date(2024, 1, 2), date(2024, 1, 5))
    n = len(srv.peticiones)
    segunda = descargador(tmp_path, srv).descargar(date(2024, 1, 2), date(2024, 1, 5))
    assert len(srv.peticiones) == n  # ni una petición más
    assert segunda.tabla.equals(primera.tabla)
    assert segunda.origen == primera.origen


def test_reanuda_un_rango_ampliado_pidiendo_solo_lo_nuevo(tmp_path: Path) -> None:
    srv = Servidor()
    descargador(tmp_path, srv).descargar(date(2024, 1, 2), date(2024, 1, 4))
    srv.peticiones.clear()
    descargador(tmp_path, srv).descargar(date(2024, 1, 2), date(2024, 1, 6))
    dias = {u.rsplit("/", 1)[-1] for u in srv.peticiones}
    assert dias == {"4", "5"}  # el 6 es sábado: no se pide


def test_los_404_se_anotan_y_no_se_repiten(tmp_path: Path) -> None:
    srv = Servidor(sin_datos={"2024-01-03"})
    d = descargador(tmp_path, srv, ticks_si_faltan=False)
    r = d.descargar(date(2024, 1, 2), date(2024, 1, 5))
    assert r.informe["dias_sin_datos"] == 1
    assert Cache(tmp_path / "cache").leer("dukascopy/jetta/EUR-USD/2024/01/03_BID.json.gz") == b""
    n = len(srv.peticiones)
    descargador(tmp_path, srv, ticks_si_faltan=False).descargar(date(2024, 1, 2), date(2024, 1, 5))
    assert len(srv.peticiones) == n


def test_no_pide_el_dia_en_curso_ni_lo_guarda(tmp_path: Path) -> None:
    srv = Servidor()
    d = descargador(tmp_path, srv)
    d._hoy = date(2024, 1, 3)
    d.descargar(date(2024, 1, 2), date(2024, 1, 10))
    assert {u.rsplit("/", 1)[-1] for u in srv.peticiones} == {"2"}


def test_ticks_cubren_un_dia_sin_velas(tmp_path: Path) -> None:
    srv = Servidor(ticks_en={"2024-01-03"})
    r = descargador(tmp_path, srv).descargar(date(2024, 1, 2), date(2024, 1, 5))
    assert r.informe["dias_por_ticks"] == 1
    assert r.informe["dias_con_datos"] == 3
    # Dos días de velas (2 × 60 barras) y las 2 horas de ticks de muestra del tercero
    # (4 barras M1 cada una).
    assert r.tabla.num_rows == 2 * 60 + 2 * 4


def test_dia_festivo_sin_ticks_a_mediodia_cuesta_una_peticion(tmp_path: Path) -> None:
    srv = Servidor(sin_datos={"2024-01-03"})
    with pytest.raises(ValueError, match="no devolvió velas"):
        descargador(tmp_path, srv).descargar(date(2024, 1, 3), date(2024, 1, 4))
    ticks = [u for u in srv.peticiones if "/ticks/" in u]
    assert len(ticks) == 1 and ticks[0].endswith("/3/12")


def test_sabados_no_se_piden_salvo_cripto(tmp_path: Path) -> None:
    srv = Servidor()
    descargador(tmp_path, srv).descargar(date(2024, 1, 6), date(2024, 1, 8))
    assert {u.rsplit("/", 1)[-1] for u in srv.peticiones} == {"7"}
    srv2 = Servidor()
    descargador(tmp_path / "otra", srv2, saltar_sabados=False).descargar(
        date(2024, 1, 6), date(2024, 1, 7)
    )
    assert any(u.endswith("/6") for u in srv2.peticiones)


def test_se_detiene_si_el_divisor_no_cuadra_con_los_metadatos(tmp_path: Path) -> None:
    """Metadatos dicen 5 decimales y el servidor responde con 3: precios falsos."""
    srv = Servidor(escala=3)
    with pytest.raises(EscalaInconsistente, match="3 decimales"):
        descargador(tmp_path, srv, escala_esperada=5).descargar(date(2024, 1, 2), date(2024, 1, 3))


def test_sin_escala_esperada_se_toma_la_del_servidor(tmp_path: Path) -> None:
    d = descargador(tmp_path, Servidor(escala=3), escala_esperada=None)
    r = d.descargar(date(2024, 1, 2), date(2024, 1, 3))
    assert r.informe["escala_decimales"] == 3


def test_rango_vacio_falla(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="no hay días"):
        descargador(tmp_path, Servidor()).descargar(date(2024, 1, 6), date(2024, 1, 7))
    with pytest.raises(ValueError, match="no devolvió velas"):
        descargador(tmp_path, Servidor(sin_datos={"2024-01-02"}), ticks_si_faltan=False).descargar(
            date(2024, 1, 2), date(2024, 1, 3)
        )


def test_origen_lleva_una_huella_por_mes(tmp_path: Path) -> None:
    r = descargador(tmp_path, Servidor()).descargar(date(2024, 1, 2), date(2024, 2, 3))
    assert [o[0] for o in r.origen] == [
        "dukascopy:jetta:EUR-USD/2024-01",
        "dukascopy:jetta:EUR-USD/2024-02",
    ]
    assert all(len(o[1]) == 64 for o in r.origen)


def test_barras_de_relleno_se_eliminan_y_se_cuentan() -> None:
    from core.data.descargar.dukascopy import Velas, _Dia, construir

    ts = (1_704_153_600 + np.array([0, 60, 120], np.int64)) * 10**9
    precio = np.array([1.0, 1.0, 1.5])
    plana = Velas(ts, precio[[0, 0, 2]], precio[[0, 0, 2]], precio[[0, 0, 2]],
                  precio[[0, 0, 2]], np.array([0.0, 0.0, 3.0]))  # fmt: skip
    r = construir([_Dia(date(2024, 1, 2), plana, None, "h")], "X", "jetta", 5)
    assert r.tabla.num_rows == 1 and r.informe["barras_relleno_eliminadas"] == 2
    assert r.informe["barras_sin_ask"] == 1  # sin lado ask


def test_backend_datafeed_usa_el_mes_cero_y_el_divisor_de_los_metadatos(tmp_path: Path) -> None:
    import lzma

    urls: list[str] = []
    bid = fx("EURUSD_2024-01-02_BID_candles_min_1_60.bi5")
    ask = fx("EURUSD_2024-01-02_ASK_candles_min_1_60.bi5")
    assert lzma.decompress(bid)  # es LZMA válido

    def abrir(peticion: Any, timeout: float = 0) -> Respuesta:
        urls.append(peticion.full_url)
        return Respuesta(bid if "BID_" in peticion.full_url else ask)

    d = Descargador(
        "EUR-USD",
        tmp_path / "c",
        escala_esperada=5,
        opciones=Opciones(backend="datafeed", intervalo_s=0, minimo_disco_bytes=1),
        abrir=abrir,
        dormir=lambda s: None,
        hoy=date(2024, 6, 1),
    )
    r = d.descargar(date(2024, 1, 2), date(2024, 1, 3))
    assert (
        urls[0] == "https://datafeed.dukascopy.com/datafeed/EURUSD/2024/00/02/BID_candles_min_1.bi5"
    )
    assert r.tabla.num_rows == 60
    assert r.tabla.column("open").to_numpy()[0] == 1.10366
    assert r.tabla.column("ask_open").to_numpy()[0] == 1.1037
    assert r.informe["backend"] == "datafeed"


def test_backend_desconocido(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="backend"):
        Descargador("X", tmp_path, escala_esperada=5, opciones=Opciones(backend="otro"))


# --------------------------------------------------------------------------------------
# Metadatos
# --------------------------------------------------------------------------------------


def test_metadatos_se_guardan_en_cache(tmp_path: Path) -> None:
    srv = Servidor()
    cache = Cache(tmp_path / "c")
    m = metadatos_instrumento("EUR-USD", cache, abrir=srv)
    assert m["priceScale"] == 5
    assert metadatos_instrumento("EUR-USD", cache, abrir=srv)["pipValue"] == 1e-4
    assert len(srv.peticiones) == 1
    assert json.loads(gzip.decompress(cache.leer("dukascopy/metadatos/EUR-USD.json.gz") or b""))


def test_metadatos_de_un_instrumento_desconocido(tmp_path: Path) -> None:
    def abrir(peticion: Any, timeout: float = 0) -> Respuesta:
        raise urllib.error.HTTPError(peticion.full_url, 404, "x", None, None)  # type: ignore[arg-type]

    with pytest.raises(KeyError, match="no conoce"):
        metadatos_instrumento("NADA-USD", Cache(tmp_path), abrir=abrir)


def test_primer_dia_usa_los_ticks_cuando_el_minuto_es_el_2000() -> None:
    meta = {
        "histories": [
            {"period": "TICK", "from": 1494201599058},  # 2017-05-07 23:59:59 UTC
            {"period": "MINUTE", "from": 946684800000},  # 2000-01-01: marcador, no es real
        ]
    }
    assert primer_dia_m1(meta) == date(2017, 5, 7)
    real = {"histories": [{"period": "MINUTE", "from": 1052074800000}]}  # 2003-05-04
    assert primer_dia_m1(real) == date(2003, 5, 4)


def test_cancelar_no_espera_a_los_dias_que_faltan(tmp_path: Path) -> None:
    """La API cancela un trabajo lanzando una excepción desde el aviso de progreso: los días
    aún sin bajar no se piden."""
    srv = Servidor()

    class Cancelado(Exception):
        pass

    def progreso(i: int, n: int) -> None:
        raise Cancelado

    d = descargador(tmp_path, srv)
    with pytest.raises(Cancelado):
        d.descargar(date(2024, 1, 2), date(2024, 5, 31), progreso=progreso)
    pedidas = len(srv.peticiones)
    assert pedidas < 40, pedidas  # de ~100 días laborables × 2, solo los que estaban en marcha
