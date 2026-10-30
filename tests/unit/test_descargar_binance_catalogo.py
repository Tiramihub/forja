"""Descargador de Binance, catálogo, fichas, flujo común y CLI de la descarga (sin red)."""

import argparse
import hashlib
import io
import json
import zipfile
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from cli import datos as cli_datos
from core.data.almacen import Almacen
from core.data.descargar import ErrorDescarga
from core.data.descargar.binance import Descargador, Opciones, meses
from core.data.descargar.catalogo import Mercado, buscar, cargar, seleccionar
from core.data.descargar.comparar import a_marco, comparar_barras, remuestrear_utc
from core.data.descargar.fichas import (
    TablaSinAprobar,
    cargar_costes,
    construir_ficha,
    generar_fichas,
)
from core.data.ficha import FichaSimbolo
from core.flujos.descarga import (
    Opciones as OpcionesFlujo,
)
from core.flujos.descarga import (
    alertas_calidad,
    descargado,
    descargar_mercado,
)
from tests.unit.test_descargar_comun import Respuesta, error_http

# --------------------------------------------------------------------------------------
# Binance
# --------------------------------------------------------------------------------------


def csv_mes(anio: int, mes: int, minutos: int = 30, unidad: int = 1) -> bytes:
    """Un mes de klines falso: `minutos` barras M1 desde el día 1. `unidad` = 1 si la hora va
    en ms (hasta 2024) y 1000 si va en µs (desde 2025)."""
    t0 = int(datetime(anio, mes, 1, tzinfo=UTC).timestamp() * 1000)
    filas = []
    for i in range(minutos):
        o = 100.0 + i
        t = (t0 + i * 60_000) * unidad
        cierre = t + 59_999 * unidad
        filas.append(f"{t},{o},{o + 2},{o - 1},{o + 1},5.5,{cierre},0,3,0,0,0")
    return b"\n".join(f.encode() for f in filas)


def zip_de(nombre: str, contenido: bytes) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr(nombre.replace(".zip", ".csv"), contenido)
    return b.getvalue()


class ServidorBinance:
    def __init__(
        self, meses_con_datos: set[str], checksum_malo: bool = False, unidad: int = 1
    ) -> None:
        self.peticiones: list[str] = []
        self.meses = meses_con_datos
        self.checksum_malo = checksum_malo
        self.unidad = unidad
        self.zips: dict[str, bytes] = {}

    def __call__(self, peticion: Any, timeout: float = 0) -> Respuesta:
        url: str = peticion.full_url
        self.peticiones.append(url)
        sufijo = ".CHECKSUM"
        zip_url = url.removesuffix(sufijo)
        nombre = zip_url.rsplit("/", 1)[-1]  # BTCUSDT-1m-2024-01.zip
        aaaa_mm = nombre.removesuffix(".zip")[-7:]
        if aaaa_mm not in self.meses:
            raise error_http(404)
        # El mismo ZIP en el fichero y en el checksum: un ZIP lleva la hora de creación y
        # dos construcciones en segundos distintos darían sumas distintas.
        if nombre not in self.zips:
            csv = csv_mes(int(aaaa_mm[:4]), int(aaaa_mm[5:]), unidad=self.unidad)
            self.zips[nombre] = zip_de(nombre, csv)
        datos = self.zips[nombre]
        if url.endswith(sufijo):
            suma = hashlib.sha256(datos).hexdigest()
            if self.checksum_malo:
                suma = "0" * 64
            return Respuesta(f"{suma}  {nombre}\n".encode())
        return Respuesta(datos)


def binance(tmp_path: Path, srv: ServidorBinance, hoy: date = date(2024, 6, 15)) -> Descargador:
    return Descargador(
        "btcusdt",
        tmp_path / "cache",
        opciones=Opciones(hilos=2, intervalo_s=0, minimo_disco_bytes=1),
        abrir=srv,
        dormir=lambda s: None,
        hoy=hoy,
    )


def test_meses_son_los_primeros_de_cada_mes() -> None:
    assert meses(date(2023, 11, 15), date(2024, 2, 1)) == [
        date(2023, 11, 1),
        date(2023, 12, 1),
        date(2024, 1, 1),
    ]
    assert meses(date(2024, 3, 1), date(2024, 3, 1)) == []


def test_binance_descarga_los_meses_cerrados_con_checksum(tmp_path: Path) -> None:
    srv = ServidorBinance({"2024-01", "2024-02", "2024-03"})
    r = binance(tmp_path, srv).descargar(date(2024, 1, 1), date(2024, 4, 1))
    assert r.tabla.num_rows == 90
    ts = r.tabla.column("ts").to_numpy()
    assert ts[0] == int(datetime(2024, 1, 1, tzinfo=UTC).timestamp()) * 10**9
    assert np.all(np.diff(ts) > 0)
    assert r.informe["meses_con_datos"] == 3 and r.informe["meses_sin_datos"] == 0
    assert any(u.endswith(".zip.CHECKSUM") for u in srv.peticiones)
    assert r.tabla.column("open").to_numpy()[0] == 100.0


def test_binance_no_pide_el_mes_en_curso(tmp_path: Path) -> None:
    srv = ServidorBinance({"2024-05", "2024-06"})
    binance(tmp_path, srv, hoy=date(2024, 6, 15)).descargar(date(2024, 5, 1), date(2024, 7, 1))
    assert not any("2024-06" in u for u in srv.peticiones)


def test_binance_anota_los_meses_que_no_existen(tmp_path: Path) -> None:
    srv = ServidorBinance({"2024-02"})
    r = binance(tmp_path, srv).descargar(date(2024, 1, 1), date(2024, 3, 1))
    assert r.informe["meses_sin_datos"] == 1
    n = len(srv.peticiones)
    binance(tmp_path, srv).descargar(date(2024, 1, 1), date(2024, 3, 1))
    assert len(srv.peticiones) == n  # reanudar no repite ni los fallos ni los aciertos


def test_binance_rechaza_un_zip_con_checksum_distinto(tmp_path: Path) -> None:
    srv = ServidorBinance({"2024-01"}, checksum_malo=True)
    with pytest.raises(ErrorDescarga, match="sha256"):
        binance(tmp_path, srv).descargar(date(2024, 1, 1), date(2024, 2, 1))
    assert not list((tmp_path / "cache").rglob("*.zip"))  # no se queda el fichero malo


def test_binance_sin_datos_o_sin_meses(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="no tiene klines"):
        binance(tmp_path, ServidorBinance(set())).descargar(date(2024, 1, 1), date(2024, 2, 1))
    with pytest.raises(ValueError, match="no hay meses cerrados"):
        binance(tmp_path, ServidorBinance(set())).descargar(date(2024, 6, 1), date(2024, 7, 1))


def test_binance_hora_en_microsegundos_desde_2025(tmp_path: Path) -> None:
    srv = ServidorBinance({"2025-01"}, unidad=1000)
    r = binance(tmp_path, srv, hoy=date(2025, 6, 1)).descargar(date(2025, 1, 1), date(2025, 2, 1))
    esperado = int(datetime(2025, 1, 1, tzinfo=UTC).timestamp()) * 10**9
    assert r.tabla.column("ts").to_numpy()[0] == esperado


# --------------------------------------------------------------------------------------
# Catálogo y fichas
# --------------------------------------------------------------------------------------


def test_catalogo_es_coherente() -> None:
    c = cargar()
    assert len(c.mercados) >= 500
    p1 = seleccionar(c, prioridad_max=1)
    assert sorted(m.simbolo for m in p1) == sorted(
        ["EURUSD", "GBPUSD", "USDJPY", "XAUUSD", "GDAXI", "ES", "NQ"]
    )
    assert len(seleccionar(c, prioridad_max=2)) == 44
    assert len(seleccionar(c, prioridad_max=2, fuente="binance")) == 2
    assert {m.fuente for m in c.mercados} == {"dukascopy", "binance"}
    assert {m.clase for m in c.mercados} >= {"forex", "metal", "indice", "cripto", "accion"}
    for m in c.mercados:
        if m.fuente == "dukascopy":
            assert m.escala is not None and 0 <= m.escala <= 6, m.simbolo
            assert m.pip == pytest.approx(10 * 10.0**-m.escala), m.simbolo  # escala coherente
        assert m.primer_dia() >= date(2000, 1, 1)


def test_catalogo_siete_del_almacen_apuntan_al_instrumento_correcto() -> None:
    c = cargar()
    esperado = {
        "EURUSD": ("EUR-USD", 5),
        "GBPUSD": ("GBP-USD", 5),
        "USDJPY": ("USD-JPY", 3),
        "XAUUSD": ("XAU-USD", 3),
        "GDAXI": ("DEU.IDX-EUR", 3),
        "ES": ("USA500.IDX-USD", 3),
        "NQ": ("USATECH.IDX-USD", 3),
    }
    for simbolo, (codigo, escala) in esperado.items():
        m = buscar(c, simbolo, "dukascopy")
        assert (m.codigo, m.escala) == (codigo, escala)


def test_catalogo_buscar_y_errores(tmp_path: Path) -> None:
    c = cargar()
    assert buscar(c, "btcusdt").fuente == "binance"
    with pytest.raises(KeyError, match="no está en el catálogo"):
        buscar(c, "NOEXISTE")
    with pytest.raises(KeyError):
        buscar(c, "BTCUSDT", "dukascopy")
    dup = json.loads(json.dumps(c.model_dump()))
    dup["mercados"].append(dup["mercados"][0])
    ruta = tmp_path / "c.json"
    ruta.write_text(json.dumps(dup), encoding="utf-8")
    with pytest.raises(ValueError, match="repetidos"):
        cargar(ruta)


def test_costes_en_propuesta_no_generan_fichas(tmp_path: Path) -> None:
    tabla = cargar_costes()
    assert tabla.estado == "propuesta"
    with pytest.raises(TablaSinAprobar, match="propuesta"):
        generar_fichas(cargar(), tabla, tmp_path / "fichas")
    assert not (tmp_path / "fichas").exists()


def test_fichas_de_todo_el_catalogo_validan_con_una_tabla_aprobada(tmp_path: Path) -> None:
    tabla = cargar_costes().model_copy(update={"estado": "aprobada", "aprobada_por": "prueba"})
    escritas = generar_fichas(cargar(), tabla, tmp_path, existentes={"EURUSD", "XAUUSD"})
    assert len(escritas) == len(cargar().mercados) - 2
    ficha = FichaSimbolo.model_validate_json((tmp_path / "USDJPY.json").read_text(encoding="utf-8"))
    assert (ficha.digitos, ficha.punto) == (3, 0.001)
    assert (ficha.divisa_base, ficha.divisa_beneficio) == ("USD", "JPY")
    assert ficha.comision_modo == "por_lote_ida_vuelta" and ficha.contrato == 100000


def test_ficha_toma_punto_de_los_metadatos_y_costes_de_la_clase() -> None:
    c = cargar()
    tabla = cargar_costes().model_copy(update={"estado": "aprobada", "aprobada_por": "prueba"})
    plata = construir_ficha(buscar(c, "XAGUSD"), tabla, vigente_desde=date(2000, 1, 1))
    assert plata.contrato == 5000  # excepción por símbolo
    assert plata.swap_largo == -28  # hereda la clase metal
    btc = construir_ficha(buscar(c, "BTCUSDT"), tabla, vigente_desde=date(2000, 1, 1))
    assert btc.clase == "cripto" and btc.comision == 0.2 and btc.zona_sesion == "UTC"
    assert btc.divisa_beneficio == "USD" and btc.divisa_base is None
    indice = construir_ficha(buscar(c, "GDAXI"), tabla, vigente_desde=date(2000, 1, 1))
    assert indice.swap_modo == "pct_anual" and indice.divisa_beneficio == "EUR"
    assert "aprobados por prueba" in indice.nota  # type: ignore[operator]


# --------------------------------------------------------------------------------------
# Alertas de calidad
# --------------------------------------------------------------------------------------


class TablaFalsa:
    def __init__(self, cierres: list[float]) -> None:
        self._c = np.array(cierres)

    def column(self, nombre: str) -> Any:
        class Col:
            def __init__(self, v: np.ndarray) -> None:
                self._v = v

            def to_numpy(self) -> np.ndarray:
                return self._v

        return Col(self._c)


def calidad_ok() -> dict[str, Any]:
    return {
        "filas": 1000,
        "ohlc_incoherente": {"numero": 0},
        "precios_cero": {"numero": 0},
        "saltos_anomalos": {"numero": 5},
        "barras_sin_ask": 0,
    }


def test_sin_alertas_en_datos_sanos() -> None:
    assert alertas_calidad(calidad_ok(), "dukascopy", TablaFalsa([1.1, 1.2, 1.15])) == []


def test_cada_fallo_de_calidad_da_su_alerta() -> None:
    c = calidad_ok()
    c.update(
        ohlc_incoherente={"numero": 2},
        precios_cero={"numero": 1},
        saltos_anomalos={"numero": 500},
        barras_sin_ask=100,
    )
    a = alertas_calidad(c, "dukascopy", TablaFalsa([1.0, 5000.0]))
    texto = " | ".join(a)
    for frag in ("OHLC incoherente", "precios cero", "saltos anómalos", "sin ask", "divisor"):
        assert frag in texto
    # Binance no trae ask: no es un fallo
    assert not any("ask" in x for x in alertas_calidad(c, "binance", TablaFalsa([1.0, 2.0])))
    assert any("menores o iguales a cero" in x for x in
               alertas_calidad(calidad_ok(), "binance", TablaFalsa([0.0, 1.0])))  # fmt: skip


# --------------------------------------------------------------------------------------
# Remuestreo y comparación
# --------------------------------------------------------------------------------------


def test_remuestrear_y_comparar_detectan_un_divisor_mal_puesto() -> None:
    # 60 barras M1 de muestra -> 4 barras M15 (alineadas a UTC)
    import tempfile

    from tests.unit.test_descargar_dukascopy import Servidor, descargador

    with tempfile.TemporaryDirectory() as d:
        r = descargador(Path(d), Servidor()).descargar(date(2024, 1, 2), date(2024, 1, 3))
    m1 = a_marco(r.tabla)
    m15 = remuestrear_utc(m1, 15)
    assert m15.height == 4
    assert m15["open"][0] == m1["open"][0] and m15["close"][0] == m1["close"][14]
    assert m15["high"][0] == m1["high"][:15].max()
    assert m15["tick_volume"][0] == pytest.approx(m1["tick_volume"][:15].sum())
    igual = comparar_barras(m15, m15, simbolo="EURUSD", punto=1e-5)
    assert igual.comunes == 4 and igual.pct_iguales == 100.0 and igual.peor_diferencia_puntos == 0
    mal = m15.with_columns(*(m15[c] * 100 for c in ("open", "high", "low", "close")))
    c = comparar_barras(mal, m15, simbolo="EURUSD", punto=1e-5)
    assert c.pct_iguales == 0.0 and c.peor_diferencia_puntos > 1000
    recortada = comparar_barras(m15.head(3), m15, simbolo="EURUSD", punto=1e-5)
    assert (recortada.comunes, recortada.solo_referencia) == (3, 1)


def test_remuestrear_deja_el_ask_nulo_si_falta_alguno() -> None:
    import tempfile

    from tests.unit.test_descargar_dukascopy import Servidor, descargador

    with tempfile.TemporaryDirectory() as d:
        r = descargador(Path(d), Servidor()).descargar(date(2024, 1, 2), date(2024, 1, 3))
    m1 = a_marco(r.tabla)
    m1 = m1.with_columns(m1["ask_open"].scatter([3], [None]).alias("ask_open"))
    m15 = remuestrear_utc(m1, 15)
    assert m15["ask_open"][0] is None and m15["ask_open"][1] is not None


# --------------------------------------------------------------------------------------
# Flujo común y CLI
# --------------------------------------------------------------------------------------


def mercado_de_prueba() -> Mercado:
    return Mercado(
        simbolo="EURUSD", fuente="dukascopy", codigo="EUR-USD", clase="forex", prioridad=1,
        descripcion="Euro vs US Dollar", escala=5, pip=1e-4, desde="2024-01-02",
    )  # fmt: skip


def test_descargar_mercado_pasa_por_el_camino_comun(tmp_path: Path) -> None:
    from tests.unit.test_descargar_dukascopy import Servidor

    srv = Servidor()
    raiz = tmp_path / "almacen"
    r = descargar_mercado(
        mercado_de_prueba(), raiz, desde=date(2024, 1, 2), hasta=date(2024, 1, 4),
        opciones=OpcionesFlujo(intervalo_s=0, hilos=2, minimo_disco_gb=0),
        abrir=srv, rango_parcial=True,
    )  # fmt: skip
    assert not r.ya_existia and r.filas == 120 and r.alertas == []
    almacen = Almacen(raiz)
    m = almacen.manifiesto(r.dataset_id)
    assert (m.simbolos, m.timeframes, m.fuente) == (["EURUSD"], ["M1"], "dukascopy")
    assert (m.nota or "").startswith("Descargado")
    assert almacen.verificar(r.dataset_id)
    assert descargado(almacen, "EURUSD") and not descargado(almacen, "GBPUSD")
    assert r.corte  # el holdout quedó fijado (ADR-0003)
    assert len(m.origen) == 1 and m.origen[0].ruta.startswith("dukascopy:jetta:EUR-USD/")
    registro = (raiz / "descargas" / "registro.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(registro[0])["dataset_id"] == r.dataset_id
    # Repetirlo no duplica el dataset
    otra = descargar_mercado(
        mercado_de_prueba(), raiz, desde=date(2024, 1, 2), hasta=date(2024, 1, 4),
        opciones=OpcionesFlujo(intervalo_s=0, hilos=2, minimo_disco_gb=0),
        abrir=srv, rango_parcial=True,
    )  # fmt: skip
    assert otra.ya_existia and otra.dataset_id == r.dataset_id
    assert len(almacen.listar()) == 1


def test_un_rango_parcial_en_un_mercado_sin_holdout_se_rechaza(tmp_path: Path) -> None:
    from tests.unit.test_descargar_dukascopy import Servidor

    with pytest.raises(ValueError, match="fija su holdout para siempre"):
        descargar_mercado(
            mercado_de_prueba(), tmp_path, desde=date(2024, 1, 5), abrir=Servidor(),
            opciones=OpcionesFlujo(minimo_disco_gb=0),
        )  # fmt: skip
    assert not (tmp_path / "descargas").exists()


def test_binance_pasa_por_el_flujo(tmp_path: Path) -> None:
    m = Mercado(
        simbolo="BTCUSDT", fuente="binance", codigo="BTCUSDT", clase="cripto", prioridad=2,
        descripcion="x", desde="2024-01",
    )  # fmt: skip
    r = descargar_mercado(
        m, tmp_path, desde=date(2024, 1, 1), hasta=date(2024, 3, 1),
        opciones=OpcionesFlujo(intervalo_s=0, minimo_disco_gb=0, borrar_cache=True),
        abrir=ServidorBinance({"2024-01", "2024-02"}), rango_parcial=True,
    )  # fmt: skip
    assert r.filas == 60 and r.resumen["meses_con_datos"] == 2
    assert not (tmp_path / "descargas" / "binance" / "BTCUSDT").exists()  # --borrar-cache


def args_cli(**kw: Any) -> argparse.Namespace:
    base: dict[str, Any] = dict(
        fuente=None, simbolo=None, todos=False, prioridad=3, desde=None, hasta=None,
        backend="jetta", hilos=1, intervalo=0.0, sin_ticks=False, minimo_disco_gb=0.0,
        borrar_cache=False, rehacer=False, simulacro=False, rango_parcial=False,
    )  # fmt: skip
    base.update(kw)
    return argparse.Namespace(**base)


def test_cli_simulacro_y_argumentos(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("FORJA_DATA_STORE", str(tmp_path))
    assert cli_datos.descargar(args_cli(todos=True, prioridad=1, simulacro=True)) == 0
    salida = capsys.readouterr().out
    assert "7 mercados por descargar de 7" in salida and "XAUUSD" in salida
    assert cli_datos.descargar(args_cli()) == 2
    assert cli_datos.descargar(args_cli(fuente="dukascopy", simbolo="NOEXISTE")) == 2
    assert cli_datos.descargar(args_cli(fuente="dukascopy", simbolo="EURUSD", desde="mal")) == 2


def test_cli_descarga_y_se_para_ante_un_fallo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from tests.unit.test_descargar_dukascopy import Servidor

    monkeypatch.setenv("FORJA_DATA_STORE", str(tmp_path))
    srv = Servidor()
    real = cli_datos.descargar_mercado
    monkeypatch.setattr(cli_datos, "descargar_mercado", lambda *a, **k: real(*a, **k, abrir=srv))
    codigo = cli_datos.descargar(
        args_cli(fuente="dukascopy", simbolo="EURUSD", desde="2024-01-02", hasta="2024-01-04",
                 rango_parcial=True)
    )  # fmt: skip
    assert codigo == 0
    assert "guardado: dataset" in capsys.readouterr().out
    # Un fallo de descarga (el servidor responde con la escala equivocada) para el lote
    malo = Servidor(escala=3)
    monkeypatch.setattr(cli_datos, "descargar_mercado", lambda *a, **k: real(*a, **k, abrir=malo))
    codigo = cli_datos.descargar(
        args_cli(fuente="dukascopy", simbolo="GBPUSD", desde="2024-01-02", hasta="2024-01-04",
                 rango_parcial=True)
    )  # fmt: skip
    assert codigo == 4
    assert "decimales" in capsys.readouterr().err


def test_cli_se_para_con_una_alerta_de_calidad(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from core.flujos.descarga import ResultadoDescarga

    monkeypatch.setenv("FORJA_DATA_STORE", str(tmp_path))
    falso = ResultadoDescarga("EURUSD", "dukascopy", "abc", False, 1, "a", "b", "c", 0.1,
                              ["OHLC incoherente en 3 barras"], {})  # fmt: skip
    monkeypatch.setattr(cli_datos, "descargar_mercado", lambda *a, **k: falso)
    assert cli_datos.descargar(args_cli(fuente="dukascopy", simbolo="EURUSD")) == 3
    assert "ALERTA: OHLC incoherente" in capsys.readouterr().err


def test_cli_todos_salta_lo_ya_descargado(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from tests.unit.test_descargar_dukascopy import Servidor

    monkeypatch.setenv("FORJA_DATA_STORE", str(tmp_path))
    srv = Servidor()
    real = cli_datos.descargar_mercado
    monkeypatch.setattr(cli_datos, "descargar_mercado", lambda *a, **k: real(*a, **k, abrir=srv))
    cli_datos.descargar(
        args_cli(fuente="dukascopy", simbolo="EURUSD", desde="2024-01-02", hasta="2024-01-04",
                 rango_parcial=True)
    )  # fmt: skip
    capsys.readouterr()
    cli_datos.descargar(args_cli(todos=True, prioridad=1, simulacro=True))
    assert "6 mercados por descargar de 7" in capsys.readouterr().out
    cli_datos.descargar(args_cli(todos=True, prioridad=1, simulacro=True, rehacer=True))
    assert "7 mercados por descargar de 7" in capsys.readouterr().out


def test_cli_fichas_muestra_la_propuesta_y_se_niega_a_generar(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli_datos.fichas(argparse.Namespace(generar=False, destino=str(tmp_path))) == 0
    salida = capsys.readouterr().out
    assert "propuesta" in salida and "cripto" in salida
    assert cli_datos.fichas(argparse.Namespace(generar=True, destino=str(tmp_path / "f"))) == 2
    assert "propuesta" in capsys.readouterr().err
    assert not (tmp_path / "f").exists()


def test_cli_sigue_con_los_mercados_sin_datos_y_sale_con_5(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from core.data.descargar import SinDatos

    monkeypatch.setenv("FORJA_DATA_STORE", str(tmp_path))

    def sin_datos(*a: Any, **k: Any) -> Any:
        raise SinDatos("Dukascopy no devolvió velas")

    monkeypatch.setattr(cli_datos, "descargar_mercado", sin_datos)
    assert cli_datos.descargar(args_cli(todos=True, prioridad=1)) == 5
    err = capsys.readouterr().err
    assert err.count("SIN DATOS") == 7 and "sin datos en la fuente" in err
