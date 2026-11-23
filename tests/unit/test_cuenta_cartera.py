"""La cartera como una cuenta (ADR-0063, fase 17 paso 6): capital y margen compartidos, redondeo
de lote y sin largo y corto a la vez en el mismo activo. Operaciones a mano, números exactos."""

from typing import Any

import numpy as np
import pytest

from core.banco.cuenta_cartera import Operacion, ParametrosCuenta, simular_cuenta
from core.propfirm import Dias

H = 3600 * 10**9
DIA = 24 * H
P = ParametrosCuenta(capital=100_000.0, paso_lote=0.01, lote_min=0.01, lote_max=100.0)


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
) -> Operacion:
    return Operacion(
        componente=comp, simbolo=simbolo, direccion=direccion, t_entrada=t_ent, t_salida=t_sal,
        precio_entrada=p_ent, precio_salida=p_sal, dist_stop=dist, riesgo=riesgo,
        valor_punto=100_000.0, margen_lote=margen_lote, coste_lote=coste_lote,
    )  # fmt: skip


def test_lote_exacto_y_resultado() -> None:
    # riesgo 1 % de 100.000 = 1.000; stop de 0,0020 a 100.000 por unidad y lote = 200 por lote
    r = simular_cuenta([op(coste_lote=7.0)], P)
    assert [a.lotes for a in r.aceptadas] == [5.0]
    assert r.aceptadas[0].pnl == pytest.approx(5 * (0.003 * 100_000 - 7.0))
    assert r.equity_final == pytest.approx(100_000 + 1465.0)


def test_redondeo_de_lote_hacia_abajo_al_paso() -> None:
    r = simular_cuenta([op(dist=0.0030)], P)  # 1.000 / 300 = 3,3333 lotes
    assert r.aceptadas[0].lotes == pytest.approx(3.33)
    r2 = simular_cuenta([op(dist=0.0030)], ParametrosCuenta(100_000.0, 0.5, 0.5, 100.0))
    assert r2.aceptadas[0].lotes == pytest.approx(3.0)


def test_lote_minimo_rechaza_o_sube_segun_el_parametro() -> None:
    chico = op(riesgo=0.00001)  # 1 dólar de riesgo: 0,005 lotes
    r = simular_cuenta([chico], P)
    assert r.aceptadas == [] and r.rechazadas == {"lote_minimo": 1}
    sube = ParametrosCuenta(100_000.0, 0.01, 0.01, 100.0, subir_al_minimo=True)
    r2 = simular_cuenta([chico], sube)
    assert [a.lotes for a in r2.aceptadas] == [0.01]


def test_lote_maximo_recorta() -> None:
    r = simular_cuenta([op(dist=0.0001)], ParametrosCuenta(100_000.0, 0.01, 0.01, 20.0))
    assert r.aceptadas[0].lotes == 20.0


def test_sin_cobertura_en_el_mismo_activo() -> None:
    largo = op("a", direccion=1, t_ent=1 * H, t_sal=10 * H)
    corto = op("b", direccion=-1, t_ent=3 * H, t_sal=8 * H, p_sal=1.0970)
    r = simular_cuenta([largo, corto], P)
    assert [a.componente for a in r.aceptadas] == ["a"]
    assert r.rechazadas == {"cobertura": 1}


def test_cobertura_no_aplica_si_no_se_solapan_ni_a_otro_activo() -> None:
    uno = op("a", direccion=1, t_ent=1 * H, t_sal=3 * H)
    luego = op("b", direccion=-1, t_ent=3 * H, t_sal=6 * H)  # entra cuando la otra sale
    otro = op("c", simbolo="GBPUSD", direccion=-1, t_ent=2 * H, t_sal=5 * H)
    r = simular_cuenta([uno, luego, otro], P)
    assert sorted(a.componente for a in r.aceptadas) == ["a", "b", "c"]


def test_mismo_sentido_en_el_mismo_activo_si_se_permite() -> None:
    r = simular_cuenta([op("a", t_sal=9 * H), op("b", t_ent=2 * H, t_sal=9 * H)], P)
    assert len(r.aceptadas) == 2


def test_margen_compartido_entre_componentes() -> None:
    p = ParametrosCuenta(100_000.0, 0.01, 0.01, 100.0, margen_max=0.5)  # hasta 50.000 de margen
    # 5 lotes cada una a 5.000 por lote = 25.000 de margen por operación
    a = op("a", simbolo="EURUSD", margen_lote=5000.0, t_sal=9 * H)
    b = op("b", simbolo="GBPUSD", margen_lote=5000.0, t_ent=2 * H, t_sal=9 * H)
    c = op("c", simbolo="AUDUSD", margen_lote=5000.0, t_ent=3 * H, t_sal=9 * H)
    d = op("d", simbolo="NZDUSD", margen_lote=5000.0, t_ent=10 * H, t_sal=12 * H)  # ya libre
    r = simular_cuenta([a, b, c, d], p)
    assert [x.componente for x in r.aceptadas] == ["a", "b", "d"]
    assert r.rechazadas == {"margen": 1}


def test_margen_se_libera_cuando_sale_en_el_mismo_instante() -> None:
    p = ParametrosCuenta(100_000.0, 0.01, 0.01, 100.0, margen_max=0.3)
    a = op("a", margen_lote=5000.0, t_ent=1 * H, t_sal=4 * H)
    b = op("b", simbolo="GBPUSD", margen_lote=5000.0, t_ent=4 * H, t_sal=6 * H)
    assert len(simular_cuenta([a, b], p).aceptadas) == 2


def test_capital_compartido_el_lote_sale_de_la_equity_realizada() -> None:
    perdida = op("a", t_ent=1 * H, t_sal=2 * H, p_sal=1.0980)  # pierde un stop: -1.000
    luego = op("b", simbolo="GBPUSD", t_ent=3 * H, t_sal=4 * H)
    r = simular_cuenta([perdida, luego], P)
    assert r.aceptadas[0].pnl == pytest.approx(-1000.0)
    assert r.aceptadas[1].lotes == pytest.approx(4.95)  # 990 / 200


def test_equity_agotada_no_abre_mas() -> None:
    desastre = op("a", t_ent=1 * H, t_sal=2 * H, p_sal=1.0, riesgo=0.5)
    luego = op("b", simbolo="GBPUSD", t_ent=3 * H, t_sal=4 * H)
    r = simular_cuenta([desastre, luego], ParametrosCuenta(10_000.0, 0.01, 0.01, 1000.0))
    assert [a.componente for a in r.aceptadas] == ["a"]
    assert r.rechazadas == {"sin_capital": 1}


def test_retornos_diarios_sobre_la_equity_de_inicio_de_dia() -> None:
    d0 = op("a", t_ent=1 * H, t_sal=5 * H)  # +1.500 el día 0
    d1 = op("b", simbolo="GBPUSD", t_ent=DIA + H, t_sal=DIA + 5 * H, p_sal=1.0980)  # día 1
    r = simular_cuenta([d0, d1], P)
    np.testing.assert_array_equal(r.dias, [0, 1])
    assert r.rend[0] == pytest.approx(0.015)
    assert r.aceptadas[1].lotes == pytest.approx(5.07)  # 1.015 / 200 = 5,075, hacia abajo
    assert r.rend[1] == pytest.approx(r.aceptadas[1].pnl / 101_500.0)


def test_a_dias_para_la_simulacion_de_fondeo() -> None:
    r = simular_cuenta([op("a"), op("b", simbolo="GBPUSD", t_ent=DIA + H, t_sal=DIA + 2 * H)], P)
    d = r.a_dias()
    assert isinstance(d, Dias) and d.n == 2 and d.capital == 100_000.0
    np.testing.assert_allclose(d.cierre, r.rend)
    assert (d.minimo <= 0).all() and (d.maximo >= 0).all()


# --- Determinismo y nada de futuro -------------------------------------------------------------


def _mezcla(n: int, semilla: int) -> list[Operacion]:
    rng = np.random.default_rng(semilla)
    out = []
    for k in range(n):
        t = int(rng.integers(0, 200)) * H
        out.append(
            op(
                f"c{k % 6}", simbolo=("EURUSD", "GBPUSD", "USDJPY")[k % 3],
                direccion=int(rng.choice([-1, 1])), t_ent=t, t_sal=t + int(rng.integers(1, 30)) * H,
                p_sal=1.1 + float(rng.normal(0, 0.004)), margen_lote=2000.0,
            )
        )  # fmt: skip
    return out


def _clave(r: Any, corte: int | None = None) -> list[tuple[str, int, float]]:
    return [
        (x.componente, x.t_entrada, x.lotes)
        for x in r.aceptadas
        if corte is None or x.t_entrada < corte
    ]


def test_determinista_y_no_depende_del_orden_de_la_lista() -> None:
    ops = _mezcla(60, 1)
    a = simular_cuenta(ops, P)
    b = simular_cuenta(list(reversed(ops)), P)
    assert _clave(a) == _clave(b)
    assert a.equity_final == b.equity_final


def test_lo_que_pasa_despues_no_cambia_lo_decidido_antes() -> None:
    ops = _mezcla(60, 2)
    corte = 100 * H
    antes = [o for o in ops if o.t_entrada < corte]
    futuro_raro = [o for o in ops if o.t_entrada >= corte]
    futuro_otro = [
        op(f"z{k}", simbolo="EURUSD", direccion=1 if k % 2 else -1, t_ent=corte + (k + 1) * H,
           t_sal=corte + (k + 40) * H, p_sal=0.5, riesgo=0.3)
        for k in range(20)
    ]  # fmt: skip
    a = simular_cuenta(antes + futuro_raro, P)
    b = simular_cuenta(antes + futuro_otro, P)
    assert _clave(a, corte) == _clave(b, corte)
    assert len(_clave(a, corte)) > 5


def test_operacion_invalida() -> None:
    with pytest.raises(ValueError, match="stop"):
        simular_cuenta([op(dist=0.0)], P)
    with pytest.raises(ValueError, match="salida"):
        simular_cuenta([op(t_ent=5 * H, t_sal=2 * H)], P)
