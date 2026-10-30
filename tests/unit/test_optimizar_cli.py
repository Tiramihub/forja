"""`forja optimizar` de extremo a extremo y la partición de la capa 1."""

import json
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from cli.main import main
from core.data.almacen import Almacen
from core.flujos.backtest import a_ns
from core.trials.manifiesto import Manifiesto
from core.trials.registro import Registro
from core.validate.particion import Particion, recortar
from tests.unit.test_backtest_cli import entorno  # noqa: F401  (fixture)

H = 3600 * 10**9


def test_particion_y_recorte() -> None:
    p = Particion.calcular(0, 100 * H)
    assert p.is_ == (0, 75 * H) and p.oos == (75 * H, 100 * H)
    with pytest.raises(ValueError):
        Particion.calcular(5, 5)
    t = pa.table({"ts": np.arange(10, dtype=np.int64) * H})
    # La barra que empieza a las 4 h termina a las 5 h: entra si el tramo acaba a las 5 h.
    assert recortar(t, 2 * H, 5 * H, H).column("ts").to_pylist() == [2 * H, 3 * H, 4 * H]
    assert recortar(t, 2 * H, 5 * H - 1, H).num_rows == 2


ARGS = ["optimizar", "cruce.json", "--data", "XAUUSD", "--tf", "H1", "--metodo", "sobol"]
ARGS += ["--presupuesto", "20", "--min-operaciones", "0", "--procesos", "1"]


def test_optimizar_cli(entorno: Path, capsys: pytest.CaptureFixture[str]) -> None:  # noqa: F811
    assert main(ARGS) == 0
    salida = capsys.readouterr().out
    assert "Top 5 diverso" in salida and "no promete rentabilidad" in salida
    assert "Se optimiza solo en el entrenamiento" in salida
    almacen = Almacen(entorno / "almacen")
    carpeta = next((almacen.raiz / "resultados").glob("opt-*"))
    res = json.loads((carpeta / "resultados.json").read_text(encoding="utf-8"))
    assert res["evaluadas_busqueda"] == 20
    assert 1 <= len(res["top"]) <= 5
    assert len(res["mapas"]) == 3  # tres parámetros numéricos: tres pares
    html = (carpeta / "reporte.html").read_text(encoding="utf-8")
    assert "Top 5 diverso" in html and "no promete rentabilidad" in html
    matriz = pq.read_table(carpeta / "retornos.parquet")
    assert matriz.num_columns == 1 + res["evaluadas"]

    with Registro(almacen.raiz / "forja.sqlite") as reg:
        corte = reg.corte("XAUUSD")
        assert corte is not None
        fin_is = res["tramo"]["hasta"]
        assert a_ns(fin_is) < a_ns(corte)
        primera = reg.obtener(res["top"][0]["prueba_id"])
        assert (primera.tipo, primera.tramo, primera.cuenta_seleccion) == (
            "optimizacion",
            "is",
            True,
        )
        assert primera.hasta == fin_is
        assert primera.retornos_ruta is not None
        assert primera.retornos_ruta.split("#")[1] in matriz.column_names
        n = reg.contar(primera.hash_familia)
        assert n == res["evaluadas"]
        m = Manifiesto.leer(carpeta / "manifest.json")
        assert m.verificar(almacen=almacen, base=entorno, registro=reg) == []

    # Repetir la misma optimización no suma pruebas.
    assert main(ARGS) == 0
    capsys.readouterr()
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        assert reg.contar(primera.hash_familia) == n


def test_optimizar_errores(entorno: Path, capsys: pytest.CaptureFixture[str]) -> None:  # noqa: F811
    assert main(["optimizar", "no.json", "--data", "XAUUSD"]) == 2
    # La rejilla completa del grafo de ejemplo no cabe en 20 combinaciones.
    args = ["optimizar", "cruce.json", "--data", "XAUUSD", "--metodo", "rejilla"]
    assert main([*args, "--presupuesto", "20"]) == 1
    assert "sobol o genetica" in capsys.readouterr().err
