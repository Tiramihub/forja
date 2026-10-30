"""`forja autopro` y `forja validar-lote` de extremo a extremo."""

import json
import re
import shutil
from pathlib import Path

import pyarrow as pa
import pytest

from cli.main import main
from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo
from core.data.tiempo import DIA_NS, DIAS_SEMANA, Calendario
from core.flujos.autopro import dias_con_barras
from core.trials.registro import Registro
from tests.unit.test_backtest_cli import entorno  # noqa: F401  (fixture)


def test_autopro_cli(entorno: Path, capsys: pytest.CaptureFixture[str]) -> None:  # noqa: F811
    args = ["autopro", "cruce.json", "--data", "XAUUSD", "--tf", "H1"]
    args += ["--exclusiones", "dias,lados", "--presupuesto", "200", "--min-operaciones", "0"]
    assert main([*args, "--procesos", "1"]) == 0
    salida = capsys.readouterr().out
    assert "barrido grueso → fino" in salida and "Exclusiones optimizadas: dias, lados" in salida
    verificadas = re.findall(r"prueba \d+: (.+)", salida)
    assert len(verificadas) >= 1 and set(verificadas) == {"idénticos"}  # todas reproducibles
    assert "no promete rentabilidad" in salida
    almacen = Almacen(entorno / "almacen")
    carpeta = next((almacen.raiz / "resultados").glob("opt-*"))
    estrategia = json.loads((carpeta / "estrategia.json").read_text(encoding="utf-8"))
    assert any(n["id"] == "excl_dias" for n in estrategia["nodos"])
    res = json.loads((carpeta / "resultados.json").read_text(encoding="utf-8"))
    assert res["evaluadas_busqueda"] <= 200
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        prueba = reg.obtener(res["top"][0]["prueba_id"])
        assert any(k.startswith("excl_dias.") for k in prueba.params)  # las exclusiones cuentan
        assert reg.contar(prueba.hash_familia) == res["evaluadas"]
    assert main(["autopro", "cruce.json", "--data", "XAUUSD", "--exclusiones", "meses"]) == 1
    assert "exclusión desconocida" in capsys.readouterr().err


def test_solo_los_dias_con_barras(entorno: Path) -> None:  # noqa: F811
    almacen = Almacen(entorno / "almacen")
    # La serie de prueba tiene barras todos los días; sin el fin de semana, solo cinco.
    reg = Registro(almacen.raiz / "forja.sqlite")
    assert dias_con_barras(almacen, reg, "XAUUSD", None) == DIAS_SEMANA
    ds = almacen.listar()[0]
    t = almacen.leer(ds.dataset_id, "XAUUSD", "M15")
    f = fichas_ejemplo()["XAGUSD"]
    broker = Calendario(f.zona_sesion, f.cierre_diario).broker(t.column("ts").to_numpy())
    dia = (broker // DIA_NS + 3) % 7  # en el reloj del bróker, como lo mide Forja
    almacen.escribir({("XAGUSD", "M15"): t.filter(pa.array(dia < 5))}, fuente="dukascopy")
    assert dias_con_barras(almacen, reg, "XAGUSD", None) == DIAS_SEMANA[:5]
    reg.cerrar()


def _eurusd(almacen: Almacen) -> None:
    """Otro activo para el lote: la serie de XAUUSD llevada a precios de EURUSD."""
    ds = almacen.listar()[0]
    t = almacen.leer(ds.dataset_id, "XAUUSD", "M15")
    precios = {f"{a}{c}" for a in ("", "ask_") for c in ("open", "high", "low", "close")}
    cols = {
        c: pa.array(t.column(c).to_numpy() / 1800.0) if c in precios else t.column(c)
        for c in t.column_names
    }
    almacen.escribir({("EURUSD", "M15"): pa.table(cols)}, fuente="dukascopy")


def test_validar_lote_cli(entorno: Path, capsys: pytest.CaptureFixture[str]) -> None:  # noqa: F811
    almacen = Almacen(entorno / "almacen")
    _eurusd(almacen)
    carpeta = entorno / "estrategias"
    carpeta.mkdir()
    shutil.copy(entorno / "cruce.json", carpeta / "a.json")
    shutil.copy(entorno / "cruce.json", carpeta / "b.json")
    args = ["validar-lote", str(carpeta), "--data", "XAUUSD,EURUSD", "--tf", "H1", "--rapida"]
    assert main([*args, "--procesos", "1"]) == 0
    salida = capsys.readouterr().out
    assert "4 validaciones (2 estrategias × 2 activos)" in salida
    lote = next((almacen.raiz / "resultados").glob("lote-*"))
    datos = json.loads((lote / "lote.json").read_text(encoding="utf-8"))
    assert [(p["estrategia"], p["simbolo"]) for p in datos["parejas"]] == [
        ("a.json", "XAUUSD"),
        ("a.json", "EURUSD"),
        ("b.json", "XAUUSD"),
        ("b.json", "EURUSD"),
    ]
    html = (lote / "reporte.html").read_text(encoding="utf-8")
    assert "Mapa de supervivencia" in html and "No prometen rentabilidad" in html
    for p in datos["parejas"]:
        assert (almacen.raiz / p["carpeta"] / "reporte.html").exists()
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        assert reg.corte("EURUSD") is not None and reg.aperturas("XAUUSD") == 0

    # En paralelo da lo mismo.
    assert main([*args, "--procesos", "2"]) == 0
    capsys.readouterr()
    otra = json.loads((lote / "lote.json").read_text(encoding="utf-8"))
    assert otra["parejas"] == datos["parejas"]
    assert main(["validar-lote", "no_existe", "--data", "XAUUSD"]) == 2
