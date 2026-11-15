"""El generador del diagnóstico de la fase 14: tabla, recuento por causa, orden y última línea."""

import json
from pathlib import Path
from typing import Any

from scripts.diagnostico_fase14 import NOTA_FINAL, causa_de, generar, primera_capa

AVISO = "Evaluación sobre datos pasados."


def _tramo(ops: int | None, neto: float | None, pf: float | None, sh: float | None) -> dict:
    return {"operaciones": ops, "neto": neto, "pf": pf, "sharpe": sh}


def _capas(*fallos: str) -> list[dict[str, str]]:
    claves = ["embudo", "beta", "dsr", "azar", "pbo"]
    return [{"clave": c, "estado": "falla" if c in fallos else "aprobado"} for c in claves]


def _fila(**kw: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "veredicto": "rechazado",
        "motivos": [],
        "explicacion": "",
        "capas": _capas(),
        "tramos": {
            "entrenamiento": _tramo(200, 10.0, 1.3, 1.0),
            "prueba": _tramo(100, 5.0, 1.2, 0.8),
            "total": _tramo(300, 15.0, 1.25, 0.9),
        },
        "descartes": {},
        "criterio": {"apta": False, "ventaja": False, "operable": None, "motivos": []},
        "operabilidad": None,
        "confirmado": None,
        "carpeta": "x",
        "validacion": "y",
        "perfil": "perfil-generico-2-fases.json",
    }
    return base | kw


def _ejemplo() -> dict[str, dict[str, Any]]:
    muestra = _fila(
        motivos=["muestra"],
        explicacion=(
            f"Rechazada. Tamaño de muestra: 15 operaciones fuera de muestra (mínimo 30) y 54 en "
            f"total (mínimo 100). {AVISO}"
        ),
        capas=_capas("embudo"),
        tramos={
            "entrenamiento": _tramo(39, 1.0, 1.1, None),
            "prueba": _tramo(15, -1.0, None, None),
            "total": _tramo(54, 0.0, None, 0.1),
        },
    )
    oos = _fila(
        motivos=["rendimiento_oos"],
        explicacion=(
            "Rechazada. Rendimiento fuera de muestra: Sharpe del tramo de prueba 0.26 "
            f"(mínimo 0.5). {AVISO}"
        ),
        capas=_capas("embudo"),
        tramos={
            "entrenamiento": _tramo(300, 20.0, 1.4, 1.2),
            "prueba": _tramo(120, 1.0, 1.0, 0.26),
            "total": _tramo(420, 21.0, 1.3, 0.9),
        },
    )
    ventaja = _fila(
        veredicto="moderado",
        motivos=["sensibilidad_moderada"],
        explicacion=f"Moderada. El 55 % de las variantes pasa el embudo. {AVISO}",
        capas=[{"clave": "embudo", "estado": "aprobado"}],
        criterio={
            "apta": False,
            "ventaja": True,
            "operable": True,
            "motivos": ["pasar"],
            "explicacion": ["pasa todas las fases menos del 50 % de las veces"],
        },
        operabilidad={"operable": True, "fraccion_perdida": 0.04, "maximo": 0.1},
    )
    nula = _fila(
        motivos=["deriva_del_activo", "muestra"],
        capas=_capas("beta"),
        tramos={
            "entrenamiento": _tramo(0, 0.0, None, None),
            "prueba": _tramo(0, 0.0, None, None),
            "total": _tramo(None, None, None, None),
        },
    )
    return {
        "estrat-a|ES": muestra,
        "estrat-b|NQ": oos,
        "estrat-c|XAUUSD": ventaja,
        "estrat-a|GDAXI": nula,
    }


def _doc(oro: str | None = None) -> str:
    return generar(_ejemplo(), oro)


def test_la_tabla_respeta_el_orden_y_el_formato() -> None:
    lineas = [x for x in _doc().splitlines() if x.startswith("| estrat-")]
    assert [x.split(" | ")[0:2] for x in lineas] == [
        ["| estrat-a", "ES"],
        ["| estrat-b", "NQ"],
        ["| estrat-c", "XAUUSD"],
        ["| estrat-a", "GDAXI"],
    ]
    muestra, oos = lineas[0], lineas[1]
    assert muestra.startswith("| estrat-a | ES | 54 | — | — | — | rechazado | embudo |")
    assert "15 operaciones fuera de muestra (mínimo 30)" in muestra
    assert "| 420 | 1,20 | 0,26 | 1,30 | rechazado | embudo |" in oos
    assert "Sharpe del tramo de prueba 0,26 (mínimo 0,5)." in oos
    assert "datos pasados" not in oos
    assert lineas[3].startswith(
        "| estrat-a | GDAXI | — | — | — | — | rechazado | beta | Sharpe de prueba —; 0"
    )


def test_recuento_por_motivo_y_por_causa() -> None:
    d = _doc()
    assert "- `muestra`: 2" in d
    assert "- `rendimiento_oos`: 1" in d
    assert "- `deriva_del_activo`: 1" in d
    assert "- falta de muestra: 2" in d  # estrat-a|ES y la que tiene muestra y deriva
    assert "- sin ventaja fuera de muestra: 1" in d
    assert "- coste: 0" in d
    assert "- sin causa de rechazo: 1" in d
    assert "- estrat-a: falta de muestra (2 de 2)" in d
    assert "- estrat-b: sin ventaja fuera de muestra (1 de 1)" in d
    assert "- NQ: sin ventaja fuera de muestra (1 de 1)" in d


def test_clasificacion_por_prioridad() -> None:
    assert causa_de(["rendimiento_oos", "costes"])[0] == "coste"
    assert causa_de(["deriva_del_activo", "muestra"])[0] == "muestra"
    assert causa_de(["holdout_sharpe"])[0] == "ventaja"
    assert causa_de(["riesgo"])[0] == "riesgo"
    assert causa_de(["sensibilidad_moderada"])[0] == "sin_causa"
    assert causa_de([])[0] == "sin_causa"


def test_primera_capa() -> None:
    assert primera_capa({"capas": _capas("azar", "beta")}) == "beta"
    assert primera_capa({"veredicto": "rechazado", "capas": _capas()}) == "veredicto"
    assert primera_capa({"veredicto": "moderado", "capas": _capas()}) == "—"


def test_ventaja_y_ausencia_de_ventaja() -> None:
    d = _doc()
    assert "- estrat-c / XAUUSD: moderado, operable: se pierde el 4,0 % de las entradas" in d
    sin = generar({"a|ES": _fila(motivos=["costes"], capas=_capas("embudo"))}, None)
    assert "Ninguna pareja tiene ventaja con la medida válida." in sin
    assert "- coste: 1" in sin


def test_oro_y_ultima_linea() -> None:
    sin = _doc()
    assert "## 4. El caso del oro\n\nPendiente.\n" in sin
    con = _doc(f"La cuenta cae por los datos de 2003.\n{NOTA_FINAL}\n")
    assert "La cuenta cae por los datos de 2003." in con
    assert "Pendiente." not in con
    for d in (sin, con):
        assert d.endswith(f"\n{NOTA_FINAL}\n")
        assert d.count(NOTA_FINAL) == 1
        assert "datos pasados" not in d.replace(NOTA_FINAL, "")


def test_es_determinista_y_serializable(tmp_path: Path) -> None:
    ruta = tmp_path / "remedida.json"
    ruta.write_text(json.dumps(_ejemplo(), ensure_ascii=False), encoding="utf-8")
    filas = json.loads(ruta.read_text(encoding="utf-8"))
    assert generar(filas, None) == generar(filas, None) == _doc()
