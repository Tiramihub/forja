"""El generador de la segunda campaña spot, en D1 (fase 18, plan §2 y §7): un caso conocido por
hipótesis (una serie de días hábiles donde se sabe a mano en qué barra entra y por qué sale), una
prueba de lookahead por hipótesis, los nodos que usa cada una, el recuento, el determinismo y que
las reglas son las publicadas (sin otro stop que el del tamaño).

Las barras son D1 con el día del bróker (17:00 de Nueva York), de lunes a viernes desde el
2023-01-02, sin comisión ni swap y con un diferencial de 0,10. Cada barra abre donde cerró la
anterior, con mechas de 0,1 por arriba y por abajo."""

# ruff: noqa: E501
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
import pyarrow as pa
import pytest

from core.banco import generador_d1 as gd
from core.banco.generador_d1 import (
    ACTIVOS_FX,
    ACTIVOS_INDICES,
    HIPOTESIS,
    IDS,
    PERIODO_ATR,
    STOP_TAMANO_ATR,
    generar,
    generar_todos,
    hipotesis,
    montar,
)
from core.engine.compilar import compilar
from core.engine.mercado import construir
from core.engine.motor import Config, ejecutar
from core.indicators.medias import ema, sma
from core.indicators.osciladores import rsi as rsi_mt5
from tests.unit.test_motor import SIN_SLIP, ficha

SPREAD = 0.10
MECHA = 0.1
FICHA = ficha()
NY = ZoneInfo("America/New_York")
INICIO = date(2023, 1, 2)  # lunes


def dias_habiles(n: int, inicio: date = INICIO) -> list[date]:
    out: list[date] = []
    d = inicio
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def ts_de(d: date) -> int:
    """La apertura del día del bróker `d`: las 00:00 del bróker son las 17:00 del día anterior en
    Nueva York."""
    previo = datetime(d.year, d.month, d.day, tzinfo=NY) - timedelta(hours=7)
    return int(previo.astimezone(UTC).timestamp()) * 10**9


def tabla(cierres: list[float], inicio: date = INICIO) -> pa.Table:
    c = np.asarray(cierres, float)
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) + MECHA
    lo = np.minimum(o, c) - MECHA
    return pa.table(
        {
            "ts": [ts_de(d) for d in dias_habiles(len(c), inicio)],
            "open": o,
            "high": h,
            "low": lo,
            "close": c,
            "ask_open": o + SPREAD,
            "ask_high": h + SPREAD,
            "ask_low": lo + SPREAD,
            "ask_close": c + SPREAD,
            "tick_volume": np.ones(len(c)),
        }
    )


def mercado(cierres: list[float]) -> Any:
    m = construir(tabla(cierres), "D1", "D1", FICHA)
    assert m.barra.n == len(cierres)  # no se pierde ninguna barra
    return m


def correr(cierres: list[float], g: Any, config: Config = SIN_SLIP) -> list[dict[str, Any]]:
    ops: list[dict[str, Any]] = ejecutar(g.grafo, mercado(cierres), config).operaciones.to_pylist()
    return ops


def espejo(cierres: list[float], centro: float = 100.0) -> list[float]:
    return [2 * centro - x for x in cierres]


def grafo(id_: str) -> Any:
    return montar(id_, "EURUSD" if hipotesis(id_).universo == "fx" else "ES")


def primeros_habiles_de_mes(n: int) -> list[int]:
    """Los índices de las barras que son el primer día hábil de su mes (por calendario)."""
    fechas = dias_habiles(n)
    return [i for i, d in enumerate(fechas) if i == 0 or fechas[i - 1].month != d.month]


# --- los casos conocidos -----------------------------------------------------------------------


def _momento(n: int) -> tuple[list[float], dict[str, int]]:
    """Plano en 100 durante `n` días (ROC = 0: sin posición); luego rampa hasta pasar de 100
    (ROC > 0), después cae por debajo de 100 (ROC < 0). Las posiciones salen de los primeros días
    hábiles de mes: entra el primero tras el inicio del ROC positivo y se da la vuelta el primero
    tras caer por debajo."""
    largo = n // 2
    cierres = [100.0] * n
    cierres += [100.0 + 0.05 * (i + 1) for i in range(largo)]
    pico = cierres[-1]
    cierres += [pico - 0.2 * (i + 1) for i in range(n - largo - 1)]
    rev = primeros_habiles_de_mes(len(cierres))
    s = next(i for i in rev if i >= n)  # primera revisión con ROC > 0
    # la primera revisión tras cruzar por debajo del precio de hace n días
    arr = np.asarray(cierres)
    s2 = next(i for i in rev if i > s and arr[i] < arr[i - n])
    assert arr[s] > arr[s - n]
    return cierres, {"s": s, "s2": s2}


def _cruce_ema() -> tuple[list[float], dict[str, int]]:
    """Cae 0,01 por barra (EMA(50) bajo EMA(200): siempre en corto) y luego sube 0,5 por barra: la
    EMA(50) pasa por encima de la EMA(200) en la barra `s`."""
    caida = [100.0 - 0.01 * i for i in range(260)]
    cierres = [*caida, *[caida[-1] + 0.5 * (i + 1) for i in range(40)]]
    x = np.asarray(cierres)
    estado = ema(x, 50) > ema(x, 200)
    s = int(np.flatnonzero(estado & ~np.r_[False, estado[:-1]])[0])
    assert 260 < s < 280
    return cierres, {"s": s}


def _canal(entrada: int, salida: int) -> tuple[list[float], dict[str, int]]:
    """Plano en 100 durante 2N días; el día `s` el cierre sube a 101 (cruza el máximo de N días);
    se mantiene en 101 durante M + 1 días y el día `s2` el cierre baja a 99 (por debajo del mínimo
    de las M barras anteriores): sale y, al romper el mínimo de N días, se da la vuelta."""
    s = 2 * entrada
    s2 = s + salida + 1
    cierres = [100.0] * s + [101.0] * (salida + 1) + [99.0] + [99.0] * 5
    return cierres, {"s": s, "s2": s2}


def _calendario_mes() -> tuple[list[float], dict[str, int]]:
    cierres = [100.0 + 0.01 * i for i in range(330)]  # un año y pico de días hábiles
    return cierres, {}


def _rsi() -> tuple[list[float], dict[str, int]]:
    """Sube 0,02 por barra (cierre sobre la SMA(200)) y cae 0,5 dos barras: el RSI(2) baja de 10
    (entra) y después sube 0,5: el RSI(2) pasa de 70 (sale)."""
    sube = [100.0 + 0.02 * i for i in range(260)]
    cae = [sube[-1] - 0.5, sube[-1] - 1.0]
    rebote = [sube[-1] - 0.5, sube[-1], sube[-1] + 0.5]
    cierres = [*sube, *cae, *rebote, *([sube[-1] + 0.5] * 10)]
    x = np.asarray(cierres)
    r = rsi_mt5(x, 2)
    entra = (r < 10) & (x > sma(x, 200))
    s = int(np.flatnonzero(entra)[0])
    s2 = next(i for i in range(s + 1, len(x)) if r[i] > 70)
    assert s2 - s < 5  # sale por el RSI, antes de los 5 días
    return cierres, {"s": s, "s2": s2}


def _rsi_tiempo() -> tuple[list[float], dict[str, int]]:
    """Como `_rsi`, pero el precio sigue cayendo despacio: el RSI(2) no pasa de 70 y sale a los 5
    días."""
    sube = [100.0 + 0.02 * i for i in range(260)]
    cae = [sube[-1] - 0.5 - 0.001 * i for i in range(60)]
    cierres = [*sube, *cae]
    x = np.asarray(cierres)
    r = rsi_mt5(x, 2)
    entra = (r < 10) & (x > sma(x, 200))
    return cierres, {"s": int(np.flatnonzero(entra)[0])}


CASOS = {
    "H1": _momento(252),
    "H2": _momento(63),
    "H3": _cruce_ema(),
    "H4": _canal(55, 20),
    "H5": _canal(20, 10),
    "H6": _calendario_mes(),
    "H7": _rsi(),
}


@pytest.mark.parametrize("id_", ["H1", "H2"])
def test_caso_conocido_momento_entra_el_primer_dia_habil_con_roc_positivo_y_da_la_vuelta(
    id_: str,
) -> None:
    cierres, k = CASOS[id_]
    s, s2 = k["s"], k["s2"]
    ops = correr(cierres, grafo(id_))
    primero, segundo = ops[0], ops[1]
    assert primero["direccion"] == 1 and primero["k_entrada"] == s + 1  # señal en s, entra en s+1
    assert primero["precio_entrada"] == pytest.approx(cierres[s] + SPREAD)  # al ask de la apertura
    assert primero["motivo"] == "senal_contraria" and primero["k_salida"] == s2 + 1
    assert segundo["direccion"] == -1 and segundo["k_entrada"] == s2 + 1  # se da la vuelta
    # y entre las dos revisiones no hace nada: solo mira el primer día hábil de cada mes
    fechas = dias_habiles(len(cierres))
    assert all(fechas[o["k_entrada"] - 1].day <= 3 for o in ops)
    assert not any(o["motivo"] == "stop" for o in ops)  # el stop del tamaño no cierra nada


def test_h1_y_h2_usan_roc_de_252_y_de_63_dias() -> None:
    def roc(id_: str) -> int:
        g = grafo(id_)
        (n,) = [n for n in g.datos["nodos"] if n["tipo"] == "indicador.roc"]
        return int(n["params"]["periodo"]["valor"])

    assert (roc("H1"), roc("H2")) == (252, 63)


def test_caso_conocido_cruce_lento_siempre_en_el_mercado() -> None:
    cierres, k = CASOS["H3"]
    s = k["s"]
    ops = correr(cierres, grafo("H3"))
    primero, segundo = ops[0], ops[1]
    assert primero["direccion"] == -1  # EMA(50) < EMA(200): en corto desde que hay medias
    assert primero["motivo"] == "senal_contraria" and primero["k_salida"] == s + 1
    assert segundo["direccion"] == 1 and segundo["k_entrada"] == s + 1  # sin un día fuera
    assert segundo["precio_entrada"] == pytest.approx(cierres[s] + SPREAD)
    assert not any(o["motivo"] == "stop" for o in ops)


@pytest.mark.parametrize(("id_", "entrada", "salida"), [("H4", 55, 20), ("H5", 20, 10)])
def test_caso_conocido_ruptura_entra_al_superar_el_canal_y_sale_por_el_canal_contrario(
    id_: str, entrada: int, salida: int
) -> None:
    cierres, k = CASOS[id_]
    s, s2 = k["s"], k["s2"]
    ops = correr(cierres, grafo(id_))
    assert [o["direccion"] for o in ops[:2]] == [1, -1]
    largo, corto = ops[0], ops[1]
    assert largo["k_entrada"] == s + 1
    assert largo["precio_entrada"] == pytest.approx(cierres[s] + SPREAD)
    assert largo["motivo"] == "senal_contraria" and largo["k_salida"] == s2 + 1
    # el mismo cierre rompe también el mínimo de N días: se da la vuelta en la misma apertura
    assert corto["k_entrada"] == s2 + 1
    assert not any(o["motivo"] == "stop" for o in ops)
    # los canales son los de la hipótesis
    barras = sorted(
        n["params"]["barras"]["valor"]
        for n in grafo(id_).datos["nodos"]
        if n["tipo"] == "nivel.maximo_n"
    )
    assert barras == sorted([entrada, salida])


@pytest.mark.parametrize(("id_", "entrada", "salida"), [("H4", 55, 20), ("H5", 20, 10)])
def test_caso_conocido_ruptura_el_corto_es_el_simetrico(
    id_: str, entrada: int, salida: int
) -> None:
    cierres, k = CASOS[id_]
    s, s2 = k["s"], k["s2"]
    ops = correr(espejo(cierres), grafo(id_))
    corto, largo = ops[0], ops[1]
    assert corto["direccion"] == -1 and corto["k_entrada"] == s + 1
    assert corto["precio_entrada"] == pytest.approx(espejo(cierres)[s])  # al bid
    assert corto["motivo"] == "senal_contraria" and corto["k_salida"] == s2 + 1
    assert largo["direccion"] == 1 and largo["k_entrada"] == s2 + 1


def test_caso_conocido_cambio_de_mes_del_ultimo_dia_habil_al_tercero_del_siguiente() -> None:
    cierres, _ = CASOS["H6"]
    ops = correr(cierres, grafo("H6"))
    fechas = dias_habiles(len(cierres))
    meses = sorted({(d.year, d.month) for d in fechas})
    assert len(ops) >= len(meses) - 2
    for o in ops[:-1]:
        entra, sale = fechas[o["k_entrada"] - 1], fechas[o["k_salida"] - 1]
        # la señal sale en el último día hábil del mes y la salida, tras el cierre del tercero
        siguiente = fechas[o["k_entrada"]]
        assert siguiente.month != entra.month  # el siguiente día ya es del mes nuevo
        assert o["direccion"] == 1 and o["motivo"] == "senal_contraria"
        mes = [d for d in fechas if (d.year, d.month) == (sale.year, sale.month)]
        assert sale == mes[2]  # el tercer día hábil
        assert fechas[o["k_salida"]] == mes[3]  # y sale en la apertura del cuarto
    assert not any(o["motivo"] == "stop" for o in ops)


def test_h6_con_festivo_o_sin_el_ultimo_dia_habil_es_el_de_lunes_a_viernes() -> None:
    """Se cuenta por calendario: un mes que acaba en sábado entra el viernes."""
    fechas = dias_habiles(330)
    ult = [d for i, d in enumerate(fechas[:-1]) if fechas[i + 1].month != d.month]
    # hay meses que acaban en fin de semana: su último día hábil es el viernes
    assert any(d.weekday() == 4 and (d + timedelta(days=1)).month == d.month for d in ult)
    cierres, _ = CASOS["H6"]
    ops = correr(cierres, grafo("H6"))
    entradas = {fechas[o["k_entrada"] - 1] for o in ops}
    assert entradas <= set(ult)


@pytest.mark.parametrize("espejar", [False, True])
def test_caso_conocido_reversion_corta_sale_por_el_rsi(espejar: bool) -> None:
    cierres, k = CASOS["H7"]
    s, s2 = k["s"], k["s2"]
    if espejar:  # solo largos: con la serie reflejada no hay entrada
        assert correr(espejo(cierres), grafo("H7")) == []
        return
    op = correr(cierres, grafo("H7"))[0]
    assert op["direccion"] == 1 and op["k_entrada"] == s + 1
    assert op["precio_entrada"] == pytest.approx(cierres[s] + SPREAD)
    assert op["motivo"] == "senal_contraria" and op["k_salida"] == s2 + 1


def test_caso_conocido_reversion_corta_sale_a_los_5_dias() -> None:
    cierres, k = _rsi_tiempo()
    op = correr(cierres, grafo("H7"))[0]
    assert op["k_entrada"] == k["s"] + 1
    assert op["motivo"] == "tiempo" and op["k_salida"] == k["s"] + 1 + 5


# --- el lookahead: cambiar lo posterior a la barra t no cambia lo decidido en t ---------------------


def _perturbar(t: pa.Table, desde: int) -> pa.Table:
    d = {k: np.array(v, float) for k, v in t.to_pydict().items() if k != "ts"}
    rng = np.random.default_rng(7)
    ruido = rng.normal(0.0, 3.0, len(d["close"]) - desde)
    for k in ("open", "high", "low", "close", "ask_open", "ask_high", "ask_low", "ask_close"):
        d[k][desde:] = d[k][desde:] + ruido
    for k in ("high", "ask_high"):
        d[k][desde:] += 5.0
    for k in ("low", "ask_low"):
        d[k][desde:] -= 5.0
    return pa.table({"ts": t.column("ts"), **d})


def _senal_s(id_: str) -> int:
    """La barra de la primera señal de entrada de cada hipótesis en su caso conocido."""
    if id_ == "H6":
        fechas = dias_habiles(330)
        return next(
            i for i, d in enumerate(fechas[:-1]) if i > 5 and fechas[i + 1].month != d.month
        )
    return CASOS[id_][1]["s"]


@pytest.mark.parametrize("id_", IDS)
def test_lookahead_los_datos_posteriores_no_cambian_ninguna_senal_ni_el_tamano(id_: str) -> None:
    cierres, _ = CASOS[id_]
    s = _senal_s(id_)
    g = grafo(id_)
    t = tabla(cierres)
    completo = compilar(g.grafo, construir(t, "D1", "D1", FICHA))
    cambiado = compilar(g.grafo, construir(_perturbar(t, s + 1), "D1", "D1", FICHA))
    corto = compilar(g.grafo, construir(t.slice(0, s + 1), "D1", "D1", FICHA))
    for otro in (cambiado, corto):
        np.testing.assert_array_equal(completo.senal[:, : s + 1], otro.senal[:, : s + 1])
        np.testing.assert_array_equal(completo.co_senal[:, : s + 1], otro.co_senal[:, : s + 1])
        np.testing.assert_array_equal(completo.s_val[:, : s + 1], otro.s_val[:, : s + 1])
    assert completo.senal[:, s].any()  # y la señal de entrada estaba ahí


@pytest.mark.parametrize("id_", IDS)
def test_lookahead_la_entrada_usa_la_apertura_de_la_barra_siguiente(id_: str) -> None:
    """Cambiar el cierre, el máximo y el mínimo de la barra siguiente a la señal (pero no su
    apertura) no cambia el precio de entrada: se entra en su apertura, no en su cierre."""
    cierres, _ = CASOS[id_]
    s = _senal_s(id_)
    t = tabla(cierres)
    g = grafo(id_)
    antes = ejecutar(g.grafo, construir(t, "D1", "D1", FICHA), SIN_SLIP).operaciones.to_pylist()
    antes = next(o for o in antes if o["k_entrada"] == s + 1)
    d = {k: np.array(v, float) for k, v in t.to_pydict().items() if k != "ts"}
    for k in ("high", "ask_high"):
        d[k][s + 1] += 0.3
    for k in ("low", "ask_low"):
        d[k][s + 1] -= 0.3
    d["close"][s + 1] += 0.2
    d["ask_close"][s + 1] += 0.2
    despues = ejecutar(
        g.grafo, construir(pa.table({"ts": t.column("ts"), **d}), "D1", "D1", FICHA), SIN_SLIP
    ).operaciones.to_pylist()
    despues = next(o for o in despues if o["k_entrada"] == s + 1)
    assert antes["precio_entrada"] == despues["precio_entrada"]


def test_el_ultimo_dia_habil_no_mira_si_mañana_hay_barras() -> None:
    """La barra del último día hábil del mes lleva la señal aunque la serie acabe ahí: se cuenta
    por calendario, no por las barras que vienen."""
    fechas = dias_habiles(330)
    k = next(i for i, d in enumerate(fechas[:-1]) if i > 5 and fechas[i + 1].month != d.month)
    cierres, _ = CASOS["H6"]
    g = grafo("H6")
    solo = compilar(g.grafo, construir(tabla(cierres).slice(0, k + 1), "D1", "D1", FICHA))
    assert solo.senal[0, k] and solo.senal[0].sum() >= 1
    assert not solo.senal[0, k - 1]  # el día anterior no es el último del mes


# --- el recuento, los nodos, el determinismo y las reglas publicadas ----------------------------

NODOS_DE_LA_HIPOTESIS = {
    "H1": {"indicador.roc", "filtro.calendario", "matematica.constante", "logica.comparar",
           "logica.no", "logica.y"},
    "H2": {"indicador.roc", "filtro.calendario", "matematica.constante", "logica.comparar",
           "logica.no", "logica.y"},
    "H3": {"indicador.ema", "logica.comparar"},
    "H4": {"nivel.maximo_n", "nivel.minimo_n", "logica.cruza_arriba", "logica.cruza_abajo",
           "logica.comparar"},
    "H5": {"nivel.maximo_n", "nivel.minimo_n", "logica.cruza_arriba", "logica.cruza_abajo",
           "logica.comparar"},
    "H6": {"filtro.calendario"},
    "H7": {"indicador.rsi", "indicador.sma", "matematica.constante", "logica.comparar", "logica.y"},
}  # fmt: skip
EJECUCION = {"orden.mercado", "salida.stop_atr", "salida.senal_contraria", "salida.tiempo",
             "riesgo.porcentaje"}  # fmt: skip


@pytest.mark.parametrize("id_", IDS)
def test_cada_hipotesis_usa_solo_los_nodos_que_ya_existian(id_: str) -> None:
    tipos = {n["tipo"] for n in grafo(id_).datos["nodos"]}
    assert tipos - EJECUCION == NODOS_DE_LA_HIPOTESIS[id_]
    # y todos están en el catálogo: ningún nodo nuevo
    from core.graph.catalogo import CATALOGO

    assert all(CATALOGO.buscar(t) is not None for t in tipos)


def test_los_grafos_son_siete_hipotesis_y_66_combinaciones() -> None:
    assert IDS == ("H1", "H2", "H3", "H4", "H5", "H6", "H7")
    assert len(ACTIVOS_FX) == 10 and len(ACTIVOS_INDICES) == 8
    todos = generar_todos()
    assert len(todos) == 5 * 10 + 2 * 8
    assert len({g.clave for g in todos}) == 66 and len({g.hash for g in todos}) == 66
    for h in HIPOTESIS:
        gs = generar(h)
        assert [g.simbolo for g in gs] == list(h.activos)
        assert all(g.extra["hipotesis"] == h.id for g in gs)


def test_h1_a_h5_tienen_las_dos_ordenes_y_h6_h7_solo_el_largo() -> None:
    for id_ in IDS:
        ordenes = [n for n in grafo(id_).datos["nodos"] if n["tipo"] == "orden.mercado"]
        lados = [n["params"]["direccion"]["valor"] for n in ordenes]
        assert lados == (["largo", "corto"] if id_ in ("H1", "H2", "H3", "H4", "H5") else ["largo"])
        assert grafo(id_).lado == ("ambos" if len(lados) == 2 else "largo")


@pytest.mark.parametrize("id_", IDS)
def test_las_reglas_son_las_publicadas_el_unico_stop_es_el_del_tamano(id_: str) -> None:
    nodos = grafo(id_).datos["nodos"]
    stops = [n for n in nodos if n["tipo"] == "salida.stop_atr"]
    assert len(stops) == len([n for n in nodos if n["tipo"] == "orden.mercado"])
    for s in stops:
        assert s["params"]["multiplo"]["valor"] == STOP_TAMANO_ATR == 50.0
        assert s["params"]["periodo_atr"]["valor"] == PERIODO_ATR == 20
    assert not any(n["tipo"].startswith("salida.objetivo") for n in nodos)
    assert all(n["tipo"] in EJECUCION or not n["tipo"].startswith("salida.") for n in nodos)
    riesgos = [n for n in nodos if n["tipo"] == "riesgo.porcentaje"]
    assert len(riesgos) == len(stops)  # el riesgo va por la volatilidad: ATR(20)


def test_el_generador_es_determinista_y_el_id_sale_de_la_logica() -> None:
    a = montar("H3", "EURUSD")
    b = montar("H3", "EURUSD")
    assert a.datos == b.datos and a.hash == b.hash and a.datos["id"] == b.datos["id"]
    assert a.datos["id"].startswith("spotd1-")
    assert montar("H3", "EURUSD", 2.0).hash != a.hash  # el riesgo es parte de la lógica
    assert a.grafo.timeframe == "D1"


def test_un_activo_fuera_del_universo_de_la_hipotesis_no_se_monta() -> None:
    with pytest.raises(ValueError, match="universo"):
        montar("H6", "EURUSD")
    with pytest.raises(ValueError, match="universo"):
        montar("H1", "ES")
    with pytest.raises(KeyError):
        hipotesis("H8")


def test_gd_expone_la_temporalidad() -> None:
    assert gd.TEMPORALIDAD == "D1"
