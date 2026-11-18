"""El flotante intradía de la cartera como una cuenta (fase 17, ADR-0063): con las barras H1 de cada
activo la cuenta dimensiona con la equity marcada y `a_dias()` da lo peor del día dentro del día.
Todo sintético y a mano."""

from collections.abc import Callable

import numpy as np
import pytest

from core.banco.cuenta_cartera import Barras, Operacion, ParametrosCuenta, simular_cuenta
from core.flujos.fondeo import criterio
from core.propfirm import Fase, PerfilProp, simular

H = 3600 * 10**9
DIA = 24 * H
P = ParametrosCuenta(capital=100_000.0, paso_lote=0.01, lote_min=0.01, lote_max=100.0)
VP = 100_000.0


def barras_planas(
    simbolo: str = "EURUSD",
    dias: int = 3,
    precio: float = 1.1000,
    spread: float = 0.0,
    cambios: Callable[[int], dict[str, float]] | None = None,
) -> Barras:
    """`dias` días de 24 barras H1. `cambios(i)` da, de la barra i, lo que se aparta del precio
    plano: claves bid `o`, `h`, `l`, `c` (el ask es el bid más `spread`)."""
    n = dias * 24
    cols: dict[str, np.ndarray] = {k: np.full(n, precio) for k in ("o", "h", "l", "c")}
    for i in range(n):
        for k, v in (cambios(i) if cambios else {}).items():
            cols[k][i] = v
    ts = np.arange(n, dtype=np.int64) * H
    return Barras(
        simbolo, ts, ts // DIA, cols["o"], cols["o"] + spread, cols["h"], cols["l"],
        cols["h"] + spread, cols["l"] + spread, cols["c"], cols["c"] + spread,
        np.full(n, VP),
    )  # fmt: skip


def op(
    comp: str = "a",
    simbolo: str = "EURUSD",
    direccion: int = 1,
    t_ent: int = 1 * H,
    t_sal: int = 5 * H,
    p_ent: float = 1.1000,
    p_sal: float = 1.1030,
    dist: float = 0.0020,
    riesgo: float = 0.01,
    margen_lote: float = 0.0,
    coste_lote: float = 0.0,
    vp_salida: float | None = None,
) -> Operacion:
    return Operacion(
        componente=comp, simbolo=simbolo, direccion=direccion, t_entrada=t_ent, t_salida=t_sal,
        precio_entrada=p_ent, precio_salida=p_sal, dist_stop=dist, riesgo=riesgo,
        valor_punto=VP, margen_lote=margen_lote, coste_lote=coste_lote,
        valor_punto_salida=vp_salida,
    )  # fmt: skip


# --- La prueba que pide la fase: el cierre diario no rompe, el mínimo intradía sí --------------


def _hundimiento(i: int) -> dict[str, float]:
    """Cada día, a las 05:00, el precio cae 0,0080 y a las 06:00 vuelve."""
    return {"l": 1.1000 - 0.0080} if i % 24 == 5 else {}


def _cartera_con_hundimiento_diario(dias: int = 30) -> tuple[list[Operacion], Barras]:
    # Stop de 0,0100 (el hundimiento no lo toca) y riesgo del 3 %: 3 lotes, 3.000 de riesgo.
    ops = [
        op(f"d{k}", t_ent=k * DIA + H, t_sal=k * DIA + 20 * H, p_sal=1.1005, dist=0.0100,
           riesgo=0.03)
        for k in range(dias)
    ]  # fmt: skip
    return ops, barras_planas(dias=dias + 1, cambios=_hundimiento)


PERFIL = PerfilProp(
    nombre="prueba",
    capital=100_000.0,
    fases=[Fase(objetivo_pct=8.0)],
    perdida_diaria_pct=2.0,
    perdida_total_pct=10.0,
)


def test_el_cierre_no_rompe_la_perdida_diaria_pero_el_minimo_intradia_si() -> None:
    ops, barras = _cartera_con_hundimiento_diario()
    blando = simular_cuenta(ops, P).a_dias()  # sin barras: lo peor del día es el cierre
    duro = simular_cuenta(ops, P, {"EURUSD": barras}).a_dias()
    assert (blando.minimo == 0).all()  # el cierre diario es siempre ganancia
    assert (duro.cierre > 0).all()  # ...también con barras
    assert (duro.minimo < -0.02).all()  # pero dentro del día se llega a -2,4 %
    np.testing.assert_allclose(duro.minimo, -0.024 + 0.0, atol=2e-4)

    sim_blando = simular(blando, PERFIL, simulaciones=300, semilla=1)
    sim_duro = simular(duro, PERFIL, simulaciones=300, semilla=1)
    assert sim_blando.p_violar["diaria"] == 0.0
    assert sim_duro.p_violar["diaria"] == 1.0
    assert sim_duro.p_pasar == 0.0


def test_fondeo_marca_rota_la_cartera_con_el_minimo_intradia() -> None:
    ops, barras = _cartera_con_hundimiento_diario()

    def veredicto(barras_: dict[str, Barras] | None) -> dict[str, object]:
        d = simular_cuenta(ops, P, barras_).a_dias()
        s = simular(d, PERFIL, simulaciones=300, semilla=1)
        confirmado = {
            "p_pasar": s.p_pasar, "p_violar": s.p_violar, "pago_medio": s.pago_medio,
            "coste_por_pase": s.coste_por_pase,
        }  # fmt: skip
        return criterio("robusto", False, confirmado, 0, None, PERFIL)

    assert "romper" not in veredicto(None)["motivos"]  # type: ignore[operator]
    rota = veredicto({"EURUSD": barras})
    assert rota["apta"] is False and "romper" in rota["motivos"]  # type: ignore[operator]


# --- El mínimo, el máximo y el cierre ----------------------------------------------------------


def test_minimo_del_dia_es_el_peor_de_la_barra_de_un_largo_con_su_lote() -> None:
    ops, barras = _cartera_con_hundimiento_diario(3)
    r = simular_cuenta(ops, P, {"EURUSD": barras})
    f = r.flotante
    assert f is not None
    # 3 lotes: la caída de 0,0080 a 100.000 por lote son -2.400 sobre 100.000
    assert f.minimo[0] == pytest.approx(-2400 / 100_000)
    assert f.cierre[0] == pytest.approx(0.0005 * VP * 3 / 100_000)


def test_un_corto_pierde_en_el_maximo_del_ask_con_el_diferencial() -> None:
    barras = barras_planas(cambios=lambda i: {"h": 1.1050} if i == 3 else {}, spread=0.0002, dias=2)
    corto = op(direccion=-1, p_ent=1.1000, p_sal=1.0990, dist=0.0100, riesgo=0.01)  # 1 lote
    f = simular_cuenta([corto], P, {"EURUSD": barras}).flotante
    assert f is not None
    # ask máximo 1,1052 contra una entrada de 1,1000: -0,0052 × 100.000 = -520
    assert f.minimo[0] == pytest.approx(-520 / 100_000)


def test_una_posicion_no_pasa_de_su_stop_aunque_la_mecha_lo_haga() -> None:
    # El largo sale por stop en 1,0990 (dist 0,0010), pero la mecha de esa barra llega a 1,0900.
    barras = barras_planas(cambios=lambda i: {"l": 1.0900, "c": 1.0990} if i == 3 else {}, dias=2)
    perdedor = op(t_ent=1 * H, t_sal=3 * H, p_sal=1.0990, dist=0.0010, riesgo=0.01)  # 10 lotes
    r = simular_cuenta([perdedor], P, {"EURUSD": barras})
    f = r.flotante
    assert f is not None
    assert r.aceptadas[0].lotes == pytest.approx(10.0)
    assert r.aceptadas[0].pnl == pytest.approx(-1000.0)
    assert f.minimo[0] == pytest.approx(-1000 / 100_000)  # el stop, no la mecha (-10.000)


def test_el_maximo_del_dia_es_el_mejor_de_la_barra() -> None:
    barras = barras_planas(cambios=lambda i: {"h": 1.1060} if i == 3 else {}, dias=2)
    f = simular_cuenta([op(dist=0.0100, riesgo=0.01)], P, {"EURUSD": barras}).flotante
    assert f is not None
    assert f.maximo[0] == pytest.approx(0.0060 * VP * 1 / 100_000)


def test_minimo_y_maximo_acotan_el_cierre_y_el_cero() -> None:
    rng = np.random.default_rng(3)
    n = 20 * 24
    pasos = rng.normal(0, 0.0004, n).cumsum() + 1.1
    barras = barras_planas(
        dias=20,
        cambios=lambda i: {"o": pasos[i], "h": pasos[i] + 0.0003, "l": pasos[i] - 0.0003,
                           "c": pasos[i]},
    )  # fmt: skip
    ops = [
        op(f"c{k}", t_ent=(k * 7 + 1) * H, t_sal=(k * 7 + 30) * H, p_ent=float(pasos[k * 7 + 1]),
           p_sal=float(pasos[k * 7 + 30]), dist=0.05, riesgo=0.01)
        for k in range(15)
    ]  # fmt: skip
    f = simular_cuenta(ops, P, {"EURUSD": barras}).flotante
    assert f is not None
    assert (f.minimo <= np.minimum(f.cierre, 0) + 1e-12).all()
    assert (f.maximo >= np.maximum(f.cierre, 0) - 1e-12).all()


def test_la_serie_diaria_encadena_hasta_la_equity_final() -> None:
    barras = barras_planas(dias=4, cambios=lambda i: {"c": 1.1010} if 20 <= i < 60 else {})
    largo = op(t_ent=1 * H, t_sal=70 * H, p_sal=1.1020, dist=0.0100)  # cruza tres días
    r = simular_cuenta([largo], P, {"EURUSD": barras})
    f = r.flotante
    assert f is not None and len(f.dias) == 3
    assert f.operado.all()
    np.testing.assert_allclose(np.prod(1 + f.cierre) * P.capital, r.equity_final)
    # el primer día cierra con lo flotante marcado al cierre de la barra 23 (1,1010 desde la 20)
    assert f.cierre[0] == pytest.approx(0.0010 * VP * 1 / 100_000)


def test_modo_cierre_marca_como_la_equity_del_motor() -> None:
    barras = barras_planas(cambios=lambda i: {"l": 1.0950} if i == 4 else {}, dias=2)
    ops = [op(dist=0.0100, riesgo=0.01)]
    peor = simular_cuenta(ops, P, {"EURUSD": barras}).flotante
    cierre = simular_cuenta(
        ops, ParametrosCuenta(100_000.0, modo_peor="cierre"), {"EURUSD": barras}
    ).flotante
    assert peor is not None and cierre is not None
    assert peor.minimo[0] == pytest.approx(-0.0050 * VP / 100_000)
    assert cierre.minimo[0] == 0.0  # el motor ve el cierre de cada barra: sin la mecha
    assert cierre.cierre[0] == pytest.approx(peor.cierre[0])


# --- Dimensionar con la equity marcada ---------------------------------------------------------


def test_el_lote_sale_de_la_equity_marcada_con_lo_flotante() -> None:
    # `a` abre en 1,1000 y a las 3:00 pierde 0,0050 (-5.000 con 10 lotes); `b` entra a esa hora.
    barras = {
        "EURUSD": barras_planas(cambios=lambda i: {"o": 1.0950} if i >= 3 else {}, dias=1),
        "GBPUSD": barras_planas("GBPUSD", dias=1),
    }
    a = op("a", t_ent=1 * H, t_sal=10 * H, dist=0.0100, riesgo=0.10, p_sal=1.0950)  # 10 lotes
    b = op("b", simbolo="GBPUSD", t_ent=3 * H, t_sal=6 * H, dist=0.0100)
    marcada = simular_cuenta([a, b], P, barras)
    realizada = simular_cuenta([a, b], P)
    assert marcada.aceptadas[0].lotes == pytest.approx(10.0)
    assert realizada.aceptadas[1].lotes == pytest.approx(1.0)  # 1.000 / (0,01 × 100.000)
    assert marcada.aceptadas[1].lotes == pytest.approx(0.95)  # 950 / 1.000: equity 95.000


def test_el_margen_se_compara_con_la_equity_marcada() -> None:
    barras = {
        "EURUSD": barras_planas(cambios=lambda i: {"o": 1.0950} if i >= 3 else {}, dias=1),
        "GBPUSD": barras_planas("GBPUSD", dias=1),
    }
    p = ParametrosCuenta(100_000.0, 0.01, 0.01, 100.0, margen_max=0.5)
    a = op("a", t_ent=1 * H, t_sal=10 * H, dist=0.0100, riesgo=0.10, p_sal=1.0950,
           margen_lote=3000.0)  # fmt: skip
    b = op("b", simbolo="GBPUSD", t_ent=3 * H, t_sal=6 * H, dist=0.0100, margen_lote=20_000.0,
           riesgo=0.01)  # fmt: skip
    # margen usado 30.000; b pide 20.000 por lote × 0,95 = 19.000: 49.000 en total.
    assert len(simular_cuenta([a, b], p).aceptadas) == 2  # equity realizada 100.000 (tope 50.000)
    con = simular_cuenta([a, b], p, barras)  # equity marcada 95.000 (tope 47.500)
    assert [x.componente for x in con.aceptadas] == ["a"] and con.rechazadas == {"margen": 1}


def test_lo_que_pasa_en_las_barras_futuras_no_cambia_lo_decidido_antes() -> None:
    base = barras_planas(dias=4, cambios=lambda i: {"o": 1.0990} if i >= 30 else {})
    otras = barras_planas(
        dias=4, cambios=lambda i: {"o": 1.0990} if 30 <= i < 50 else ({"o": 0.5} if i >= 50 else {})
    )
    a = op("a", t_ent=1 * H, t_sal=60 * H, dist=0.0100, riesgo=0.05)
    b = op("b", simbolo="GBPUSD", t_ent=40 * H, t_sal=45 * H, dist=0.0100)
    gb = barras_planas("GBPUSD", dias=4)
    x = simular_cuenta([a, b], P, {"EURUSD": base, "GBPUSD": gb})
    y = simular_cuenta([a, b], P, {"EURUSD": otras, "GBPUSD": gb})
    assert [t.lotes for t in x.aceptadas][:2] == [t.lotes for t in y.aceptadas][:2]


# --- Resto -------------------------------------------------------------------------------------


def test_valor_punto_de_salida_distinto_del_de_entrada() -> None:
    barras = barras_planas(dias=1)
    r = simular_cuenta([op(vp_salida=110_000.0)], P, {"EURUSD": barras})
    assert r.aceptadas[0].pnl == pytest.approx(5 * 0.003 * 110_000)


def test_simbolo_sin_barras_se_avisa_y_no_flota() -> None:
    barras = {"EURUSD": barras_planas(dias=1)}
    r = simular_cuenta([op("a"), op("b", simbolo="GBPUSD")], P, barras)
    assert any("GBPUSD" in a for a in r.avisos)
    assert r.flotante is not None


def test_determinista_y_no_depende_del_orden_con_barras() -> None:
    ops, barras = _cartera_con_hundimiento_diario(10)
    a = simular_cuenta(ops, P, {"EURUSD": barras})
    b = simular_cuenta(list(reversed(ops)), P, {"EURUSD": barras})
    assert a.flotante is not None and b.flotante is not None
    np.testing.assert_array_equal(a.flotante.minimo, b.flotante.minimo)
    np.testing.assert_array_equal(a.flotante.cierre, b.flotante.cierre)


def test_barras_con_ts_desordenado_o_columna_corta_fallan() -> None:
    b = barras_planas(dias=1)
    with pytest.raises(ValueError, match="orden"):
        Barras(b.simbolo, b.ts[::-1], b.dia, b.o_bid, b.o_ask, b.hi_bid, b.lo_bid, b.hi_ask,
               b.lo_ask, b.c_bid, b.c_ask, b.valor_punto)  # fmt: skip
    with pytest.raises(ValueError, match="longitud"):
        Barras(b.simbolo, b.ts, b.dia[:-1], b.o_bid, b.o_ask, b.hi_bid, b.lo_bid, b.hi_ask,
               b.lo_ask, b.c_bid, b.c_ask, b.valor_punto)  # fmt: skip


def test_una_salida_en_la_apertura_siguiente_aun_flota_al_cierre_de_la_barra() -> None:
    """Sale por tiempo a las 00:00 del día 1: el día 0 cierra con lo flotante a 1,1010, y lo que
    falta hasta 1,1030 (la apertura del día 1) cuenta el día 1."""
    barras = barras_planas(dias=2, cambios=lambda i: {"c": 1.1010} if 20 <= i < 24 else {})
    largo = op(t_ent=1 * H, t_sal=24 * H, p_sal=1.1030, dist=0.0100)  # 1 lote
    f = simular_cuenta([largo], P, {"EURUSD": barras}).flotante
    assert f is not None and len(f.dias) == 2
    assert f.cierre[0] == pytest.approx(0.0010 * VP / 100_000)
    assert f.cierre[1] == pytest.approx(0.0020 * VP / (100_000 + 100))
