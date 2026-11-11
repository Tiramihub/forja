"""Diseñador multi-régimen (plan de la fase 7, §2): elige por estado con el SQN de las operaciones
de cada candidata, monta un grafo válido con un router por dirección y busca la combinación."""

from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa

from core.graph.esquema import Grafo
from core.graph.migrar import cargar_fichero
from core.graph.validar import validar
from core.optimize.multiregimen import (
    ConfigMultiRegimen,
    apta,
    disenar,
    montar,
    puntuar,
    subgrafo_senal,
)

REF = Path(__file__).resolve().parents[1] / "paridad" / "estrategias"


def ref(nombre: str) -> Grafo:
    return cargar_fichero(REF / f"{nombre}.json")


def ops(filas: list[tuple[str, int, float]]) -> pa.Table:
    """Operaciones guionizadas: (régimen, dirección, R)."""
    return pa.table({"regimen": [f[0] for f in filas], "direccion": [f[1] for f in filas],
                     "r": [f[2] for f in filas]})  # fmt: skip


def buenas(
    estado: str, lado: int, media: float, n: int = 40, semilla: int = 0
) -> list[tuple[str, int, float]]:
    rng = np.random.default_rng(semilla)
    return [(estado, lado, float(x)) for x in rng.normal(media, 1.0, n)]


def test_puntua_por_estado_y_direccion() -> None:
    t = ops(buenas("tendencia_alcista", 1, 0.5) + buenas("rango_tranquilo", -1, -0.4)
            + buenas("choque", 1, 1.0, n=5))  # fmt: skip
    p = {(x.estado, x.lado): x for x in puntuar("a", t, ConfigMultiRegimen())}
    assert p[("tendencia_alcista", "largo")].sqn > 2
    assert p[("rango_tranquilo", "corto")].sqn < 0
    assert ("choque", "largo") not in p  # menos del mínimo de operaciones


def test_el_subgrafo_de_la_senal() -> None:
    g = ref("01_cruce_ema")
    nodos, nueva = subgrafo_senal(g, "sube.senal", "c1_")
    assert {n["id"] for n in nodos} == {"c1_sube", "c1_rapida", "c1_lenta"}
    assert nueva == "c1_sube.senal"
    rapida = next(n for n in nodos if n["id"] == "c1_rapida")
    assert rapida["entradas"]["serie"] == "precio.close"  # las fuentes no se renombran


def test_monta_un_grafo_valido() -> None:
    cand = {"cruce": ref("01_cruce_ema"), "rsi": ref("03_rsi_media")}
    eleccion = {("tendencia_alcista", "largo"): "cruce", ("rango_tranquilo", "largo"): "rsi",
                ("tendencia_bajista", "corto"): "cruce"}  # fmt: skip
    g = montar(eleccion, cand, "H1", ConfigMultiRegimen())
    assert validar(g) == []
    router = next(n for n in g.nodos if n.id == "router_largo")
    assert set(router.entradas) == {"s_tendencia_alcista", "s_rango_tranquilo"}
    assert {n.id for n in g.nodos} >= {"compra", "venta", "router_corto", "riesgo_compra"}


def test_apta() -> None:
    assert apta(ref("01_cruce_ema")) is None
    assert "no son a mercado" in (apta(ref("11_ruptura_dia_oco")) or "")
    assert "modelo" in (apta(ref("34_ia")) or "")


def test_elige_la_mejor_por_estado_y_la_combinacion() -> None:
    """El cruce gana en tendencia y el RSI en rango; la combinación se queda con las dos."""
    cand = {"cruce": ref("01_cruce_ema"), "rsi": ref("03_rsi_media")}
    cruce = buenas("tendencia_alcista", 1, 0.6) + buenas("rango_tranquilo", 1, -0.3, semilla=1)
    rsi = buenas("tendencia_alcista", 1, 0.1, semilla=2) + buenas("rango_tranquilo", 1, 0.5, 40, 3)
    guion = {"cruce": ops(cruce), "rsi": ops(rsi)}
    nombres = {id(g): c for c, g in cand.items()}

    def operaciones(g: Grafo) -> Any:
        return guion["cruce" if any(n.tipo == "indicador.ema" for n in g.nodos) else "rsi"]

    def evaluar(g: Grafo) -> tuple[float, dict[str, Any]]:
        # Vale más con las dos sub-estrategias que con una.
        routers = [n for n in g.nodos if n.tipo == "ia.smart_router"]
        return float(sum(len(r.entradas) for r in routers)), {}

    r = disenar(cand, operaciones, evaluar, "H1")
    assert r.opciones[("tendencia_alcista", "largo")][0] == "cruce"
    assert r.opciones[("rango_tranquilo", "largo")] == ["rsi"]  # el cruce pierde ahí
    assert r.mejor is not None
    assert r.mejor.eleccion[("tendencia_alcista", "largo")] == "cruce"
    assert r.mejor.eleccion[("rango_tranquilo", "largo")] == "rsi"
    assert len(r.combinaciones) >= 2 and nombres  # probó alternativas


def test_con_el_motor() -> None:
    """De punta a punta en el motor, sobre una serie sintética: el grafo montado corre."""
    from core.data.ficha import fichas_ejemplo
    from core.engine.mercado import construir
    from core.engine.motor import Config, ejecutar
    from core.validate.sinteticas import serie_sintetica

    m = construir(serie_sintetica(dias=300, semilla=4), "H1", "H1", fichas_ejemplo()["XAUUSD"])
    cand = {
        "cruce": ref("01_cruce_ema"),
        "rsi": ref("03_rsi_media"),
        "sar": ref("08_sar_contraria"),
    }

    def operaciones(g: Grafo) -> Any:
        return ejecutar(g, m, Config()).operaciones

    def evaluar(g: Grafo) -> tuple[float, dict[str, Any]]:
        r = ejecutar(g, m, Config())
        return float(np.nansum(r.operaciones.column("r").to_numpy())), {}

    r = disenar(cand, operaciones, evaluar, "H1", ConfigMultiRegimen(min_operaciones=5))
    assert r.puntuaciones
    if r.mejor is not None:
        assert validar(r.mejor.grafo) == []


def test_una_candidata_que_no_compila_se_descarta() -> None:
    cand = {"cruce": ref("01_cruce_ema"), "rsi": ref("03_rsi_media")}
    guion = ops(buenas("tendencia_alcista", 1, 0.6))

    def operaciones(g: Grafo) -> Any:
        if any(n.tipo == "indicador.rsi" for n in g.nodos):
            raise ValueError("indicador.rsi no tiene evaluador en el motor")
        # La candidata corre con la gestión común, no con sus salidas.
        assert {n.tipo for n in g.nodos} >= {"salida.stop_atr", "salida.objetivo_r"}
        return guion

    r = disenar(cand, operaciones, lambda g: (1.0, {}), "H1")
    assert "no compila" in r.descartadas["rsi"] and set(r.puntuadas) == {"cruce"}
    assert r.mejor is not None
