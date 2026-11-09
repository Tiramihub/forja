"""Guardian en el motor (plan de la fase 5, §2): pausas por pérdidas seguidas y por drawdown del
balance. Escenarios calculados a mano sobre barras M15."""

from datetime import datetime
from typing import Any

import numpy as np
import pyarrow as pa
import pytest

from core.engine.mercado import construir
from core.engine.motor import ejecutar
from tests.unit.test_motor import M15, SIN_SLIP, SPREAD, T0, barras, correr, ficha, grafo, stop

# Un ciclo de 4 barras: plana, cruce de 100,5 (señal al cierre), entrada en la apertura siguiente
# a 101 + 0,10 de spread y caída que salta el stop de 0,5 (pérdida), y otra plana.
CICLO = [
    (100.0, 100.2, 99.8, 100.0),
    (100.0, 101.0, 99.9, 101.0),
    (101.0, 101.1, 99.0, 99.5),
    (99.5, 100.2, 99.4, 100.0),
]


def pausa_perdidas(perdidas: int, barras: int) -> dict[str, Any]:
    return {
        "id": "guardian",
        "tipo": "guardian.pausa_perdidas",
        "entradas": {"orden": "entrada"},
        "params": {"perdidas": {"valor": perdidas}, "barras": {"valor": barras}},
    }


def pausa_dd(diario: float, total: float, barras: int = 24) -> dict[str, Any]:
    return {
        "id": "guardian",
        "tipo": "guardian.pausa_drawdown",
        "entradas": {"orden": "entrada"},
        "params": {
            "dd_diario_pct": {"valor": diario},
            "dd_total_pct": {"valor": total},
            "barras": {"valor": barras},
        },
    }


def lotes(n: float) -> dict[str, Any]:
    return {
        "id": "riesgo",
        "tipo": "riesgo.lote_fijo",
        "entradas": {"orden": "entrada"},
        "params": {"lotes": {"valor": n}},
    }


def pausas(r: Any) -> list[int]:
    """La barra (desde 0) de cada entrada que el Guardian no deja hacer."""
    return [
        int((datetime.fromisoformat(e["ts"]).timestamp() * 10**9 - T0) // M15)
        for e in r.eventos.to_pylist()
        if e["evento"] == "pausa_del_guardian"
    ]


def test_sin_guardian_pierde_en_cada_ciclo() -> None:
    r = correr(CICLO * 12, grafo([stop(0.5)]))
    ops = r.operaciones.to_pylist()
    assert len(ops) == 12 and all(o["neto"] < 0 for o in ops)
    assert pausas(r) == []


def test_pausa_tras_tres_perdidas_seguidas() -> None:
    """Las pérdidas 3 y 6 cierran en las barras 10 y 30: sin entradas en las 8 barras siguientes
    (las señales de las barras 13 y 17, y las de 33 y 37). Quedan 3 + 3 + 2 operaciones."""
    r = correr(CICLO * 12, grafo([stop(0.5), pausa_perdidas(3, 8)]))
    ops = r.operaciones.to_pylist()
    assert len(ops) == 8
    # El evento va en la barra base en que se habría entrado: la siguiente a la señal.
    assert pausas(r) == [14, 18, 34, 38]


def test_pausa_por_drawdown_diario() -> None:
    """400 lotes pierden 200 por ciclo (de 101,1 al ask a 100,6 al bid: el 2 % de 10.000): tras
    la tercera, el balance ha caído un 6 % en el día, más del 5 %, y ese día ya no abre nada. Las
    8 barras de los ciclos caen en el mismo día del bróker."""
    r = correr(CICLO * 8, grafo([stop(0.5), pausa_dd(5.0, 0.0)], riesgo=lotes(400.0)))
    assert len(r.operaciones.to_pylist()) == 3
    assert pausas(r) == [14, 18, 22, 26, 30]


def test_pausa_por_drawdown_total_dura_sus_barras() -> None:
    """Un 4 % desde el máximo y 6 barras de pausa. La segunda pérdida (4 %) cierra en la barra 6:
    la señal de la 9 no entra; la de la 13 sí (ya pasaron las 6), pierde y vuelve a pausar."""
    r = correr(CICLO * 6, grafo([stop(0.5), pausa_dd(0.0, 4.0, 6)], riesgo=lotes(400.0)))
    assert pausas(r) == [10, 18]
    assert len(r.operaciones.to_pylist()) == 4


def test_una_ganancia_corta_la_racha() -> None:
    gana = [
        (100.0, 100.2, 99.8, 100.0),
        (100.0, 101.0, 99.9, 101.0),
        (101.0, 103.0, 100.9, 102.5),
        (102.5, 102.6, 99.4, 100.0),
    ]
    g = grafo(
        [stop(0.5), pausa_perdidas(3, 8), {
            "id": "objetivo", "tipo": "salida.objetivo_fijo", "entradas": {"orden": "entrada"},
            "params": {"distancia": {"valor": 1.0}, "unidad": {"valor": "precio"}}}],
    )  # fmt: skip
    r = correr(CICLO * 2 + gana + CICLO * 2, g)
    assert pausas(r) == []  # 2 pérdidas, 1 ganancia, 2 pérdidas: nunca 3 seguidas
    assert len(r.operaciones.to_pylist()) == 5


def correr_con_spreads(filas: list[tuple[float, float, float, float]], g: Any,
                       anchos: dict[int, float]) -> Any:  # fmt: skip
    """Como `correr`, con otro spread (en precio) en algunas barras."""
    t = barras(filas)
    for col, bid in (("ask_open", "open"), ("ask_high", "high"), ("ask_low", "low"),
                     ("ask_close", "close")):  # fmt: skip
        v = t.column(bid).to_pylist()
        nuevo = [x + anchos.get(i, SPREAD) for i, x in enumerate(v)]
        t = t.set_column(t.schema.get_field_index(col), col, pa.array(nuevo))
    return ejecutar(g, construir(t, "M15", "M15", ficha()), SIN_SLIP)


def pausa_spread(multiplo: float, barras_media: int, max_puntos: float) -> dict[str, Any]:
    return {
        "id": "guardian",
        "tipo": "guardian.pausa_spread",
        "entradas": {"orden": "entrada"},
        "params": {
            "multiplo": {"valor": multiplo},
            "barras": {"valor": barras_media},
            "max_puntos": {"valor": max_puntos},
        },
    }


def test_pausa_por_spread_anomalo() -> None:
    """Spread de 10 puntos (0,10 con punto de 0,01). En la barra 10, la entrada del tercer ciclo,
    sube a 50: más de 3 veces la media de las 4 barras anteriores. Esa entrada no se hace."""
    r = correr_con_spreads(CICLO * 6, grafo([stop(0.5), pausa_spread(3.0, 4, 0.0)]), {10: 0.50})
    assert pausas(r) == [10]
    assert len(r.operaciones.to_pylist()) == 5


def test_pausa_por_spread_maximo() -> None:
    r = correr_con_spreads(CICLO * 6, grafo([stop(0.5), pausa_spread(0.0, 4, 30.0)]), {10: 0.31})
    assert pausas(r) == [10]
    r = correr_con_spreads(CICLO * 6, grafo([stop(0.5), pausa_spread(0.0, 4, 30.0)]), {10: 0.30})
    assert pausas(r) == []


def test_pausa_por_regimen_es_el_filtro_anotado() -> None:
    """La pausa por régimen deja las mismas operaciones que el filtro.regimen en la señal, pero
    lo que no abre queda como pausa del Guardian. Sin régimen aún (calentamiento), no abre."""
    rng = np.random.default_rng(7)
    t = np.arange(1600)
    precio = 100.5 + 2.0 * np.sin(t / 25.0) * (1 + (t // 300) % 2) + rng.normal(0.0, 0.2, 1600)
    ruido = rng.normal(0, 0.1, 1600)
    filas = [(p, p + 0.3, p - 0.3, p + d) for p, d in zip(precio, ruido, strict=True)]
    regimen = {"choque": {"valor": "excluir"}, "rango_volatil": {"valor": "excluir"}}
    pausa = {"id": "guardian", "tipo": "guardian.pausa_regimen",
             "entradas": {"orden": "entrada"}, "params": regimen}  # fmt: skip
    con_guardian = grafo([stop(0.5), pausa])
    filtro = [
        {"id": "reg", "tipo": "filtro.regimen", "params": regimen},
        {"id": "y", "tipo": "logica.y", "entradas": {"a": "cruce", "b": "reg.senal"}},
    ]
    orden = {"id": "entrada", "tipo": "orden.mercado", "entradas": {"senal": "y"},
             "params": {"direccion": {"valor": "largo"}}}  # fmt: skip
    con_filtro = grafo([stop(0.5)], orden=orden, extra=filtro)
    a, b = correr(filas, con_guardian), correr(filas, con_filtro)
    assert a.operaciones.to_pylist() == b.operaciones.to_pylist()
    assert len(a.operaciones.to_pylist()) > 3
    assert len(pausas(a)) >= 3 and pausas(b) == []
    assert min(pausas(a)) < 701  # en el calentamiento, pausa


def test_g13_un_nodo_de_cada_tipo_del_guardian_por_orden() -> None:
    """Revisión del cierre de la 5a: con dos pausas por pérdidas en una orden, el motor usaba la
    última y el EA la primera. El validador lo rechaza."""
    import pytest as _pytest

    from core.graph.migrar import GrafoInvalido

    otra = {**pausa_perdidas(5, 10), "id": "guardian2"}
    with _pytest.raises(GrafoInvalido) as e:
        grafo([stop(0.5), pausa_perdidas(3, 8), otra])
    assert any(x.codigo == "G13" for x in e.value.errores)
    grafo([stop(0.5), pausa_perdidas(3, 8), {**pausa_dd(3.0, 10.0), "id": "dd"}])  # otro tipo: vale


# --- guardián de anomalías (ADR-0018) ------------------------------------------------------------


def _q(**cambios: Any) -> dict[str, Any]:
    base = {"z_volatilidad": 0.0, "spread_multiplo": 0.0, "gap_atr": 0.0,
            "congelados": "ignorar", "barras": 10}  # fmt: skip
    return base | cambios


def _plano_con(n: int, cambios: dict[int, tuple[float, float, float, float]]) -> Any:
    from core.engine.compilar import anomalias  # noqa: F401  (comprueba que existe)

    # Rangos de 0,6 y 0,4 alternos: la desviación del rango no es 0.
    filas = [
        (100.0, 100.3, 99.7, 100.0) if k % 2 else (100.0, 100.2, 99.8, 100.0) for k in range(n)
    ]
    for k, v in cambios.items():
        filas[k] = v
    return construir(barras(filas), "M15", "M15", ficha())


def test_anomalias_volatilidad_gap_y_congelados() -> None:
    from core.engine.compilar import anomalias

    m = _plano_con(40, {20: (100.0, 103.0, 97.0, 100.0)})  # rango de 6 frente a 0,6
    assert np.flatnonzero(anomalias(m, _q(z_volatilidad=3.0))).tolist() == [20]
    m = _plano_con(40, {21: (102.0, 102.3, 101.7, 102.0), 22: (102.0, 102.3, 101.7, 102.0)})
    # Abre 2 por encima del cierre anterior con un ATR de ~0,6: la señal de la barra 20 no entra.
    assert 20 in np.flatnonzero(anomalias(m, _q(gap_atr=1.0))).tolist()
    m = _plano_con(40, {30: (100.0, 100.0, 100.0, 100.0)})
    assert np.flatnonzero(anomalias(m, _q(congelados="bloquear"))).tolist() == [30]
    assert not anomalias(m, _q()).any()


def test_anomalias_spread_y_pausa_en_el_motor() -> None:
    params = {k: {"valor": v} for k, v in _q(spread_multiplo=3.0, barras=5).items()}
    nodo = {"id": "anom", "tipo": "guardian.anomalias", "entradas": {"orden": "entrada"},
            "params": params}  # fmt: skip
    g = grafo([stop(0.5), nodo])
    r = correr_con_spreads(CICLO * 6, g, {10: 0.50})
    assert pausas(r) == [10]


def test_modo_recuperacion_reduce_el_riesgo_en_drawdown() -> None:
    """Riesgo del 2 % con stop de 0,5 (lotes = 200 / 0,5 · 1 = 400). Tras perder un 2 % y un 2 %,
    el balance está un 4 % por debajo del máximo, pasa del 3 %: el riesgo baja a la mitad."""
    riesgo = {"id": "riesgo", "tipo": "riesgo.modo_recuperacion", "entradas": {"orden": "entrada"},
              "params": {"riesgo_pct": {"valor": 2.0}, "dd_pct": {"valor": 3.0},
                         "factor": {"valor": 0.5}}}  # fmt: skip
    ops = correr(CICLO * 4, grafo([stop(0.5)], riesgo=riesgo)).operaciones.to_pylist()
    lotes = [round(o["lotes"]) for o in ops]
    assert lotes[0] > lotes[2] and lotes[2] == pytest.approx(lotes[1] / 2, rel=0.1)


def kelly(**params: float) -> dict[str, Any]:
    base = {"fraccion": 0.25, "inicial_pct": 2.0, "piso_pct": 0.5, "ventana": 100, "minimo": 5,
            "tope_pct": 3.0}  # fmt: skip
    base.update(params)
    return {"id": "riesgo", "tipo": "riesgo.kelly", "entradas": {"orden": "entrada"},
            "params": {k: {"valor": v} for k, v in base.items()}}  # fmt: skip


def test_kelly_pct_a_mano() -> None:
    """Acierto del 60 % con ganancia media 1,5 veces la pérdida media: f = 0,6 − 0,4 / 1,5 = 1/3;
    un cuarto de Kelly es el 8,33 %, que el tope deja en lo que diga."""
    from core.engine import nucleo as nu

    o_int = np.zeros((1, nu.N_INT), np.int64)
    o_real = np.zeros((1, nu.N_REAL))
    o_int[0, nu.I_K_VENTANA], o_int[0, nu.I_K_MINIMO] = 10, 5
    o_real[0, nu.R_R_VAL], o_real[0, nu.R_K_FRACCION], o_real[0, nu.R_K_PISO] = 1.0, 0.25, 0.1
    k = np.zeros((1, nu.K_MAX + 1))
    assert nu.kelly_pct(0, k, o_int, o_real, 5.0) == 1.0  # sin cierres: el inicial
    # 30 cierres antiguos que la ventana de 10 ya no ve, y los 10 últimos: 6 ganan 15, 4 pierden 10.
    netos = [-99.0] * 30 + [15.0, -10.0] * 4 + [15.0, 15.0]
    for v in netos:
        k[0, 1 + int(k[0, 0]) % nu.K_MAX] = v
        k[0, 0] += 1
    assert nu.kelly_pct(0, k, o_int, o_real, 20.0) == pytest.approx(25.0 / 3.0)
    assert nu.kelly_pct(0, k, o_int, o_real, 2.0) == 2.0
    # El anillo da la vuelta: con más de K_MAX cierres se miran los últimos.
    for v in [-99.0] * nu.K_MAX + netos[30:]:
        k[0, 1 + int(k[0, 0]) % nu.K_MAX] = v
        k[0, 0] += 1
    assert nu.kelly_pct(0, k, o_int, o_real, 20.0) == pytest.approx(25.0 / 3.0)


def test_kelly_baja_al_piso_tras_perder() -> None:
    """Riesgo inicial del 2 % (400 lotes con stop de 0,5) hasta 5 cierres; todos pierden, así que
    el Kelly es negativo y el riesgo pasa al piso del 0,5 %: la cuarta parte."""
    ops = correr(CICLO * 8, grafo([stop(0.5)], riesgo=kelly())).operaciones.to_pylist()
    lotes_ = [round(o["lotes"]) for o in ops]
    assert len(lotes_) == 8
    assert lotes_[0] == 400 and lotes_[5] == pytest.approx(lotes_[4] / 4, rel=0.1)


def test_kelly_regimen_tope_por_estado() -> None:
    from core.engine.compilar import topes_kelly
    from core.engine.motor import regimen_de_barras
    from core.regime.clasificador import ESTADOS
    from tests.lookahead.test_lookahead_nodos import _mercado

    m = _mercado("M15")
    q = {f"tope_{e}": float(i + 1) for i, e in enumerate(ESTADOS)}
    topes = topes_kelly(m, "riesgo.kelly_regimen", q)
    estado = regimen_de_barras(m)
    assert (topes[estado < 0] == 1.0).all()
    assert (topes[estado >= 0] == estado[estado >= 0] + 1.0).all()
    assert (estado >= 0).any()
