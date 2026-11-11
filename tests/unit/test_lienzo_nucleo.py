"""Lo que el lienzo pide al núcleo (plan de la Fase 4, §5): vista previa, Flow Heatmap,
diagnóstico, salud, riesgo y estilo.

La vista previa y el flujo solo enseñan señales, nunca resultados (ADR-0036), y nunca barras
posteriores al corte del holdout (ADR-0037).
"""

from pathlib import Path
from typing import Any

import numpy as np
import pytest

from core.data.almacen import Almacen
from core.engine.flujo import flujo, vista_previa
from core.engine.mercado import construir
from core.flujos.vista import mercado_para_lienzo
from core.graph.esquema import Grafo
from core.graph.migrar import cargar, cargar_fichero
from core.graph.salud import estilo, riesgo, salud
from core.trials.registro import Registro
from tests.calibration import estrategias as e
from tests.unit.test_backtest_cli import entorno  # noqa: F401  (fixture)
from tests.unit.test_robustez import tabla_ventaja

REF = Path("tests/paridad/estrategias")


def ref(nombre: str) -> Grafo:
    return cargar_fichero(REF / f"{nombre}.json")


def mercado() -> Any:
    return construir(tabla_ventaja(), "H1", "H1", e.ficha_sintetica())


def dato(g: Grafo) -> dict[str, Any]:
    d: dict[str, Any] = g.model_dump(mode="json")
    return d


# --- vista previa -----------------------------------------------------------------


def test_la_vista_previa_da_senales_y_no_resultados() -> None:
    m = mercado()
    v = vista_previa(ref("01_cruce_ema"), m, ventana=500)
    assert len(v.ts) == 500 and v.ts[-1] == m.barra.ts[-1]
    assert set(v.senales) == {"compra", "venta"}
    for idx in v.senales.values():
        assert all(0 <= j < 500 for j in idx)
    # La entrada se dibuja en la apertura de la barra siguiente, como la ejecuta el motor.
    for orden, idx in v.senales.items():
        for j, k in zip(idx, v.entradas[orden], strict=True):
            assert k == j + 1 or k == -1
    campos = set(vars(v))
    assert not campos & {"operaciones", "neto", "metricas", "equity", "beneficio"}


def test_la_vista_previa_no_mira_al_futuro() -> None:
    """Cortar los datos en t no cambia las señales hasta t."""
    t = tabla_ventaja()
    completo = construir(t, "H1", "H1", e.ficha_sintetica())
    corto = construir(t.slice(0, t.num_rows - 300), "H1", "H1", e.ficha_sintetica())
    a = vista_previa(ref("03_rsi_media"), completo, ventana=completo.barra.n)
    b = vista_previa(ref("03_rsi_media"), corto, ventana=corto.barra.n)
    n = corto.barra.n - 1  # la última del corto puede no estar cerrada en el largo
    for orden in a.senales:
        assert [j for j in a.senales[orden] if j < n] == [j for j in b.senales[orden] if j < n]


def test_el_mercado_del_lienzo_termina_en_el_corte(entorno: Path) -> None:  # noqa: F811
    almacen = Almacen(entorno / "almacen")
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        m, corte_ns = mercado_para_lienzo(almacen, reg, "XAUUSD", "H1")
        # No registra ninguna prueba: solo fija el corte si el activo no lo tenía.
        assert reg._con.execute("SELECT count(*) FROM prueba").fetchone()[0] == 0
        assert reg.corte("XAUUSD") is not None
    assert int(m.base.ts[-1]) + 15 * 60 * 10**9 <= corte_ns
    assert int(m.barra.ts[-1]) < corte_ns


# --- Flow Heatmap y diagnóstico ----------------------------------------------------


def test_flujo_por_cable_y_diagnostico() -> None:
    m = mercado()
    f = flujo(ref("07_adx_tendencia"), m)
    assert f.cables, "sin cables booleanos"
    for c in f.cables:
        assert 0.0 <= c.pct <= 100.0
        assert c.barras > 0
    # Cada `y` dice cuál de sus entradas la apaga más veces.
    for d in f.diagnostico:
        assert d.bloquea in d.entradas
        assert all(0.0 <= x <= 100.0 for x in d.apaga_sola.values())
    for o in f.ordenes:
        assert o.senales >= 0 and 0.0 <= o.pct <= 100.0
    assert not set(vars(f)) & {"operaciones", "neto", "metricas", "equity"}


def test_una_condicion_que_nunca_se_cumple_bloquea_todo() -> None:
    d = dato(ref("01_cruce_ema"))
    d["nodos"].append({"id": "nunca", "tipo": "logica.comparar",
                       "entradas": {"a": "precio.close", "b": "precio.close"},
                       "params": {"operador": {"valor": ">"}}})  # fmt: skip
    d["nodos"].append(
        {"id": "y_compra", "tipo": "logica.y", "entradas": {"a": "sube", "b": "nunca"}}
    )
    for n in d["nodos"]:
        if n["id"] == "compra":
            n["entradas"]["senal"] = "y_compra"
    f = flujo(cargar(d), mercado())
    diag = {x.nodo: x for x in f.diagnostico}["y_compra"]
    assert diag.bloquea == "b"
    cable = {(c.origen, c.destino): c for c in f.cables}[("nunca.senal", "y_compra.b")]
    assert cable.pct == 0.0
    orden = {o.orden: o for o in f.ordenes}["compra"]
    assert orden.senales == 0


# --- salud, riesgo y estilo ---------------------------------------------------------


def test_salud_de_un_grafo_sano_y_de_uno_con_problemas() -> None:
    s = salud(ref("01_cruce_ema"))
    assert s.pct == 100.0 and not s.fallos
    d = dato(ref("18_stop_pct_dinero"))
    for n in d["nodos"]:
        if n["tipo"] == "riesgo.dinero":
            n["tipo"], n["params"] = "riesgo.porcentaje", {"riesgo_pct": {"valor": 3.0}}
    s = salud(cargar(d))
    assert "riesgo_alto" in {x.codigo for x in s.fallos}
    assert s.pct < 100.0


def test_salud_avisa_de_un_parametro_en_el_borde() -> None:
    d = dato(ref("01_cruce_ema"))
    d["nodos"][0]["params"]["periodo"] = {
        "valor": 5,
        "min": 5,
        "max": 50,
        "paso": 1,
        "optimizable": True,
    }
    assert "borde_de_rango" in {x.codigo for x in salud(cargar(d)).fallos}


def test_salud_avisa_de_condiciones_contradictorias() -> None:
    d = dato(ref("01_cruce_ema"))
    d["nodos"] += [
        {"id": "no_sube", "tipo": "logica.no", "entradas": {"a": "sube"}},
        {"id": "imposible", "tipo": "logica.y", "entradas": {"a": "sube", "b": "no_sube"}},
    ]
    for n in d["nodos"]:
        if n["id"] == "compra":
            n["entradas"]["senal"] = "imposible"
    assert "contradiccion" in {x.codigo for x in salud(cargar(d)).fallos}


def test_salud_con_operaciones_avisa_de_demasiados_parametros() -> None:
    g = ref("01_cruce_ema")
    assert "pocas_operaciones" not in {x.codigo for x in salud(g, operaciones=1000).fallos}
    d = dato(g)
    for n in d["nodos"][:2]:
        n["params"]["periodo"] |= {"min": 2, "max": 200, "paso": 1, "optimizable": True}
    assert "pocas_operaciones" in {x.codigo for x in salud(cargar(d), operaciones=40).fallos}


def test_riesgo_por_operacion() -> None:
    r = riesgo(ref("18_stop_pct_dinero"), capital=10_000.0)
    assert r.pct == pytest.approx(1.0)  # 100 USD de 10.000, con una posición a la vez
    assert (
        riesgo(ref("01_cruce_ema"), capital=10_000.0).pct is None
    )  # lote fijo: depende del precio


@pytest.mark.parametrize(
    ("tf", "duracion", "esperado"),
    [("M5", None, "scalping"), ("H1", None, "intradia"), ("D1", None, "swing"),
     ("H1", 30.0, "scalping"), ("H1", 600.0, "intradia"), ("M15", 4000.0, "swing")],
)  # fmt: skip
def test_estilo(tf: str, duracion: float | None, esperado: str) -> None:
    d = dato(ref("01_cruce_ema")) | {"timeframe": tf}
    assert estilo(cargar(d), duracion_mediana_min=duracion) == esperado


def test_estilo_por_la_salida_por_tiempo() -> None:
    g = ref("09_cci_tiempo")  # sale por tiempo en barras
    assert estilo(g) in ("scalping", "intradia", "swing")
    d = dato(g) | {"timeframe": "H4"}
    for n in d["nodos"]:
        if n["tipo"] == "salida.tiempo":
            n["params"] = {"modo": {"valor": "fin_dia"}, "barras": {"valor": 1}}
    assert estilo(cargar(d)) == "intradia"


def test_las_series_del_flujo_son_las_del_motor() -> None:
    """El flujo no recalcula nada a su manera: usa las series que evalúa el compilador."""
    from core.engine.compilar import evaluar_series

    g, m = ref("07_adx_tendencia"), mercado()
    ev = evaluar_series(g, m)
    f = flujo(g, m)
    for c in f.cables:
        nodo, puerto = c.origen.split(".")
        v = np.asarray(ev.valores[(nodo, puerto)], bool)
        assert c.pct == pytest.approx(100.0 * v.mean())


def test_auditoria_comparaciones_opuestas() -> None:
    """`rapida > lenta` y `lenta > rapida` (la misma, girada) unidas por un Y: nunca."""
    d = dato(ref("01_cruce_ema"))
    d["nodos"] += [
        {"id": "encima", "tipo": "logica.comparar", "entradas": {"a": "rapida", "b": "lenta"},
         "params": {"operador": {"valor": ">"}}},
        {"id": "debajo", "tipo": "logica.comparar", "entradas": {"a": "lenta", "b": "rapida"},
         "params": {"operador": {"valor": ">"}}},
        {"id": "nunca", "tipo": "logica.y", "entradas": {"a": "encima", "b": "debajo"}},
        {"id": "filtro", "tipo": "logica.y", "entradas": {"a": "sube", "b": "nunca"}},
    ]  # fmt: skip
    for n in d["nodos"]:
        if n["id"] == "compra":
            n["entradas"]["senal"] = "filtro"
    fallos = [x for x in salud(cargar(d)).fallos if x.codigo == "contradiccion"]
    assert fallos and fallos[0].nodo == "nunca"
    # Con >= y <= sí pueden cumplirse a la vez (iguales): no es contradicción.
    d["nodos"][-3]["params"]["operador"]["valor"] = ">="
    d["nodos"][-4]["params"]["operador"]["valor"] = ">="
    assert "contradiccion" not in {x.codigo for x in salud(cargar(d)).fallos}


def test_auditoria_sin_stop_justificado() -> None:
    d = dato(ref("01_cruce_ema"))
    d["nodos"] = [n for n in d["nodos"] if not n["id"].startswith("stop_")]
    d["excepcion_sin_stop"] = "sale por señal contraria"
    s = salud(cargar(d))
    assert [x.mensaje for x in s.fallos if x.codigo == "sin_stop"] == [
        "opera sin stop de pérdida por la excepción: «sale por señal contraria»"
    ]


def test_auditoria_ia_de_otro_activo_o_desfasada() -> None:
    g = ref("34_ia")
    otro = {"simbolo": "EURUSD", "hasta": "2023-01-01"}
    g = g.model_copy(update={"nodos": [n.model_copy(update={"modelo": n.modelo | otro})
                                       if n.modelo else n for n in g.nodos]})  # fmt: skip
    codigos = {x.codigo for x in salud(g, simbolo="XAUUSD", corte="2024-06-01").fallos}
    assert {"ia_otro_activo", "ia_desfasada"} <= codigos
    assert not {"ia_otro_activo", "ia_desfasada"} & {
        x.codigo for x in salud(g, simbolo="eurusd", corte="2023-01-01").fallos
    }
