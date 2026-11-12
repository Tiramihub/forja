"""El replay (plan de la fase 7, §4): las órdenes manuales pasan por el mismo motor, y nunca se
enseña una barra del holdout."""

import json
from pathlib import Path

import numpy as np
import pytest

from core.data.almacen import Almacen
from core.engine.motor import ejecutar
from core.engine.replay import ErrorReplay, OrdenManual, plan_manual
from core.flujos.backtest import ErrorBacktest
from core.flujos.replay import (
    guardar_sesion,
    leer_sesion,
    listar_sesiones,
    mercado_replay,
    simular,
    velas,
)
from core.graph.migrar import cargar
from core.metrics.metricas import calcular, resumen
from core.trials.registro import Registro
from core.validate.sinteticas import serie_sintetica

REF = Path(__file__).resolve().parents[1] / "paridad" / "estrategias"
INICIO = 0
FIN = 2**62


def _almacen(tmp_path: Path) -> Almacen:
    a = Almacen(tmp_path)
    a.escribir({("XAUUSD", "H1"): serie_sintetica(dias=300, semilla=3)}, fuente="dukascopy")
    return a


def _grafo_con_objetivo() -> dict:  # type: ignore[type-arg]
    d = json.loads((REF / "01_cruce_ema.json").read_text(encoding="utf-8"))
    params = {"distancia": {"valor": 1.5}, "unidad": {"valor": "precio"}}
    d["nodos"].append({"id": "obj_compra", "tipo": "salida.objetivo_fijo",
                       "entradas": {"orden": "compra"}, "params": params})  # fmt: skip
    for n in d["nodos"]:  # la serie sintética ronda 100: un stop de 15 no saltaría nunca
        if n["tipo"] == "salida.stop_fijo":
            n["params"]["distancia"]["valor"] = 1.0
    return d  # type: ignore[no-any-return]


def test_la_sesion_manual_da_lo_mismo_que_el_backtest(tmp_path: Path) -> None:
    """Las operaciones de un backtest, metidas a mano en el replay, dan las mismas operaciones y
    las mismas métricas: el replay no tiene otra simulación."""
    alm = _almacen(tmp_path)
    with Registro(tmp_path / "forja.sqlite") as reg:
        m, _ = mercado_replay(alm, reg, "XAUUSD", "H1", INICIO, FIN)
        g = cargar(_grafo_con_objetivo())
        bt = ejecutar(g, m)
        ops = bt.operaciones.to_pylist()
        assert len(ops) > 10 and {"stop", "objetivo"} <= {x["motivo"] for x in ops}
        ordenes = []
        for x in ops:
            j = int(np.searchsorted(m.i0, x["k_entrada"], side="right")) - 2  # la que decide
            ordenes.append(OrdenManual(
                ts=int(m.barra.ts[j]), accion="compra" if x["direccion"] > 0 else "venta",
                lotes=x["lotes"], stop=1.0, objetivo=1.5 if x["orden"] == "compra" else None,
            ))  # fmt: skip
        s = simular(alm, reg, "XAUUSD", "H1", INICIO, FIN, ordenes)
    manual = s.resultado.operaciones.to_pylist()
    assert len(manual) == len(ops)
    for a, b in zip(ops, manual, strict=True):
        assert {k: v for k, v in a.items() if k != "orden"} == {
            k: v for k, v in b.items() if k != "orden"
        }
    np.testing.assert_array_equal(bt.equity, s.resultado.equity)
    esperadas = calcular(
        bt.operaciones, bt.equity, bt.equity_ts, capital=10_000.0, clase=m.ficha.clase,
        calendario=m.calendario, ts_base=m.base.ts,
    )  # fmt: skip
    assert resumen(esperadas) == resumen(s.metricas)


def test_cerrar_sale_en_la_apertura_siguiente(tmp_path: Path) -> None:
    alm = _almacen(tmp_path)
    with Registro(tmp_path / "forja.sqlite") as reg:
        m, _ = mercado_replay(alm, reg, "XAUUSD", "H1", INICIO, FIN)
        ts = m.barra.ts
        ordenes = [OrdenManual(int(ts[100]), "compra", 0.02), OrdenManual(int(ts[100]), "venta"),
                   OrdenManual(int(ts[110]), "cerrar")]  # fmt: skip
        s = simular(alm, reg, "XAUUSD", "H1", INICIO, FIN, ordenes)
    ops = s.resultado.operaciones.to_pylist()
    assert len(ops) == 2 and {x["motivo"] for x in ops} == {"senal_contraria"}
    assert all(x["k_entrada"] == m.i0[101] and x["k_salida"] == m.i0[111] for x in ops)
    assert sorted(x["lotes"] for x in ops) == [0.01, 0.02]
    # La compra entra al ask de la apertura y sale al bid (más el slippage): costes activos.
    compra = next(x for x in ops if x["direccion"] > 0)
    assert compra["precio_entrada"] > m.base.o[m.i0[101]]


def test_lo_abierto_al_llegar_a_la_barra_actual_sale_por_fin_de_datos(tmp_path: Path) -> None:
    alm = _almacen(tmp_path)
    with Registro(tmp_path / "forja.sqlite") as reg:
        m, _ = mercado_replay(alm, reg, "XAUUSD", "H1", INICIO, FIN)
        ts = m.barra.ts
        s = simular(alm, reg, "XAUUSD", "H1", int(ts[50]), int(ts[80]),
                    [OrdenManual(int(ts[60]), "compra")])  # fmt: skip
    [op] = s.resultado.operaciones.to_pylist()
    assert op["motivo"] == "fin_datos" and s.hasta == int(ts[80])
    assert s.resultado.equity_ts[0] == ts[50] and s.resultado.equity_ts[-1] == ts[80]


def test_el_replay_nunca_ve_el_holdout(tmp_path: Path) -> None:
    alm = _almacen(tmp_path)
    with Registro(tmp_path / "forja.sqlite") as reg:
        m, corte = mercado_replay(alm, reg, "XAUUSD", "H1", INICIO, FIN)
        assert int(m.base.ts[-1]) + 3600 * 10**9 <= corte
        v = velas(alm, reg, "XAUUSD", "H1", int(m.barra.ts[-30]), barras=500)
        assert len(v["t"]) == 30 and v["fin_de_datos"] and max(v["t"]) * 10**9 < corte
        with pytest.raises(ErrorBacktest, match="holdout"):
            mercado_replay(alm, reg, "XAUUSD", "H1", corte, FIN)
        with pytest.raises(ErrorBacktest, match="holdout"):
            velas(alm, reg, "XAUUSD", "H1", corte)


def test_las_lineas_del_grafo_llegan_calientes(tmp_path: Path) -> None:
    alm = _almacen(tmp_path)
    g = cargar(json.loads((REF / "01_cruce_ema.json").read_text(encoding="utf-8")))
    with Registro(tmp_path / "forja.sqlite") as reg:
        m, _ = mercado_replay(alm, reg, "XAUUSD", "H1", INICIO, FIN)
        v = velas(alm, reg, "XAUUSD", "H1", int(m.barra.ts[200]), barras=100, grafo=g)
    lineas = {x["id"]: x for x in v["lineas"]}
    assert set(lineas) == {"rapida.valor", "lenta.valor"}
    for x in lineas.values():
        assert x["precio"] and len(x["valores"]) == 100 and None not in x["valores"]


def test_ordenes_no_validas(tmp_path: Path) -> None:
    alm = _almacen(tmp_path)
    with Registro(tmp_path / "forja.sqlite") as reg:
        m, _ = mercado_replay(alm, reg, "XAUUSD", "H1", INICIO, FIN)
    ts = int(m.barra.ts[10])
    with pytest.raises(ErrorReplay, match="lote"):
        plan_manual(m, [OrdenManual(ts, "compra", lotes=0)])
    with pytest.raises(ErrorReplay, match="stop"):
        plan_manual(m, [OrdenManual(ts, "compra", stop=-1.0)])
    with pytest.raises(ErrorReplay, match="anterior"):
        plan_manual(m, [OrdenManual(int(m.barra.ts[0]) - 1, "compra")])
    assert plan_manual(m, []).senal.shape == (1, m.barra.n)


def test_las_sesiones_se_guardan(tmp_path: Path) -> None:
    sid = guardar_sesion(tmp_path, {"nombre": "oro", "simbolo": "XAUUSD", "tf": "H1",
                                    "ordenes": [{"ts": 1, "accion": "compra"}]})  # fmt: skip
    assert leer_sesion(tmp_path, sid)["nombre"] == "oro"  # type: ignore[index]
    assert guardar_sesion(tmp_path, {"nombre": "oro 2"}, sid) == sid
    [x] = listar_sesiones(tmp_path)
    assert x["nombre"] == "oro 2" and x["ordenes"] == 0
    assert leer_sesion(tmp_path, "../forja") is None
    with pytest.raises(ErrorBacktest):
        guardar_sesion(tmp_path, {}, "../x")


def test_las_ordenes_de_despues_no_entran(tmp_path: Path) -> None:
    """Revisión del cierre de la 7a: rebobinado el replay, una orden puesta más adelante no se
    pliega sobre la barra actual."""
    alm = _almacen(tmp_path)
    with Registro(tmp_path / "forja.sqlite") as reg:
        m, _ = mercado_replay(alm, reg, "XAUUSD", "H1", INICIO, FIN)
        ts = m.barra.ts
        s = simular(
            alm,
            reg,
            "XAUUSD",
            "H1",
            int(ts[0]),
            int(ts[50]),
            [OrdenManual(int(ts[49]), "compra"), OrdenManual(int(ts[80]), "venta")],
        )
    [op] = s.resultado.operaciones.to_pylist()
    assert op["direccion"] == 1 and op["motivo"] == "fin_datos"
    assert plan_manual(m, [OrdenManual(int(ts[-1]) + 1, "compra")]).senal.sum() == 0


def test_los_datos_leidos_una_vez_dan_lo_mismo(tmp_path: Path) -> None:
    from core.flujos.replay import datos_replay

    alm = _almacen(tmp_path)
    with Registro(tmp_path / "forja.sqlite") as reg:
        m, corte = mercado_replay(alm, reg, "XAUUSD", "H1", INICIO, FIN)
        d = datos_replay(alm, reg, "XAUUSD")
        orden = [OrdenManual(int(m.barra.ts[10]), "compra", stop=1.0)]
        a = simular(alm, reg, "XAUUSD", "H1", INICIO, int(m.barra.ts[200]), orden)
        b = simular(alm, reg, "XAUUSD", "H1", INICIO, int(m.barra.ts[200]), orden, datos=d)
    assert d.corte == corte and int(d.tabla.column("ts").to_numpy()[-1]) < corte
    assert a.resultado.operaciones.equals(b.resultado.operaciones)


def test_la_proyeccion_de_pattern_scalp_llega_a_la_pantalla(tmp_path: Path) -> None:
    """Fase 8, §5: con un Pattern Scalp en el grafo, las velas traen su camino medio; sin él,
    nada."""
    from core.graph.migrar import cargar_fichero

    alm = _almacen(tmp_path)
    g = cargar_fichero(REF / "45_pattern_scalp.json")
    with Registro(tmp_path / "forja.sqlite") as reg:
        m, _ = mercado_replay(alm, reg, "XAUUSD", "H1", INICIO, FIN)
        v = velas(alm, reg, "XAUUSD", "H1", int(m.barra.ts[1000]), barras=200, grafo=g)
        sin = velas(alm, reg, "XAUUSD", "H1", int(m.barra.ts[1000]), barras=200)
    p = v["proyeccion"]
    assert p["nodo"] == "ps" and p["horizonte"] == 5 and len(p["camino"]) == 200
    assert all(c is not None and len(c) == 5 for c in p["camino"])
    assert sin["proyeccion"] is None
