"""Fase 14, medida válida (plan de la fase 14, ADR-0060): los lotes exactos de la validación, la
identidad de la prueba, los contadores de descartes del motor y la operabilidad con lotes reales."""

from typing import Any

import pytest

from core.engine import nucleo as nu
from core.engine.motor import Config
from core.flujos.backtest import params_cuenta
from core.flujos.fondeo import criterio
from core.flujos.propfirm import OPERABLE_MAX, entradas_abiertas, operabilidad
from core.graph.migrar import cargar
from core.propfirm import Fase, PerfilProp
from tests.unit.test_motor import SENAL, SIN_SLIP, SPREAD, correr, grafo, plano, stop, unica

EXACTOS = Config(slippage_valor=0.0, lotes="exactos")


def _riesgo(tipo: str, **params: float) -> dict[str, Any]:
    return {"id": "riesgo", "tipo": tipo, "entradas": {"orden": "entrada"},
            "params": {k: {"valor": v} for k, v in params.items()}}  # fmt: skip


# --- 1. Lotes exactos ---------------------------------------------------------------------


def test_por_defecto_los_lotes_son_reales() -> None:
    assert Config().lotes == "reales"


def test_con_lotes_exactos_no_hay_rechazo_por_lote_minimo() -> None:
    """0,01 de riesgo con un stop de 2: 0,005 lotes, por debajo del mínimo (0,01). Con lotes
    reales se rechaza; con lotes exactos se abre y arriesga justo lo pedido."""
    g = grafo([stop(2.0)], riesgo=_riesgo("riesgo.dinero", importe=0.01))
    filas = [*SENAL, *plano(4, 101)]
    real = correr(filas, g)
    assert real.operaciones.num_rows == 0
    assert real.descartes["rechazo_lote_minimo"] == 1
    op = unica(correr(filas, g, config=EXACTOS))
    assert op["lotes"] == pytest.approx(0.005, rel=1e-6)
    assert op["riesgo"] == pytest.approx(0.01, rel=1e-6)


def test_con_lotes_exactos_el_riesgo_es_el_pedido() -> None:
    """1 % de 10 000 con un stop de 3: 33,3333... lotes. Con lotes reales, 33,33 (el paso es
    0,01) y un riesgo de 99,99; con lotes exactos, 100."""
    g = grafo([stop(3.0)], riesgo=_riesgo("riesgo.porcentaje", riesgo_pct=1.0))
    filas = [*SENAL, *plano(4, 101)]
    real = unica(correr(filas, g))
    assert real["lotes"] == pytest.approx(33.33)
    assert real["riesgo"] == pytest.approx(99.99)
    exacto = unica(correr(filas, g, config=EXACTOS))
    assert exacto["lotes"] == pytest.approx(100.0 / 3.0, rel=1e-6)
    assert exacto["riesgo"] == pytest.approx(100.0, rel=1e-6)


def test_el_margen_sigue_aplicandose_con_lotes_exactos() -> None:
    """50 lotes a 100,9 con apalancamiento 1 piden 5045 de margen; con 1000 de capital no cabe,
    tampoco con lotes exactos."""
    g = grafo([stop(2.0)], riesgo=_riesgo("riesgo.lote_fijo", lotes=50.0))
    cfg = Config(slippage_valor=0.0, lotes="exactos", capital=1000.0, apalancamiento=1.0)
    r = correr([*SENAL, *plano(4, 101)], g, config=cfg)
    assert r.operaciones.num_rows == 0
    assert r.descartes["rechazo_margen"] == 1
    assert r.descartes["episodios_margen"] == 1


# --- 2. Identidad de la prueba ------------------------------------------------------------


def test_la_identidad_de_siempre_no_cambia_y_los_lotes_exactos_son_otra_prueba() -> None:
    assert params_cuenta(Config()) == {}
    assert params_cuenta(Config(lotes="exactos")) == {"motor.lotes": "exactos"}
    assert params_cuenta(Config(capital=100_000.0, lotes="exactos")) == {
        "motor.capital": 100_000.0,
        "motor.lotes": "exactos",
    }


# --- 3. Contadores de descartes -----------------------------------------------------------


def _siempre(n_ordenes: int = 1) -> Any:
    """La señal está encendida en cada barra con el cierre por encima de 100,5 y cada orden pide
    un lote por debajo del mínimo: el motor lo intenta (y lo descarta) barra tras barra."""
    nodos: list[dict[str, Any]] = [
        {"id": "umbral", "tipo": "matematica.constante", "params": {"valor": {"valor": 100.5}}},
        {"id": "alto", "tipo": "logica.comparar", "entradas": {"a": "precio.close", "b": "umbral"},
         "params": {"operador": {"valor": ">"}}},
    ]  # fmt: skip
    for i in range(n_ordenes):
        nodos += [
            {"id": f"o{i}", "tipo": "orden.mercado", "entradas": {"senal": "alto"},
             "params": {"direccion": {"valor": "largo"}}},
            {"id": f"r{i}", "tipo": "riesgo.dinero", "entradas": {"orden": f"o{i}"},
             "params": {"importe": {"valor": 0.01}}},
            {"id": f"s{i}", "tipo": "salida.stop_fijo", "entradas": {"orden": f"o{i}"},
             "params": {"distancia": {"valor": 2.0}, "unidad": {"valor": "precio"}}},
        ]  # fmt: skip
    return cargar({"schema_version": "1.0", "id": "siempre", "nombre": "siempre",
                   "timeframe": "M15", "nodos": nodos})  # fmt: skip


def test_los_reintentos_de_una_misma_senal_son_un_solo_episodio() -> None:
    """Seis barras altas seguidas, tres bajas y cuatro altas: dos episodios. La señal de la última
    barra no llega a ejecutarse (no hay barra siguiente)."""
    filas = [*plano(3), *plano(6, 101), *plano(3), *plano(4, 101)]
    r = correr(filas, _siempre())
    assert r.operaciones.num_rows == 0
    assert r.descartes["rechazo_lote_minimo"] == 6 + 3
    assert r.descartes["episodios_lote"] == 2
    assert r.eventos.column("evento").to_pylist().count("rechazo_lote_minimo") == 9


def test_los_contadores_no_se_cortan_cuando_la_tabla_de_eventos_se_llena() -> None:
    """Seis órdenes descartadas en cada barra: más eventos que hueco en la tabla (dos por barra y
    16 de margen). La tabla se corta; los contadores, no."""
    n = 40
    r = correr(plano(n, 101.0), _siempre(6))
    esperados = 6 * (n - 1)
    assert r.eventos.num_rows < esperados  # la tabla se llenó
    assert r.descartes["rechazo_lote_minimo"] == esperados
    assert r.descartes["episodios_lote"] == 6  # un episodio por orden


def test_los_descartes_nombran_todos_los_tipos() -> None:
    r = correr([*SENAL, *plano(4, 101)], grafo([stop(2.0)]), config=SIN_SLIP)
    assert set(r.descartes) == {
        "rechazo_lote_minimo", "rechazo_margen", "oco_ambiguo_descartado", "orden_sin_nivel",
        "maximo_de_posiciones", "orden_cancelada", "episodios_lote", "episodios_margen",
        "nivel_del_lado_equivocado", "beneficio_riesgo_minimo",  # ADR-0070
    }  # fmt: skip
    assert not any(r.descartes.values())
    assert len(nu.EVENTOS) + 1 + 2 == nu.N_CONT  # un contador por código (el 0 no se usa) y dos


# --- 4. Operabilidad ----------------------------------------------------------------------


def test_operabilidad_cuenta_episodios_frente_a_entradas() -> None:
    d = {"episodios_lote": 3, "episodios_margen": 1}
    o = operabilidad(d, entradas=36)
    assert o["entradas"] == 36 and o["episodios_lote"] == 3 and o["episodios_margen"] == 1
    assert o["fraccion_perdida"] == pytest.approx(4 / 40)
    assert o["operable"]  # justo el 10 %: operable; el límite es «más del 10 %»
    assert OPERABLE_MAX == 0.10
    peor = operabilidad({"episodios_lote": 5, "episodios_margen": 0}, entradas=36)
    assert peor["fraccion_perdida"] == pytest.approx(5 / 41) and not peor["operable"]
    nada = operabilidad({"episodios_lote": 0, "episodios_margen": 0}, entradas=0)
    assert nada["fraccion_perdida"] == 0.0 and nada["operable"]


def test_el_criterio_de_fondeo_exige_que_se_pueda_operar() -> None:
    perfil = PerfilProp(nombre="p", capital=100_000.0, fases=[Fase(objetivo_pct=8.0)],
                        perdida_diaria_pct=5.0, perdida_total_pct=10.0, tarifa=100.0)  # fmt: skip
    conf = {"p_pasar": 0.9, "p_violar": {"diaria": 0.0, "total": 0.0}, "pago_medio": 1000.0,
            "coste_por_pase": 100.0}  # fmt: skip
    sin_perdidas = operabilidad({"episodios_lote": 0, "episodios_margen": 0}, entradas=50)
    bien = criterio("robusto", False, conf, 0, None, perfil, sin_perdidas)
    assert bien["apta"] and bien["ventaja"] and bien["operable"]
    muchas = operabilidad({"episodios_lote": 30, "episodios_margen": 0}, entradas=50)
    mal = criterio("robusto", False, conf, 0, None, perfil, muchas)
    assert not mal["apta"] and mal["motivos"] == ["operabilidad"]
    assert mal["ventaja"] and not mal["operable"]
    sin_ventaja = criterio("rechazado", False, None, 0, None, perfil, None)
    assert not sin_ventaja["ventaja"] and sin_ventaja["operable"] is None


def test_las_entradas_son_unicas_por_orden_y_barra_aunque_haya_cierres_parciales() -> None:
    """Un cierre parcial añade una fila a la tabla de operaciones: dos filas, una entrada."""
    parcial = {"id": "parcial", "tipo": "salida.parcial", "entradas": {"orden": "entrada"},
               "params": {"fraccion": {"valor": 0.5}, "objetivo_r": {"valor": 1.0}}}  # fmt: skip
    entrada = 100.8 + SPREAD
    filas = [*SENAL, (100.8, 101.0, 100.6, 100.9), (100.9, entrada + 1.2, 100.8, 101.5),
             *plano(3, 101.5)]  # fmt: skip
    r = correr(filas, grafo([stop(1.0), parcial]))
    assert r.operaciones.num_rows == 2
    assert entradas_abiertas(r.operaciones) == 1
    assert entradas_abiertas(correr(plano(5), grafo([stop(1.0)])).operaciones) == 0


def test_un_episodio_que_se_recupera_en_un_reintento_no_es_una_entrada_perdida() -> None:
    """La señal está encendida desde la barra 3 y el stop es de 1 ATR (periodo 2). Las tres
    primeras barras tienen un rango de 100: el lote que pide 0,5 de riesgo (0,005) queda por
    debajo del mínimo y se rechaza barra tras barra. Al calmarse el ATR el reintento abre: el
    episodio se recupera (0 perdidos) y hay una operación."""
    nodos: list[dict[str, Any]] = [
        {"id": "umbral", "tipo": "matematica.constante", "params": {"valor": {"valor": 100.5}}},
        {"id": "alto", "tipo": "logica.comparar", "entradas": {"a": "precio.close", "b": "umbral"},
         "params": {"operador": {"valor": ">"}}},
        {"id": "o", "tipo": "orden.mercado", "entradas": {"senal": "alto"},
         "params": {"direccion": {"valor": "largo"}}},
        {"id": "r", "tipo": "riesgo.dinero", "entradas": {"orden": "o"},
         "params": {"importe": {"valor": 0.5}}},
        {"id": "s", "tipo": "salida.stop_atr", "entradas": {"orden": "o"},
         "params": {"multiplo": {"valor": 1.0}, "periodo_atr": {"valor": 2}}},
    ]  # fmt: skip
    g = cargar({"schema_version": "1.0", "id": "recupera", "nombre": "recupera",
                "timeframe": "M15", "nodos": nodos})  # fmt: skip
    filas = [*plano(3), *[(101.0, 150.0, 50.0, 101.0)] * 3, *plano(8, 101.0)]
    r = correr(filas, g)
    assert r.descartes["rechazo_lote_minimo"] >= 2  # los reintentos se ven en los eventos
    assert r.descartes["episodios_lote"] == 0  # pero el episodio acabó abriéndose
    assert r.operaciones.num_rows == 1
