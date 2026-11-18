"""El generador de la campaña spot en H1 (fase 17, plan §2, paso 5): un caso conocido por familia
(series sintéticas donde se sabe a mano en qué barra entra y por qué sale), una prueba de lookahead
por familia, el recuento y el determinismo, el corto como simétrico del largo, el riesgo por stop y
que no hay cobertura.

Las barras son H1 desde el domingo 2024-01-07 22:00 UTC (semanas de 120 barras, sin fin de semana), sin costes de comisión ni swap y con un
spread de 0,10. Cada barra abre donde cerró la anterior, con mechas de 0,1 por arriba y por abajo.
"""

# ruff: noqa: E501
import copy
from typing import Any

import numpy as np
import pyarrow as pa
import pytest

from core.banco import generador_spot as gs
from core.banco.generador_spot import (
    ACTIVOS,
    ENTRADAS,
    FAMILIAS,
    GRAFOS_POR_ACTIVO,
    GRAFOS_POR_ACTIVO_DEL_PLAN,
    LADOS,
    PIEZAS_QUE_FALTAN,
    SALIDAS,
    Entrada,
    generar,
    generar_todos,
    montar,
)
from core.engine.compilar import compilar
from core.engine.mercado import construir
from core.engine.motor import Config, ejecutar
from core.indicators.volatilidad import atr as atr_mt5
from tests.unit.test_motor import SIN_SLIP, T0, ficha

H1 = 3600 * 10**9
SPREAD = 0.10
MECHA = 0.1
FICHA = ficha()
EXACTOS = Config(slippage_valor=0.0, lotes="exactos")


def _ts(i: int) -> int:
    """Semanas de 120 barras (del domingo 22:00 UTC al viernes 21:00): sin fines de semana, que el
    calendario del bróker descarta."""
    return T0 - 2 * H1 + (i // 120) * 7 * 24 * H1 + (i % 120) * H1


def tabla(cierres: list[float], spread: float = SPREAD) -> pa.Table:
    """Cada barra abre en el cierre anterior (la primera, en su cierre); mecha de 0,1."""
    c = np.asarray(cierres, float)
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) + MECHA
    lo = np.minimum(o, c) - MECHA
    return pa.table(
        {
            "ts": [_ts(i) for i in range(len(c))],
            "open": o,
            "high": h,
            "low": lo,
            "close": c,
            "ask_open": o + spread,
            "ask_high": h + spread,
            "ask_low": lo + spread,
            "ask_close": c + spread,
            "tick_volume": np.ones(len(c)),
        }
    )


def mercado(cierres: list[float]) -> Any:
    m = construir(tabla(cierres), "H1", "H1", FICHA)
    assert m.barra.n == len(cierres)  # no se pierde ninguna barra
    return m


def correr(cierres: list[float], g: Any, config: Config = SIN_SLIP) -> Any:
    return ejecutar(g.grafo, mercado(cierres), config)


def atr_en(cierres: list[float], k: int) -> float:
    """El ATR(14) de la barra k, calculado aparte con el indicador (fórmula de MT5)."""
    t = tabla(cierres).to_pydict()
    return float(atr_mt5(np.array(t["high"]), np.array(t["low"]), np.array(t["close"]), 14)[k])


def entrada(familia: str, variante: str) -> Entrada:
    (e,) = [x for x in ENTRADAS if x.familia == familia and x.variante == variante]
    return e


# --- los casos conocidos: la serie hasta la barra de la señal (la barra `s`, al cierre) ------------


def _cruce_ema(rapida: int, lenta: int) -> tuple[list[float], int]:
    """Cae 0,001 por barra (la rápida va por debajo de la lenta) y en la barra `s` sube 5: la
    rápida cruza por encima de la lenta justo ahí."""
    s = lenta + 50
    caida = [100.0 - 0.001 * i for i in range(s)]
    return [*caida, caida[-1] + 5.0], s


def _canal(n: int) -> tuple[list[float], int]:
    """Plano en 100 (máximo de las barras: 100,1) y, en la barra `s`, el cierre sube a 101."""
    s = 2 * n + 10
    return [*([100.0] * s), 101.0], s


def _momento(n: int) -> tuple[list[float], int]:
    """Cae 0,01 por barra (el ROC es negativo) y en la barra `s` sube 5: el ROC pasa de negativo
    a positivo justo ahí."""
    s = n + 100
    caida = [100.0 - 0.01 * i for i in range(s)]
    return [*caida, caida[-1] + 5.0], s


def _bollinger() -> tuple[list[float], int]:
    """Alterna 100,0 y 100,2 (las bandas de 2 y 2,5 desviaciones no se tocan); la barra `s - 1`
    cierra en 98 (fuera por abajo, con z = 4,2) y la `s` vuelve a 100,1."""
    base = [100.0 + 0.2 * (i % 2) for i in range(40)]
    return [*base, 98.0, 100.1], 41


def _rsi() -> tuple[list[float], int]:
    """Sube 0,02 por barra (cierre sobre la SMA(200)), cae 0,5 dos barras (RSI(2) a 1,3 y RSI(14)
    a 20) y la barra `s` sube 0,5: los dos cruzan su umbral hacia arriba y el cierre sigue sobre
    la SMA(200)."""
    sube = [100.0 + 0.02 * i for i in range(260)]
    return [*sube, sube[-1] - 0.5, sube[-1] - 1.0, sube[-1] - 0.5], 262


def _barra_grande() -> tuple[list[float], int]:
    """Plano en 100 (ATR cercano a 0,2) y una barra de 100 a 98: rango de 2,2 (más de 2,5 ATR) y
    cierre a la baja."""
    return [*([100.0] * 60), 98.0], 60


def _rango_asiatico(ruptura: int = 57) -> tuple[list[float], int]:
    """Plano en 100. La barra `i` abre en la hora `i % 24` del bróker (la serie arranca a las
    00:00 del bróker). En el tercer día el rango de 02:00 a 09:00 (barras 50 a 56) tiene su máximo
    en 100,5 (barra 52); la barra de las 09:00 (la 57) cierra en 100,6, por encima."""
    c = [100.0] * ruptura
    c[52] = 100.4
    return [*c, 100.6], ruptura


CASOS: dict[tuple[str, str], tuple[list[float], int]] = {
    ("cruce_ema", "10-50"): _cruce_ema(10, 50),
    ("cruce_ema", "20-100"): _cruce_ema(20, 100),
    ("cruce_ema", "50-200"): _cruce_ema(50, 200),
    ("canal", "N20"): _canal(20),
    ("canal", "N55"): _canal(55),
    ("momento", "N24"): _momento(24),
    ("momento", "N120"): _momento(120),
    ("bollinger", "k2.0"): _bollinger(),
    ("bollinger", "k2.5"): _bollinger(),
    ("rsi", "rsi2-10"): _rsi(),
    ("rsi", "rsi14-30"): _rsi(),
    ("barra_grande", "2.5atr"): _barra_grande(),
    ("rango_asiatico", "02-09_09-12"): _rango_asiatico(),
}
IDS = [f"{f}-{v}" for f, v in CASOS]


def _espejo(cierres: list[float], centro: float = 100.0) -> list[float]:
    return [2 * centro - x for x in cierres]


def _cola(cierres: list[float], s: int, tipo: str) -> list[float]:
    """Lo que ocurre tras la señal, medido en ATR de la barra de la señal (`a`): `sube` (la
    segunda barra toca el objetivo de 3 ATR sin tocar el stop), `baja` (la segunda barra toca el
    stop de 2 ATR) o `lateral` (30 barras planas)."""
    a = atr_en(cierres[: s + 1], s)
    p = cierres[s]
    if tipo == "sube":
        return [p + 1.0 * a, p + 3.5 * a]
    if tipo == "baja":
        return [p - 0.5 * a, p - 2.5 * a]
    return [p] * 30


def _grafo(familia: str, variante: str, lado: str, salida: str) -> Any:
    return montar(entrada(familia, variante), lado, salida, "EURUSD")  # type: ignore[arg-type]


def _casos() -> list[Any]:
    return [pytest.param(f, v, id=f"{f}-{v}") for f, v in CASOS]


# --- el caso conocido de cada familia ----------------------------------------------------------


@pytest.mark.parametrize(("familia", "variante"), _casos())
def test_caso_conocido_largo_entra_en_la_apertura_siguiente_y_sale_en_el_objetivo(
    familia: str, variante: str
) -> None:
    cierres, s = CASOS[(familia, variante)]
    a = atr_en(cierres, s)
    serie = [*cierres, *_cola(cierres, s, "sube")]
    ops = correr(serie, _grafo(familia, variante, "largo", "stop_objetivo")).operaciones.to_pylist()
    op = ops[0]
    assert op["k_entrada"] == s + 1  # señal al cierre de s, ejecución en la apertura de s + 1
    assert op["direccion"] == 1
    assert op["precio_entrada"] == pytest.approx(cierres[s] + SPREAD)  # al ask de la apertura
    assert op["motivo"] == "objetivo"
    assert op["k_salida"] == s + 2
    assert op["precio_salida"] == pytest.approx(op["precio_entrada"] + 3 * a)  # 3 ATR
    assert op["bruto"] > 0


@pytest.mark.parametrize(("familia", "variante"), _casos())
def test_caso_conocido_largo_sale_en_el_stop(familia: str, variante: str) -> None:
    cierres, s = CASOS[(familia, variante)]
    a = atr_en(cierres, s)
    serie = [*cierres, *_cola(cierres, s, "baja")]
    op = correr(serie, _grafo(familia, variante, "largo", "stop_objetivo")).operaciones.to_pylist()[
        0
    ]
    assert op["k_entrada"] == s + 1
    assert op["motivo"] == "stop"
    assert op["k_salida"] == s + 2
    assert op["precio_salida"] == pytest.approx(op["precio_entrada"] - 2 * a)  # 2 ATR
    assert op["bruto"] < 0


@pytest.mark.parametrize(("familia", "variante"), _casos())
def test_caso_conocido_largo_sale_por_tiempo_a_las_24_barras(familia: str, variante: str) -> None:
    cierres, s = CASOS[(familia, variante)]
    serie = [*cierres, *_cola(cierres, s, "lateral")]
    op = correr(serie, _grafo(familia, variante, "largo", "tiempo")).operaciones.to_pylist()[0]
    assert op["k_entrada"] == s + 1
    assert op["motivo"] == "tiempo"
    assert op["k_salida"] == s + 1 + 24


@pytest.mark.parametrize(("familia", "variante"), _casos())
def test_el_corto_entra_en_la_misma_barra_con_la_serie_reflejada(
    familia: str, variante: str
) -> None:
    """El corto es el simétrico: con la serie reflejada entra en la misma barra, al bid de la
    apertura siguiente, y sale en el objetivo en la misma barra que el largo."""
    cierres, s = CASOS[(familia, variante)]
    a = atr_en(cierres, s)
    serie = [*cierres, *_cola(cierres, s, "sube")]
    op = correr(
        _espejo(serie), _grafo(familia, variante, "corto", "stop_objetivo")
    ).operaciones.to_pylist()[0]
    assert op["k_entrada"] == s + 1
    assert op["direccion"] == -1
    assert op["precio_entrada"] == pytest.approx(_espejo([cierres[s]])[0])  # al bid
    assert op["motivo"] == "objetivo"
    assert op["k_salida"] == s + 2
    assert op["precio_salida"] == pytest.approx(op["precio_entrada"] - 3 * a)  # 3 ATR a favor
    assert op["bruto"] > 0


# --- el lookahead: cambiar lo posterior a la barra t no cambia lo decidido en t ---------------------


def _perturbar(t: pa.Table, desde: int) -> pa.Table:
    """Los mismos ts, con precios distintos desde la barra `desde` (inclusive)."""
    d = {k: np.array(v, float) for k, v in t.to_pydict().items() if k != "ts"}
    rng = np.random.default_rng(7)
    n = len(d["close"]) - desde
    ruido = rng.normal(0.0, 3.0, n)
    for k in ("open", "high", "low", "close", "ask_open", "ask_high", "ask_low", "ask_close"):
        d[k][desde:] = d[k][desde:] + ruido
    d["high"][desde:] += 5.0
    d["ask_high"][desde:] += 5.0
    d["low"][desde:] -= 5.0
    d["ask_low"][desde:] -= 5.0
    return pa.table({"ts": t.column("ts"), **{k: v for k, v in d.items()}})


@pytest.mark.parametrize("lado", LADOS)
@pytest.mark.parametrize(("familia", "variante"), _casos())
def test_lookahead_los_datos_posteriores_no_cambian_la_senal_ni_el_stop(
    familia: str, variante: str, lado: str
) -> None:
    cierres, s = CASOS[(familia, variante)]
    serie = [*cierres, *_cola(cierres, s, "sube"), *([cierres[s]] * 20)]
    if lado == "corto":
        serie = _espejo(serie)
    g = _grafo(familia, variante, lado, "stop_objetivo")
    t = tabla(serie)
    completo = compilar(g.grafo, construir(t, "H1", "H1", FICHA))
    # Cambiar todo lo que viene después de la barra de la señal (la barra s + 1 en adelante).
    cambiado = compilar(g.grafo, construir(_perturbar(t, s + 1), "H1", "H1", FICHA))
    # Y quitarlo: la serie solo hasta la barra de la señal.
    corto = compilar(g.grafo, construir(t.slice(0, s + 1), "H1", "H1", FICHA))
    for otro in (cambiado, corto):
        np.testing.assert_array_equal(completo.senal[:, : s + 1], otro.senal[:, : s + 1])
        np.testing.assert_array_equal(completo.s_val[:, : s + 1], otro.s_val[:, : s + 1])
        np.testing.assert_array_equal(completo.t_val[:, : s + 1], otro.t_val[:, : s + 1])
    assert completo.senal[0, s]  # y la señal estaba ahí
    assert not completo.senal[0, :s].any()  # y no antes


@pytest.mark.parametrize(("familia", "variante"), _casos())
def test_lookahead_la_entrada_usa_la_apertura_de_la_barra_siguiente(
    familia: str, variante: str
) -> None:
    """Cambiar el cierre, el máximo y el mínimo de la barra siguiente a la señal (pero no su
    apertura) no cambia el precio de entrada: se entra en su apertura, no en su cierre."""
    cierres, s = CASOS[(familia, variante)]
    serie = [*cierres, *_cola(cierres, s, "lateral")]
    t = tabla(serie)
    g = _grafo(familia, variante, "largo", "tiempo")
    antes = ejecutar(g.grafo, construir(t, "H1", "H1", FICHA), SIN_SLIP).operaciones.to_pylist()[0]
    d = {k: np.array(v, float) for k, v in t.to_pydict().items() if k != "ts"}
    for k in ("high", "ask_high"):
        d[k][s + 1] += 0.3
    for k in ("low", "ask_low"):
        d[k][s + 1] -= 0.3
    d["close"][s + 1] += 0.2
    d["ask_close"][s + 1] += 0.2
    despues = ejecutar(
        g.grafo,
        construir(pa.table({"ts": t.column("ts"), **d}), "H1", "H1", FICHA),
        SIN_SLIP,
    ).operaciones.to_pylist()[0]
    assert antes["k_entrada"] == despues["k_entrada"] == s + 1
    assert antes["precio_entrada"] == despues["precio_entrada"]


# --- el recuento, el determinismo y la simetría --------------------------------------------------


def test_el_plan_pide_52_por_activo_y_el_generador_los_monta() -> None:
    """13 entradas × 2 lados × 2 salidas = 52, y 416 con los ocho activos."""
    assert GRAFOS_POR_ACTIVO_DEL_PLAN == 52
    assert len(ENTRADAS) + len(PIEZAS_QUE_FALTAN) == gs.ENTRADAS_DEL_PLAN == 13
    assert PIEZAS_QUE_FALTAN == {}
    assert len(FAMILIAS) == 7
    assert GRAFOS_POR_ACTIVO == len(ENTRADAS) * len(LADOS) * len(SALIDAS) == 52


def test_cada_activo_tiene_sus_grafos_distintos_y_validados() -> None:
    g = generar("EURUSD")
    assert len(g) == GRAFOS_POR_ACTIVO
    assert len({x.hash for x in g}) == len(g)  # ninguno repetido
    assert len({x.clave for x in g}) == len(g)
    assert {(x.entrada.familia, x.entrada.variante) for x in g} == {
        (e.familia, e.variante) for e in ENTRADAS
    }
    assert {x.lado for x in g} == set(LADOS) and {x.salida for x in g} == set(SALIDAS)
    for x in g:
        assert x.grafo.timeframe == "H1"
        assert x.grafo.simbolo_por_defecto == "EURUSD"


def test_los_ocho_activos() -> None:
    assert ACTIVOS == (
        "EURUSD",
        "GBPUSD",
        "USDJPY",
        "USDCHF",
        "USDCAD",
        "AUDUSD",
        "NZDUSD",
        "XAUUSD",
    )
    todos = generar_todos()
    assert len(todos) == 8 * GRAFOS_POR_ACTIVO
    assert len({x.hash for x in todos}) == len(todos)  # el símbolo distingue las combinaciones


def test_el_generador_es_determinista() -> None:
    a = generar("GBPUSD")
    b = generar("GBPUSD")
    assert [x.hash for x in a] == [x.hash for x in b]
    assert [x.datos for x in a] == [x.datos for x in b]
    assert all(x.datos["id"].startswith("spot-") and len(x.datos["id"]) == 21 for x in a)
    assert len({x.datos["id"] for x in a}) == len(a)


@pytest.mark.parametrize("salida", SALIDAS)
@pytest.mark.parametrize(("familia", "variante"), _casos())
def test_el_corto_es_el_simetrico_del_largo(familia: str, variante: str, salida: str) -> None:
    """El grafo corto es el largo con cada pieza reflejada: cruce hacia abajo, comparador
    contrario, mínimo por máximo, banda superior por inferior, umbral de RSI reflejado y la
    dirección. Nada más cambia."""
    largo = _grafo(familia, variante, "largo", salida).datos
    corto = _grafo(familia, variante, "corto", salida).datos
    cambio = {
        "logica.cruza_abajo": "logica.cruza_arriba", "logica.cruza_arriba": "logica.cruza_abajo",
        "nivel.minimo_n": "nivel.maximo_n", "nivel.maximo_n": "nivel.minimo_n",
        "corto": "largo", "largo": "corto",
        "rango1.maximo": "rango1.minimo", "rango1.minimo": "rango1.maximo",
        "bollinger1.superior": "bollinger1.inferior", "bollinger1.inferior": "bollinger1.superior",
    }  # fmt: skip

    def reflejar(n: dict[str, Any]) -> dict[str, Any]:
        n = copy.deepcopy(n)
        n["tipo"] = cambio.get(n["tipo"], n["tipo"])
        if "entradas" in n:
            n["entradas"] = {k: cambio.get(v, v) for k, v in n["entradas"].items()}
        for k, p in n["params"].items():
            if p["valor"] in cambio:
                p["valor"] = cambio[p["valor"]]
            if n["tipo"] == "matematica.constante" and p["valor"] in (10.0, 30.0):
                p["valor"] = 100.0 - p["valor"]  # los umbrales de RSI se reflejan
            # El comparador solo se refleja donde se compara el cierre (con la media o la
            # apertura); el rango contra 2,5 ATR es el mismo en los dos lados.
            if k == "operador" and n["entradas"]["a"] == "precio.close":
                p["valor"] = {">": "<", "<": ">"}[p["valor"]]
        return n

    def esencia(d: dict[str, Any]) -> list[Any]:
        return sorted(d["nodos"], key=lambda n: n["id"])

    # El largo reflejado es el corto (los umbrales 10 y 30 pasan a 90 y 70).
    assert [reflejar(n) for n in esencia(largo)] == esencia(corto)
    # Y las dos mitades que no se reflejan son idénticas.
    assert {k: largo[k] for k in ("timeframe", "simbolo_por_defecto")} == {
        k: corto[k] for k in ("timeframe", "simbolo_por_defecto")
    }


@pytest.mark.parametrize("lado", LADOS)
def test_las_dos_salidas_y_el_riesgo_por_stop_estan_en_el_grafo(lado: str) -> None:
    for salida in SALIDAS:
        g = _grafo("cruce_ema", "10-50", lado, salida).datos
        por_tipo = {n["tipo"]: n for n in g["nodos"]}
        assert por_tipo["salida.stop_atr"]["params"]["multiplo"]["valor"] == 2.0
        riesgo = por_tipo["riesgo.porcentaje"]
        assert riesgo["entradas"] == {"orden": "orden"}
        assert riesgo["params"]["riesgo_pct"]["valor"] == gs.RIESGO_PCT
        if salida == "stop_objetivo":
            assert por_tipo["salida.objetivo_atr"]["params"]["multiplo"]["valor"] == 3.0
            assert "salida.tiempo" not in por_tipo
        else:
            t = por_tipo["salida.tiempo"]["params"]
            assert (t["modo"]["valor"], t["barras"]["valor"]) == ("barras", 24)
            assert "salida.objetivo_atr" not in por_tipo


def test_el_lote_sale_del_riesgo_y_de_la_distancia_al_stop() -> None:
    """Con lotes exactos y sin costes, perder en el stop cuesta justo el % de riesgo del capital."""
    cierres, s = CASOS[("cruce_ema", "10-50")]
    serie = [*cierres, *_cola(cierres, s, "baja")]
    for pct in (0.5, 1.0, 2.0):
        g = montar(entrada("cruce_ema", "10-50"), "largo", "stop_objetivo", "EURUSD", pct)
        op = correr(serie, g, EXACTOS).operaciones.to_pylist()[0]
        assert op["motivo"] == "stop"
        assert op["bruto"] == pytest.approx(-10_000 * pct / 100, rel=1e-6)
        assert op["riesgo"] == pytest.approx(10_000 * pct / 100, rel=1e-6)


# --- sin cobertura ---------------------------------------------------------------------------------


def _serie_dos_senales(espera: int) -> list[float]:
    """Sube 0,02 por barra; un bloque (cae 0,08 dos barras y sube 0,1) da una señal del RSI(2) con
    el cierre sobre la SMA(200) sin tocar el stop de 2 ATR; el segundo bloque llega `espera` barras
    después del primero."""
    c = [100.0 + 0.02 * i for i in range(260)]
    for _ in range(2):
        c += [c[-1] - 0.08, c[-1] - 0.16, c[-1] - 0.06]
        c += [c[-1] + 0.02 * (j + 1) for j in range(espera)]
    return [*c, *([c[-1]] * 30)]


def test_sin_cobertura_con_una_posicion_abierta_la_segunda_senal_se_ignora() -> None:
    """Hay dos señales con 9 barras de por medio; la salida por tiempo (24 barras) deja la primera
    posición abierta cuando llega la segunda: se ignora y queda una sola operación."""
    serie = _serie_dos_senales(6)
    g = _grafo("rsi", "rsi2-10", "largo", "tiempo")
    plan = compilar(g.grafo, mercado(serie))
    s1, s2 = np.flatnonzero(plan.senal[0])
    assert (s1, s2) == (262, 271)  # dos señales, la segunda con la primera posición abierta
    r = correr(serie, g)
    ops = r.operaciones.to_pylist()
    assert [(op["k_entrada"], op["motivo"]) for op in ops] == [(263, "tiempo")]
    assert ops[0]["k_salida"] == 263 + 24
    assert r.descartes["maximo_de_posiciones"] == 1
    assert plan.o_int[0, 2] == 1  # una sola posición por orden


def test_sin_cobertura_pasada_la_salida_la_misma_senal_si_entra() -> None:
    """Con la primera posición ya cerrada (a las 24 barras), la segunda señal abre otra."""
    serie = _serie_dos_senales(30)
    g = _grafo("rsi", "rsi2-10", "largo", "tiempo")
    s1, s2 = np.flatnonzero(compilar(g.grafo, mercado(serie)).senal[0])
    assert s2 - s1 > 24 + 1
    r = correr(serie, g)
    assert [op["k_entrada"] for op in r.operaciones.to_pylist()] == [s1 + 1, s2 + 1]
    assert r.descartes["maximo_de_posiciones"] == 0


@pytest.mark.parametrize(("familia", "variante"), _casos())
def test_cada_grafo_tiene_una_sola_orden_a_mercado(familia: str, variante: str) -> None:
    """Largo y corto son grafos distintos y cada uno lleva una sola orden: el grafo no puede estar
    largo y corto a la vez en el mismo activo."""
    for lado in LADOS:
        ordenes = [
            n
            for n in _grafo(familia, variante, lado, "tiempo").datos["nodos"]
            if n["tipo"].startswith("orden.")
        ]
        assert len(ordenes) == 1
        assert ordenes[0]["tipo"] == "orden.mercado"
        assert ordenes[0]["params"]["direccion"]["valor"] == lado


# --- el rango asiático, en hora del bróker ------------------------------------------------------


def _rango(serie: list[float]) -> dict[str, np.ndarray]:
    from core.engine.series import EVALUADORES

    p = {"desde_hora": 2, "desde_minuto": 0, "hasta_hora": 9, "hasta_minuto": 0, "precio": "bid"}
    return {
        k: np.asarray(v)
        for k, v in EVALUADORES["nivel.rango_sesion"](mercado(serie), {}, p).items()
    }


def test_el_rango_asiatico_no_existe_hasta_que_cierra_la_barra_de_las_0800() -> None:
    """El rango de 02:00 a 09:00 del bróker vale desde la barra que abre a las 08:00 (la 56, que
    cierra a las 09:00) hasta el final del día; antes y desde el día siguiente, vacío."""
    serie, _ = _rango_asiatico()
    r = _rango(serie)
    assert np.isnan(r["maximo"][48:56]).all()  # el tercer día, hasta las 08:00 inclusive: vacío
    assert r["maximo"][56] == pytest.approx(100.5) and r["minimo"][56] == pytest.approx(99.9)
    # Cambiar lo que viene después de las 08:00 (la barra 56 es la última del rango) no lo cambia.
    cambiado = _rango([*serie[:57], 150.0])
    assert cambiado["maximo"][56] == r["maximo"][56]
    # Cambiar una barra del rango antes de cerrar (la de las 07:00) sí lo cambia: usa solo eso.
    otro = _rango([*serie[:55], 105.0, *serie[56:]])
    assert otro["maximo"][56] > 105.0 and np.isnan(otro["maximo"][55])


def test_la_ruptura_del_rango_solo_cuenta_de_0900_a_1200_del_broker() -> None:
    g = _grafo("rango_asiatico", "02-09_09-12", "largo", "tiempo")

    def senales(ruptura: int) -> list[int]:
        serie, _ = _rango_asiatico(ruptura)
        return [int(k) for k in np.flatnonzero(compilar(g.grafo, mercado(serie)).senal[0])]

    assert senales(57) == [57]  # a las 09:00
    assert senales(59) == [59]  # a las 11:00: todavía dentro
    assert senales(60) == []  # a las 12:00: fuera
    assert senales(55) == []  # a las 07:00: el rango aún no existe
