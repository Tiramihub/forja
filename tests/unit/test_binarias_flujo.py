"""Los flujos binarios (plan de la fase 10): la campaña encuentra lo plantado y se reanuda sin
contar dos veces; una regla propia se mide, se anota y su holdout se abre una sola vez."""

import json
from pathlib import Path
from typing import Any

import pyarrow as pa
import pytest

from cli.main import main
from core.campana.patrones import grafo, patrones
from core.data.almacen import Almacen
from core.flujos.binarias import (
    ExamenBinarioNoPermitido,
    binaria_regla,
    campana_binaria,
    examen_binario,
)
from core.trials.registro import HoldoutYaAbierto, Registro
from core.validate.sinteticas import serie_sintetica
from tests.unit.test_campana import con_reversion_tras_racha


def _serie(semilla: int) -> pa.Table:
    return serie_sintetica(dias=700, semilla=semilla, tf="M15", precio0=1.1, spread=0.00015)


@pytest.fixture
def almacen(tmp_path: Path) -> Almacen:
    a = Almacen(tmp_path)
    a.escribir(
        {("EURUSD", "M15"): con_reversion_tras_racha(_serie(1), 3, 0.0004)}, fuente="dukascopy"
    )
    a.escribir({("GBPUSD", "M15"): _serie(2)}, fuente="dukascopy")
    return a


def _n_pruebas(reg: Registro) -> int:
    return int(reg._con.execute("SELECT COUNT(*) FROM prueba").fetchone()[0])


def test_la_campana_binaria_encuentra_lo_plantado_y_se_reanuda(almacen: Almacen) -> None:
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        r = campana_binaria(almacen=almacen, registro=reg, tfs=["M15"], vencimientos=(1, 3))
        n = _n_pruebas(reg)
    e = r.datos["embudo"]
    assert e["mirados"] > 200 and e["confirmadas"] >= 2 and e["rentables"] >= 2
    buenas = {
        (h["simbolo"], h["patron"], h["vencimiento"], h["direccion"])
        for h in r.datos["hipotesis"]
        if h["confirmada"]
    }
    assert ("EURUSD", "tras 3 barras al alza", 1, -1) in buenas
    assert not any(s == "GBPUSD" for s, *_ in buenas)
    assert (r.carpeta / "informe.html").exists() and r.carpeta.name.startswith("binarias-")
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        r2 = campana_binaria(almacen=almacen, registro=reg, tfs=["M15"], vencimientos=(1, 3))
        assert _n_pruebas(reg) == n  # relanzarla no suma nada
    assert r2.datos == r.datos
    # La API la lista con las demás campañas y abre la regla de una confirmada en el lienzo.
    from fastapi.testclient import TestClient

    from api.app import crear_app
    from workers.tareas import TAREAS

    h = next(x for x in r.datos["hipotesis"] if x["confirmada"])
    assert (r.carpeta / h["estrategia"]).exists()
    with TestClient(crear_app(almacen.raiz, TAREAS)) as c:
        lista = c.get("/api/campanas").json()
        assert [x["modo"] for x in lista] == ["binaria"]
        uno = c.post(
            "/api/campanas/estrategia", json={"carpeta": lista[0]["carpeta"], "id": h["id"]}
        )
        assert uno.status_code == 201, uno.text
        assert "binaria a" in uno.json()["estrategia"]["nombre"]


def _regla(tmp_path: Path, clave: str, lado: str) -> Path:
    p = next(x for x in patrones("M15") if x.clave == clave)
    ruta = tmp_path / "regla.json"
    ruta.write_text(grafo(p, lado, "M15").model_dump_json(exclude_none=True), encoding="utf-8")
    return ruta


def test_una_regla_propia_y_su_examen(almacen: Almacen, tmp_path: Path) -> None:
    ruta = _regla(tmp_path, "rachas:tras 3 barras al alza", "corto")
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        antes = _n_pruebas(reg)
        r = binaria_regla(ruta, "EURUSD", "M15", almacen=almacen, registro=reg, vencimiento=1)
        assert _n_pruebas(reg) == antes + 1
        todo = r.datos["medidas"]["todo"]
        assert todo["acierto"] > todo["exigido"] > 0.55 and todo["p"] < 1e-6
        # Fase 11: la medida sin barras de spread anómalo (aquí no hay) y la sensibilidad al pago.
        c = r.datos["cotizacion"]
        assert c["anomalos"] == 0.0 and not c["sospechosa"]
        assert c["medidas"]["todo"]["n"] == todo["n"]
        s = r.datos["sensibilidad_pago"]
        assert s["minimo"] is not None and s["equilibrio"] < s["minimo"] <= 0.8
        ex = examen_binario(r.carpeta, almacen=almacen, registro=reg)
        assert ex.datos["examen"]["veredicto"] == "superado"
        with pytest.raises(HoldoutYaAbierto):
            examen_binario(r.carpeta, almacen=almacen, registro=reg)
        n = _n_pruebas(reg)
        otra = binaria_regla(ruta, "EURUSD", "M15", almacen=almacen, registro=reg, vencimiento=1)
        assert otra.datos["examen"] == ex.datos["examen"]  # medirla otra vez no lo borra
        assert _n_pruebas(reg) == n  # ni suma otra prueba


def test_el_examen_con_ruta_relativa_y_a_medias(
    almacen: Almacen, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Con la carpeta relativa al directorio de trabajo, el examen no puede fallar después de abrir
    el holdout; y si una apertura de la misma regla quedó sin veredicto (el examen se cortó), se
    completa esa misma en vez de abrir otra."""
    ruta = _regla(tmp_path, "rachas:tras 3 barras al alza", "corto")
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        r = binaria_regla(ruta, "EURUSD", "M15", almacen=almacen, registro=reg, vencimiento=1)
        from core.graph.hash import hash_familia, hash_logica
        from core.graph.migrar import cargar_fichero

        g = cargar_fichero(r.carpeta / "estrategia.json")
        reg.abrir_holdout("EURUSD", "M15", hash_logica(g), familia=hash_familia(g))  # a medias
        monkeypatch.chdir(almacen.raiz)
        ex = examen_binario(r.carpeta.relative_to(almacen.raiz), almacen=almacen, registro=reg)
        assert ex.datos["examen"]["veredicto"] == "superado"
        assert ex.datos["examen"]["aperturas"] == 1
        assert reg.aperturas("EURUSD") == 1
        assert [a["veredicto"] for a in reg.aperturas_de("EURUSD")] == ["superado"]
        with pytest.raises(HoldoutYaAbierto):
            examen_binario(r.carpeta, almacen=almacen, registro=reg)


def test_sin_ventaja_no_se_gasta_el_holdout(almacen: Almacen, tmp_path: Path) -> None:
    ruta = _regla(tmp_path, "rachas:tras 3 barras al alza", "corto")
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        r = binaria_regla(ruta, "GBPUSD", "M15", almacen=almacen, registro=reg, vencimiento=1)
        with pytest.raises(ExamenBinarioNoPermitido):
            examen_binario(r.carpeta, almacen=almacen, registro=reg)
        assert reg.aperturas("GBPUSD") == 0


def test_la_cli(
    almacen: Almacen, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    monkeypatch.setenv("FORJA_DATA_STORE", str(almacen.raiz))
    ruta = _regla(tmp_path, "rachas:tras 3 barras al alza", "corto")
    assert main(["binaria", str(ruta), "--data", "EURUSD", "--vencimiento", "1"]) == 0
    assert "Resultados sobre datos pasados." in capsys.readouterr().out
    doble = tmp_path / "doble.json"
    g = grafo(next(x for x in patrones("M15") if x.clave == "hora:10:00"), "largo", "M15")
    datos = g.model_dump(mode="json", exclude_none=True)
    datos["nodos"] = [n for n in datos["nodos"]] + [
        {
            **n,
            "id": n["id"] + "2",
            **(
                {
                    "entradas": {
                        k: (v + "2" if k == "orden" else v)
                        for k, v in n.get("entradas", {}).items()
                    }
                }
                if n.get("entradas")
                else {}
            ),
        }
        for n in datos["nodos"]
        if n["tipo"].startswith(("orden", "riesgo", "salida"))
    ]
    doble.write_text(__import__("json").dumps(datos), encoding="utf-8")
    assert main(["binaria", str(doble), "--data", "EURUSD"]) == 1  # dos órdenes: no es un contrato


def test_el_umbral_del_examen_se_divide_entre_las_candidatas(
    almacen: Almacen, tmp_path: Path
) -> None:
    ruta = _regla(tmp_path, "rachas:tras 3 barras al alza", "corto")
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        r = binaria_regla(ruta, "EURUSD", "M15", almacen=almacen, registro=reg, vencimiento=1)
        with pytest.raises(ExamenBinarioNoPermitido):
            examen_binario(r.carpeta, almacen=almacen, registro=reg, n_candidatas=0)
        assert reg.aperturas("EURUSD") == 0  # el error va antes de abrir nada
        ex = examen_binario(r.carpeta, almacen=almacen, registro=reg, n_candidatas=4)
    e = ex.datos["examen"]
    assert (e["n_candidatas"], e["umbral"]) == (4, 0.0125)
    assert (e["veredicto"] == "superado") == (e["medida"]["p"] < 0.0125)



def test_la_degradada_en_la_medida_y_en_el_examen(tmp_path: Path) -> None:
    """Fase 19 (ADR-0066): con datos M1 de base, la medida trae la ejecución degradada por tramo y
    el examen la apunta en su apertura (en el informe y en la misma prueba del registro)."""
    a = Almacen(tmp_path / "almacen")
    m1 = serie_sintetica(dias=150, semilla=4, tf="M1", sub=4, precio0=1.1, spread=0.00002)
    a.escribir({("EURUSD", "M1"): con_reversion_tras_racha(m1, 3, 0.0004)}, fuente="dukascopy")
    p = next(x for x in patrones("M1") if x.clave == "rachas:tras 3 barras al alza")
    ruta = tmp_path / "regla.json"
    ruta.write_text(grafo(p, "corto", "M1").model_dump_json(exclude_none=True), encoding="utf-8")
    with Registro(a.raiz / "forja.sqlite") as reg:
        r = binaria_regla(ruta, "EURUSD", "M1", almacen=a, registro=reg, vencimiento=1)
        dg = r.datos["degradada"]
        assert dg["retraso_min"] == 1 and set(dg["medidas"]) == set(r.datos["medidas"])
        assert 0 < dg["medidas"]["todo"]["n"] <= r.datos["medidas"]["todo"]["n"]
        antes = _n_pruebas(reg)
        ex = examen_binario(r.carpeta, almacen=a, registro=reg)
        assert _n_pruebas(reg) == antes + 1  # una sola prueba del holdout
        x = ex.datos["examen"]["degradada"]["medida"]
        assert x["n"] > 0 and ex.datos["examen"]["veredicto"] in ("superado", "rechazado")
        fila = reg._con.execute(
            "SELECT metricas_json FROM prueba WHERE tramo = 'holdout'"
        ).fetchone()
        met = json.loads(fila[0])
        assert met["degradada_n"] == x["n"] and met["degradada_acierto"] == x["acierto"]


def test_sin_m1_de_base_no_hay_degradada_y_se_avisa(almacen: Almacen, tmp_path: Path) -> None:
    ruta = _regla(tmp_path, "rachas:tras 3 barras al alza", "corto")
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        r = binaria_regla(ruta, "EURUSD", "M15", almacen=almacen, registro=reg, vencimiento=1)
    assert "degradada" not in r.datos
    assert any("degradada" in a for a in r.datos["avisos"])
