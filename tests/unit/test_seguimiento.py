"""El seguimiento hacia delante (plan de la fase 11, §3): se congela una vez, solo cuentan los
contratos que entran después, actualizar con los mismos datos no cambia nada, el almacén no se toca
y la prueba de Wald llega a «superado» con un efecto plantado y no sin él."""

from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pytest

from cli.main import main
from core.campana.patrones import grafo, patrones
from core.data.almacen import Almacen
from core.flujos.backtest import a_ns
from core.flujos.binarias import binaria_regla
from core.flujos.seguimiento import (
    SeguimientoYaExiste,
    actualizar_seguimiento,
    nuevo_seguimiento,
    seguimientos,
)
from core.trials.registro import Registro
from core.validate.sinteticas import serie_sintetica
from tests.unit.test_campana import con_reversion_tras_racha

DIAS_HISTORIA = 700


def _partir(t: pa.Table, dias: int) -> tuple[pa.Table, pa.Table]:
    ts = t.column("ts").to_numpy()
    corte = int(ts[0]) + dias * 86_400 * 10**9
    return t.filter(pa.array(ts < corte)), t.filter(pa.array(ts >= corte))


def _serie(semilla: int, efecto: bool) -> pa.Table:
    t = serie_sintetica(dias=900, semilla=semilla, tf="M15", precio0=1.1, spread=0.00015)
    return con_reversion_tras_racha(t, 3, 0.0004) if efecto else t


class Fuente:
    """Hace de Dukascopy: da las barras de `futuro` del rango pedido, y cuenta las llamadas."""

    def __init__(self, futuro: pa.Table) -> None:
        self.futuro, self.llamadas = futuro, 0

    def __call__(self, simbolo: str, desde: date, hasta: date) -> pa.Table:
        self.llamadas += 1
        ts = self.futuro.column("ts").to_numpy()
        a = int(datetime(desde.year, desde.month, desde.day, tzinfo=UTC).timestamp() * 1e9)
        b = int(datetime(hasta.year, hasta.month, hasta.day, tzinfo=UTC).timestamp() * 1e9)
        return self.futuro.filter(pa.array((ts >= a) & (ts < b)))


def _preparar(tmp_path: Path, simbolo: str, efecto: bool) -> tuple[Almacen, Path, Fuente]:
    hist, futuro = _partir(_serie(7 if efecto else 8, efecto), DIAS_HISTORIA)
    a = Almacen(tmp_path / "almacen")
    a.escribir({(simbolo, "M15"): hist}, fuente="dukascopy")
    p = next(x for x in patrones("M15") if x.clave == "rachas:tras 3 barras al alza")
    ruta = tmp_path / "regla.json"
    ruta.write_text(grafo(p, "corto", "M15").model_dump_json(exclude_none=True), encoding="utf-8")
    return a, ruta, Fuente(futuro)


def _fin(f: Fuente) -> date:
    ultimo = int(f.futuro.column("ts").to_numpy()[-1])
    return (datetime.fromtimestamp(ultimo / 1e9, UTC) + timedelta(days=1)).date()


def _n_pruebas(reg: Registro) -> int:
    return int(reg._con.execute("SELECT COUNT(*) FROM prueba").fetchone()[0])


def test_con_efecto_se_supera_y_es_idempotente(tmp_path: Path) -> None:
    a, ruta, fuente = _preparar(tmp_path, "EURUSD", efecto=True)
    with Registro(a.raiz / "forja.sqlite") as reg:
        b = binaria_regla(ruta, "EURUSD", "M15", almacen=a, registro=reg, vencimiento=1)
        antes = _n_pruebas(reg)
        s = nuevo_seguimiento(b.carpeta, almacen=a, registro=reg)
        assert _n_pruebas(reg) == antes + 1  # queda anotado antes de medir nada
        assert s.datos["estado"]["veredicto"] == "en_curso" and s.datos["contratos"] == []
        with pytest.raises(SeguimientoYaExiste):
            nuevo_seguimiento(b.carpeta, almacen=a, registro=reg)
        datasets = [m.dataset_id for m in a.listar()]
        u = actualizar_seguimiento(s.carpeta, almacen=a, registro=reg, fuente=fuente,
                                   hasta=_fin(fuente))  # fmt: skip
        assert [m.dataset_id for m in a.listar()] == datasets  # el almacén no se toca
        congelado = a_ns(u.datos["congelado"])
        assert u.datos["contratos"] and all(
            a_ns(c["entra"]) >= congelado for c in u.datos["contratos"]
        )
        e = u.datos["estado"]
        assert e["veredicto"] == "superado" and e["decidido_en"] <= e["n"]
        n = _n_pruebas(reg)
        otra = actualizar_seguimiento(s.carpeta, almacen=a, registro=reg, fuente=fuente,
                                      hasta=_fin(fuente))  # fmt: skip
        assert _n_pruebas(reg) == n  # los mismos datos: nada nuevo
        assert otra.datos["contratos"] == u.datos["contratos"]
        assert otra.datos["estado"] == e
    assert seguimientos(a) == [s.carpeta]


def test_por_partes_da_lo_mismo_que_de_una_vez(tmp_path: Path) -> None:
    """Bajar los días nuevos en dos veces da los mismos contratos que en una."""
    a, ruta, fuente = _preparar(tmp_path, "EURUSD", efecto=True)
    with Registro(a.raiz / "forja.sqlite") as reg:
        b = binaria_regla(ruta, "EURUSD", "M15", almacen=a, registro=reg, vencimiento=3)
        s = nuevo_seguimiento(b.carpeta, almacen=a, registro=reg)
        mitad = _fin(fuente) - timedelta(days=90)
        actualizar_seguimiento(s.carpeta, almacen=a, registro=reg, fuente=fuente, hasta=mitad)
        partes = actualizar_seguimiento(s.carpeta, almacen=a, registro=reg, fuente=fuente,
                                        hasta=_fin(fuente))  # fmt: skip
    a2, ruta2, fuente2 = _preparar(tmp_path / "otra", "EURUSD", efecto=True)
    with Registro(a2.raiz / "forja.sqlite") as reg:
        b = binaria_regla(ruta2, "EURUSD", "M15", almacen=a2, registro=reg, vencimiento=3)
        s = nuevo_seguimiento(b.carpeta, almacen=a2, registro=reg)
        junto = actualizar_seguimiento(s.carpeta, almacen=a2, registro=reg, fuente=fuente2,
                                       hasta=_fin(fuente2))  # fmt: skip
    assert partes.datos["contratos"] == junto.datos["contratos"]
    # Sin solapes: cada contrato entra después de que venza el anterior.
    entra = [a_ns(c["entra"]) for c in junto.datos["contratos"]]
    vence = [a_ns(c["vence"]) for c in junto.datos["contratos"]]
    assert all(e > v for e, v in zip(entra[1:], vence[:-1], strict=False))


def test_sin_efecto_no_se_supera(tmp_path: Path) -> None:
    a, ruta, fuente = _preparar(tmp_path, "GBPUSD", efecto=False)
    with Registro(a.raiz / "forja.sqlite") as reg:
        b = binaria_regla(ruta, "GBPUSD", "M15", almacen=a, registro=reg, vencimiento=1)
        s = nuevo_seguimiento(b.carpeta, almacen=a, registro=reg)
        u = actualizar_seguimiento(s.carpeta, almacen=a, registro=reg, fuente=fuente,
                                   hasta=_fin(fuente))  # fmt: skip
    assert u.datos["estado"]["n"] > 0 and u.datos["estado"]["veredicto"] != "superado"


def test_la_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any) -> None:
    a, ruta, fuente = _preparar(tmp_path, "EURUSD", efecto=True)
    with Registro(a.raiz / "forja.sqlite") as reg:
        b = binaria_regla(ruta, "EURUSD", "M15", almacen=a, registro=reg, vencimiento=1)
    monkeypatch.setenv("FORJA_DATA_STORE", str(a.raiz))
    assert main(["seguimiento", "nuevo", str(b.carpeta)]) == 0
    assert "en curso" in capsys.readouterr().out
    import core.flujos.seguimiento as sg

    monkeypatch.setattr(sg, "fuente_dukascopy", lambda raiz: fuente)
    assert main(["seguimiento", "--hasta", _fin(fuente).isoformat()]) == 0
    salida = capsys.readouterr().out
    assert "EURUSD M15" in salida and "superado" in salida and "datos pasados" in salida
    assert np.isfinite(len(salida))


def test_la_api_los_lista(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    from api.app import crear_app
    from workers.tareas import TAREAS

    a, ruta, _ = _preparar(tmp_path, "EURUSD", efecto=True)
    with Registro(a.raiz / "forja.sqlite") as reg:
        b = binaria_regla(ruta, "EURUSD", "M15", almacen=a, registro=reg, vencimiento=1)
        s = nuevo_seguimiento(b.carpeta, almacen=a, registro=reg)
    with TestClient(crear_app(a.raiz, TAREAS)) as c:
        [fila] = c.get("/api/binarias/seguimientos").json()
    assert fila["modo"] == "seguimiento" and fila["simbolo"] == "EURUSD"
    assert fila["carpeta"] == s.carpeta.relative_to(a.raiz).as_posix()
    assert fila["estado"]["veredicto"] == "en_curso"


def test_un_fallo_de_descarga_no_para_los_demas(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    from core.data.descargar import ErrorDescarga

    a, ruta, _ = _preparar(tmp_path, "EURUSD", efecto=True)
    with Registro(a.raiz / "forja.sqlite") as reg:
        b = binaria_regla(ruta, "EURUSD", "M15", almacen=a, registro=reg, vencimiento=1)
        nuevo_seguimiento(b.carpeta, almacen=a, registro=reg)
    monkeypatch.setenv("FORJA_DATA_STORE", str(a.raiz))
    import core.flujos.seguimiento as sg

    def sin_red(simbolo: str, desde: date, hasta: date) -> pa.Table:
        raise ErrorDescarga("sin red")

    monkeypatch.setattr(sg, "fuente_dukascopy", lambda raiz: sin_red)
    assert main(["seguimiento", "--hasta", "2030-01-01"]) == 1
    assert "sin red" in capsys.readouterr().err


def test_con_m1_de_base_lleva_la_degradada(tmp_path: Path) -> None:
    """Fase 19 (ADR-0066): con M1 de base, cada contrato del seguimiento lleva también si habría
    ganado con ejecución degradada, y el resumen su acierto; el Wald no cambia por ello."""
    t = serie_sintetica(dias=200, semilla=9, tf="M1", sub=4, precio0=1.1, spread=0.00002)
    hist, futuro = _partir(con_reversion_tras_racha(t, 3, 0.0004), 150)
    a = Almacen(tmp_path / "almacen")
    a.escribir({("EURUSD", "M1"): hist}, fuente="dukascopy")
    p = next(x for x in patrones("M1") if x.clave == "rachas:tras 3 barras al alza")
    ruta = tmp_path / "regla.json"
    ruta.write_text(grafo(p, "corto", "M1").model_dump_json(exclude_none=True), encoding="utf-8")
    fuente = Fuente(futuro)
    with Registro(a.raiz / "forja.sqlite") as reg:
        b = binaria_regla(ruta, "EURUSD", "M1", almacen=a, registro=reg, vencimiento=1)
        s = nuevo_seguimiento(b.carpeta, almacen=a, registro=reg)
        u = actualizar_seguimiento(s.carpeta, almacen=a, registro=reg, fuente=fuente,
                                   hasta=_fin(fuente))  # fmt: skip
    dg = u.datos["degradada"]
    assert dg["retraso_min"] == 1 and 0 < dg["n"] <= len(u.datos["contratos"])
    cs = u.datos["contratos"]
    marcados = [c["gana_degradada"] for c in cs if c["gana_degradada"] is not None]
    assert len(marcados) == dg["n"] and sum(marcados) == dg["aciertos"]
    assert u.datos["estado"]["n"] == len(u.datos["contratos"])
