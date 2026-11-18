"""El adaptador del motor a la cartera spot (fase 17, pasos 6 y 9): una combinación del generador,
ejecutada con el motor normal sobre datos sintéticos, da la serie diaria, la candidata, las
operaciones con su coste y sus barras, y la referencia de ADR-0005. Con el flotante de la cuenta en
modo cierre, una sola combinación reproduce al motor. Todo sobre series sintéticas: nada de datos
reales."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from core.banco.cuenta_cartera import simular_cuenta
from core.banco.generador_spot import ENTRADAS, GrafoSpot, montar
from core.banco.medida_spot import (
    a_componente,
    con_factor,
    config_spot,
    medir_combinacion,
    parametros_cuenta,
)
from core.data.ficha import FichaSimbolo, fichas_ejemplo
from core.engine.motor import Config
from core.trials.registro import Registro
from core.validate.contexto import Contexto
from core.validate.sinteticas import serie_sintetica

H1 = 3600 * 10**9
SORTEOS = 20
REMUESTREOS = 199


def _entrada(nombre: str) -> Any:
    return next(e for e in ENTRADAS if e.nombre == nombre)


@pytest.fixture
def registros() -> Iterator[list[Registro]]:
    abiertos: list[Registro] = []
    yield abiertos
    for r in abiertos:
        r.cerrar()


def ficha_con_costes(simbolo: str) -> FichaSimbolo:
    """La ficha de ejemplo con comisión y con swap, para que el coste por lote se vea."""
    f = fichas_ejemplo()[simbolo]
    return f.model_copy(update={"swap_largo": -4.0, "swap_corto": 1.5})


def contexto(
    tmp: Path,
    registros: list[Registro],
    simbolo: str = "EURUSD",
    dias: int = 4 * 260,
    semilla: int = 11,
    ficha: FichaSimbolo | None = None,
    cortar: int | None = None,
) -> Contexto:
    precio, spread = (1.1, 0.0001) if simbolo != "USDJPY" else (110.0, 0.01)
    t = serie_sintetica(dias=dias, semilla=semilla, vol_diaria=0.006, precio0=precio, spread=spread)
    if cortar is not None:
        t = t.slice(0, cortar)
    ts = t.column("ts").to_numpy()
    reg = Registro(tmp / "forja.sqlite")
    registros.append(reg)
    return Contexto(
        grafo=montar(_entrada("canal N20"), "largo", "stop_objetivo", simbolo).grafo,
        tabla=t,
        simbolo=simbolo,
        ficha=ficha or ficha_con_costes(simbolo),
        tf_base="H1",
        tf="H1",
        registro=reg,
        raiz=tmp,
        corte_ns=int(ts[-1]) + H1,
        motor=config_spot(),
    )


def medir(ctx: Contexto, g: GrafoSpot, **kw: Any) -> Any:
    ts = ctx.tabla.column("ts").to_numpy()
    args: dict[str, Any] = {
        "tramo": "is", "seleccion": True, "semilla": 5, "sorteos": SORTEOS,
        "remuestreos": REMUESTREOS,
    }  # fmt: skip
    desde = kw.pop("desde", int(ts[0]))
    hasta = kw.pop("hasta", ctx.corte_ns)
    return medir_combinacion(ctx, g, desde, hasta, **(args | kw))


GRAFO = montar(_entrada("canal N20"), "largo", "stop_objetivo", "EURUSD")
GRAFO_T = montar(_entrada("momento N24"), "corto", "tiempo", "EURUSD")


# --- Lo que sale de una combinación ------------------------------------------------------------


def test_operaciones_series_y_barras_de_una_combinacion(
    tmp_path: Path, registros: list[Registro]
) -> None:
    ctx = contexto(tmp_path, registros)
    me = medir(ctx, GRAFO)
    m, r = ctx.ejecutar_motor(GRAFO.grafo, int(ctx.tabla.column("ts")[0].as_py()), ctx.corte_ns)
    t = r.operaciones
    assert me.n_operaciones == t.num_rows > 150
    assert me.id == "EURUSD|canal N20|largo|stop_objetivo"
    assert len(me.dias) == len(me.rend) == len(me.posicion)
    assert np.isfinite(me.rend).all() and me.posicion.any() and not me.posicion.all()
    assert (np.diff(me.dias) > 0).all()
    # Cada operación del motor, copiada tal cual con el riesgo base
    o = me.operaciones[0]
    assert o.componente == me.id and o.simbolo == "EURUSD" and o.riesgo == pytest.approx(0.01)
    assert o.precio_entrada == t.column("precio_entrada")[0].as_py()
    assert o.dist_stop == t.column("dist_stop")[0].as_py()
    assert o.valor_punto == pytest.approx(100_000.0) and o.valor_punto_salida == pytest.approx(1e5)
    # La comisión es de 6 por lote en la divisa de la cuenta y el swap sale del motor
    lotes = t.column("lotes")[0].as_py()
    com, sw = t.column("comision")[0].as_py(), t.column("swap")[0].as_py()
    assert o.coste_lote == pytest.approx((com - sw) / lotes)
    assert com / lotes == pytest.approx(6.0)
    assert o.margen_lote == pytest.approx(1e5 * o.precio_entrada / r.config.apalancamiento)
    assert len(me.barras.ts) == m.barra.n


def test_la_cuenta_con_modo_cierre_reproduce_al_motor(
    tmp_path: Path, registros: list[Registro]
) -> None:
    """La prueba de coherencia: una sola combinación, la cuenta con las operaciones y las barras
    (modo cierre, como la equity del motor) da los mismos lotes, el mismo neto y los mismos
    rendimientos diarios que `retornos_diarios` del motor."""
    ctx = contexto(tmp_path, registros)
    me = medir(ctx, GRAFO)
    desde = int(ctx.tabla.column("ts")[0].as_py())
    m, r = ctx.ejecutar_motor(GRAFO.grafo, desde, ctx.corte_ns)
    p = parametros_cuenta(ctx.ficha, r.config.capital, m.calendario, modo_peor="cierre")
    res = simular_cuenta(me.operaciones, p, {"EURUSD": me.barras})
    t = r.operaciones
    assert res.rechazadas == {} and len(res.aceptadas) == t.num_rows
    np.testing.assert_allclose([a.lotes for a in res.aceptadas], t.column("lotes").to_numpy(),
                               rtol=1e-6)  # fmt: skip
    np.testing.assert_allclose([a.pnl for a in res.aceptadas], t.column("neto").to_numpy(),
                               rtol=1e-6, atol=1e-6)  # fmt: skip
    assert res.equity_final == pytest.approx(r.config.capital + t.column("neto").to_numpy().sum())
    f = res.flotante
    assert f is not None
    comunes, i_cta, i_mot = np.intersect1d(f.dias, me.dias, return_indices=True)
    assert len(comunes) > 0.9 * len(me.dias)
    np.testing.assert_allclose(f.cierre[i_cta], me.rend[i_mot], atol=1e-9)


def test_lo_mismo_en_un_par_con_cotizacion_de_conversion(
    tmp_path: Path, registros: list[Registro]
) -> None:
    """USDJPY gana en yenes: el valor del punto cambia con la cotización y la comisión se
    convierte (ADR-0064): la cuenta sigue reproduciendo al motor."""
    ctx = contexto(tmp_path, registros, simbolo="USDJPY", dias=3 * 260, semilla=4)
    g = montar(_entrada("canal N20"), "corto", "stop_objetivo", "USDJPY")
    me = medir(ctx, g)
    desde = int(ctx.tabla.column("ts")[0].as_py())
    m, r = ctx.ejecutar_motor(g.grafo, desde, ctx.corte_ns)
    o = me.operaciones[0]
    assert o.valor_punto != pytest.approx(1e5) and 500 < o.valor_punto < 1500  # 1e5 / 110
    p = parametros_cuenta(ctx.ficha, r.config.capital, m.calendario, modo_peor="cierre")
    res = simular_cuenta(me.operaciones, p, {"USDJPY": me.barras})
    t = r.operaciones
    np.testing.assert_allclose([a.pnl for a in res.aceptadas], t.column("neto").to_numpy(),
                               rtol=1e-6, atol=1e-6)  # fmt: skip
    # la comisión por lote, convertida, queda en exactamente 6 de la cuenta (ADR-0064)
    com_cuenta = (t.column("comision").to_numpy() * m.conversion[t.column("k_salida").to_numpy()]
                  / t.column("lotes").to_numpy())  # fmt: skip
    np.testing.assert_allclose(com_cuenta, 6.0, rtol=1e-9)


def test_el_flotante_de_la_cuenta_es_mas_exigente_que_el_motor(
    tmp_path: Path, registros: list[Registro]
) -> None:
    ctx = contexto(tmp_path, registros)
    me = medir(ctx, GRAFO_T)
    desde = int(ctx.tabla.column("ts")[0].as_py())
    m, r = ctx.ejecutar_motor(GRAFO_T.grafo, desde, ctx.corte_ns)
    dur = parametros_cuenta(ctx.ficha, r.config.capital, m.calendario)
    blando = parametros_cuenta(ctx.ficha, r.config.capital, m.calendario, modo_peor="cierre")
    a = simular_cuenta(me.operaciones, dur, {"EURUSD": me.barras}).flotante
    b = simular_cuenta(me.operaciones, blando, {"EURUSD": me.barras}).flotante
    assert a is not None and b is not None
    np.testing.assert_array_equal(a.dias, b.dias)
    assert (a.minimo <= b.minimo + 1e-12).all() and (a.maximo >= b.maximo - 1e-12).all()
    assert (a.minimo < b.minimo - 1e-6).any()  # y en algún día se nota


# --- La candidata y el factor de riesgo --------------------------------------------------------


def test_la_candidata_corta_en_hasta_dia_y_lleva_los_filtros(
    tmp_path: Path, registros: list[Registro]
) -> None:
    ctx = contexto(tmp_path, registros)
    me = medir(ctx, GRAFO)
    c = me.candidata()
    assert c.id == me.id and (c.simbolo, c.lado, c.familia) == ("EURUSD", "largo", "canal")
    assert c.filtros is None and not c.ya_mirada
    np.testing.assert_array_equal(c.dias, me.dias)
    corte = int(me.dias[len(me.dias) // 2])
    mitad = me.candidata(hasta_dia=corte, q_bh=0.05, ya_mirada=True)
    assert mitad.dias[-1] <= corte and len(mitad.dias) < len(me.dias) and mitad.ya_mirada
    assert mitad.filtros is not None and mitad.filtros.q_bh == 0.05
    assert mitad.filtros.operaciones == me.n_operaciones
    assert mitad.filtros.positivo_spread_x15 in (True, False)
    # las dos mitades del tramo cortado
    m = len(mitad.rend) // 2
    from core.banco.cartera_spot import sharpe_anual

    assert mitad.sharpe_a == pytest.approx(sharpe_anual(mitad.rend[:m]))
    assert mitad.sharpe_b == pytest.approx(sharpe_anual(mitad.rend[m:]))


def test_con_factor_escala_el_riesgo_y_no_toca_lo_demas(
    tmp_path: Path, registros: list[Registro]
) -> None:
    ctx = contexto(tmp_path, registros)
    me = medir(ctx, GRAFO)
    doble = con_factor(me.operaciones, 2.0)
    assert doble[3].riesgo == pytest.approx(0.02) and me.operaciones[3].riesgo == 0.01
    assert doble[3].precio_entrada == me.operaciones[3].precio_entrada


def test_costes_para_los_filtros_del_plan(tmp_path: Path, registros: list[Registro]) -> None:
    ctx = contexto(tmp_path, registros)
    me = medir(ctx, GRAFO)
    assert me.coste_pct_bruta > 0 and me.positivo_spread_x15 in (True, False)
    con = medir(ctx, GRAFO, con_spread_x15=False)
    assert con.positivo_spread_x15 is None


# --- La referencia de ADR-0005 -----------------------------------------------------------------


def test_referencias_alineadas_deterministas_y_con_p(
    tmp_path: Path, registros: list[Registro]
) -> None:
    ctx = contexto(tmp_path, registros)
    me = medir(ctx, GRAFO)
    assert set(me.referencias) == {"azar", "diaria"}
    for ref in me.referencias.values():
        assert len(ref.rend) == len(me.dias) and np.isfinite(ref.rend).all()
        assert 0 < ref.p <= 1 and ref.entradas > 0
    assert me.referencias["azar"].entradas == me.n_operaciones
    assert me.p_referencia == max(r.p for r in me.referencias.values())
    otra = medir(ctx, GRAFO)
    np.testing.assert_array_equal(otra.referencias["azar"].rend, me.referencias["azar"].rend)
    np.testing.assert_array_equal(otra.referencias["diaria"].rend, me.referencias["diaria"].rend)
    distinta = medir(ctx, GRAFO, semilla=99)
    assert not np.array_equal(distinta.referencias["azar"].rend, me.referencias["azar"].rend)
    # la diaria no depende de la semilla: es una sola entrada por día a la hora mediana
    np.testing.assert_array_equal(
        distinta.referencias["diaria"].rend, me.referencias["diaria"].rend
    )


def test_la_referencia_azar_tiene_la_media_de_los_gemelos(
    tmp_path: Path, registros: list[Registro]
) -> None:
    """La suma de la serie diaria de la referencia azar es el promedio de R por el riesgo de
    todas las entradas: lo de la referencia entra entero, sin días perdidos."""
    from core.validate.significacion import estratificador, gemelos, posiciones

    ctx = contexto(tmp_path, registros)
    me = medir(ctx, GRAFO_T, sorteos=40)
    desde = int(ctx.tabla.column("ts")[0].as_py())
    m, r = ctx.ejecutar_motor(GRAFO_T.grafo, desde, ctx.corte_ns)
    pos = posiciones(m, r)
    kk = estratificador(m, pos)(np.random.default_rng([5, 17]), 40)
    res = gemelos(
        m, r, ctx.motor, kk.ravel(), np.tile(pos.d, 40), np.tile(pos.dist_stop, 40),
        np.tile(pos.dist_obj, 40), np.tile(pos.orden, 40), np.tile(pos.duracion, 40),
    )  # fmt: skip
    assert me.referencias["azar"].rend.sum() == pytest.approx(res.sum() / 40 * 0.01)


def test_sin_operaciones_no_hay_referencia_y_p_es_uno(
    tmp_path: Path, registros: list[Registro]
) -> None:
    ctx = contexto(tmp_path, registros)
    ts = ctx.tabla.column("ts").to_numpy()
    me = medir(ctx, GRAFO, desde=int(ts[0]), hasta=int(ts[0]) + 12 * H1)  # solo calentamiento
    assert me.n_operaciones == 0 and me.operaciones == [] and not me.posicion.any()
    assert me.referencias == {} and me.p_referencia == 1.0 and me.avisos


def test_del_descubrimiento_a_un_componente_para_la_cadena(
    tmp_path: Path, registros: list[Registro]
) -> None:
    ctx = contexto(tmp_path, registros)
    ts = ctx.tabla.column("ts").to_numpy()
    medio = int(ts[len(ts) // 2])
    desc = medir(ctx, GRAFO, hasta=medio)
    conf = medir(ctx, GRAFO, desde=medio, tramo="oos", seleccion=False)
    comp = a_componente(desc, conf, "azar", q_bh=0.01)
    assert comp.candidata.dias[-1] < conf.dias[0] and len(comp.dias_conf) == len(comp.ref_conf)
    assert comp.ref_conf is conf.referencias["azar"].rend
    assert comp.candidata.filtros is not None
    with pytest.raises(ValueError, match="distintas"):
        a_componente(desc, medir(ctx, GRAFO_T, desde=medio, tramo="oos", seleccion=False))


# --- Sin futuro y con registro -----------------------------------------------------------------


def test_lo_que_pasa_despues_del_tramo_no_cambia_la_medida(
    tmp_path: Path, registros: list[Registro]
) -> None:
    largo = contexto(tmp_path, registros)
    ts = largo.tabla.column("ts").to_numpy()
    corte = len(ts) * 3 // 4
    (tmp_path / "c").mkdir()
    corto = contexto(tmp_path / "c", registros, cortar=corte)
    hasta = int(ts[corte - 1]) + H1
    a = medir(largo, GRAFO, hasta=hasta)
    b = medir(corto, GRAFO, hasta=hasta)
    np.testing.assert_array_equal(a.dias, b.dias)
    np.testing.assert_array_equal(a.rend, b.rend)
    assert [o.t_entrada for o in a.operaciones] == [o.t_entrada for o in b.operaciones]
    np.testing.assert_array_equal(a.referencias["azar"].rend, b.referencias["azar"].rend)
    np.testing.assert_array_equal(a.referencias["diaria"].rend, b.referencias["diaria"].rend)


def _filas(ctx: Contexto) -> list[tuple[str, int, str]]:
    return ctx.registro._con.execute(  # type: ignore[no-any-return]
        "SELECT tipo, cuenta_seleccion, tramo FROM prueba ORDER BY id"
    ).fetchall()


def test_registro_solo_la_regla_cuenta_para_la_seleccion(
    tmp_path: Path, registros: list[Registro]
) -> None:
    ctx = contexto(tmp_path, registros)
    medir(ctx, GRAFO, seleccion=True)
    filas = _filas(ctx)
    assert sum(f[1] for f in filas) == 1  # la regla, una sola
    assert [f[0] for f in filas].count("backtest") == 3  # ella, sin costes y diferencial ×1,5
    assert [f[0] for f in filas].count("azar") == 2  # las dos referencias
    assert {f[2] for f in filas} == {"is"}
    # la misma medida otra vez no suma
    medir(ctx, GRAFO, seleccion=True)
    assert len(_filas(ctx)) == len(filas)


def test_registro_de_la_calibracion_no_cuenta_para_la_seleccion(
    tmp_path: Path, registros: list[Registro]
) -> None:
    ctx = contexto(tmp_path, registros)
    medir(ctx, GRAFO, seleccion=False, tramo="simulado")
    filas = _filas(ctx)
    assert filas and sum(f[1] for f in filas) == 0 and {f[2] for f in filas} == {"simulado"}


def test_otro_activo_o_un_holdout_en_la_tabla_se_rechazan(
    tmp_path: Path, registros: list[Registro]
) -> None:
    ctx = contexto(tmp_path, registros)
    otro = montar(_entrada("canal N20"), "largo", "stop_objetivo", "GBPUSD")
    with pytest.raises(ValueError, match="no es del activo"):
        medir(ctx, otro)
    ts = ctx.tabla.column("ts").to_numpy()
    with pytest.raises(ValueError, match="holdout"):
        Contexto(
            grafo=GRAFO.grafo, tabla=ctx.tabla, simbolo="EURUSD", ficha=ctx.ficha, tf_base="H1",
            tf="H1", registro=ctx.registro, raiz=tmp_path, corte_ns=int(ts[-100]),
        )  # fmt: skip


def test_config_del_motor_es_la_de_la_campana() -> None:
    c = config_spot()
    assert c.lotes == "exactos" and not c.sin_costes and c.spread_mult == 1.0
    assert isinstance(c, Config)
