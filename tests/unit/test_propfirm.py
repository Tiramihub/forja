"""Módulo prop firm (plan de la fase 6, §1): días operados, cada regla con casos a mano y la
simulación sobre una estrategia de probabilidad conocida."""

import numpy as np
import pytest

from core.propfirm import Dias, Fase, PerfilProp, ajustar, dias_de, mejor, simular

CAP = 10_000.0


def perfil(**cambios: object) -> PerfilProp:
    base: dict[str, object] = {
        "nombre": "prueba",
        "capital": CAP,
        "fases": [Fase(objetivo_pct=10.0)],
        "perdida_diaria_pct": 5.0,
        "perdida_total_pct": 10.0,
    }
    base.update(cambios)
    return PerfilProp(**base)  # type: ignore[arg-type]


def dias(
    cierre: list[float], minimo: list[float] | None = None, maximo: list[float] | None = None
) -> Dias:
    """Días en dinero sobre el capital inicial, pasados a fracción (como los da `dias_de`)."""
    n = len(cierre)
    return Dias(
        np.array(cierre) / CAP,
        np.array(minimo or [min(c, 0.0) for c in cierre]) / CAP,
        np.array(maximo or [max(c, 0.0) for c in cierre]) / CAP,
        np.ones(n, bool),
        CAP,
    )


def test_dias_de_agrupa_la_equity_por_dia() -> None:
    equity = np.array([10_000, 9_900, 10_100, 10_100, 10_300, 10_050.0])
    dia = np.array([1, 1, 1, 2, 2, 2])
    d = dias_de(equity, dia, np.array([1, 0, 0, 0, 1, 0], bool), CAP)
    np.testing.assert_allclose(d.cierre, [100 / 10_000, -50 / 10_100])
    np.testing.assert_allclose(d.minimo, [-100 / 10_000, -50 / 10_100])
    np.testing.assert_allclose(d.maximo, [100 / 10_000, 200 / 10_100])
    assert d.operado.tolist() == [True, True]


def test_gana_un_uno_por_ciento_al_dia_pasa_en_diez_dias() -> None:
    r = simular(dias([100.0] * 30), perfil(), simulaciones=200)
    assert r.p_pasar == 1.0 and r.dias_pasar["mediana"] == 10


def test_perdida_diaria() -> None:
    """Un día que en algún momento cae un 6 % viola la pérdida diaria del 5 %."""
    d = dias([50.0] * 29 + [-100.0], minimo=[0.0] * 29 + [-600.0])
    r = simular(d, perfil(perdida_total_pct=0.0), simulaciones=500, bloque=1)
    assert r.p_violar["diaria"] > 0.2 and r.p_violar["total"] == 0


def test_perdida_total_fija_y_con_trailing() -> None:
    """Sube un 9 %, baja un 12 % desde ahí y sube hasta el objetivo. Con la pérdida fija (suelo en
    9.000) pasa; con trailing al cierre, el suelo sube a 9.900 y salta en la bajada."""
    patron = [300.0] * 3 + [-300.0] * 4 + [300.0] * 5
    d = dias(patron * 2)
    kw = {"perdida_diaria_pct": 0.0}
    fija = simular(d, perfil(**kw), simulaciones=20, bloque=24)
    trailing = simular(d, perfil(total_tipo="trailing_cierre", **kw), simulaciones=20, bloque=24)
    assert fija.p_pasar == 1.0
    assert trailing.p_violar["total"] == 1.0


def test_consistencia() -> None:
    """Un día de +10 % pasaría el objetivo, pero con la regla del 40 % hace falta repartirlo."""
    d = dias([1000.0] + [10.0] * 29)
    sin = simular(d, perfil(), simulaciones=300, bloque=1)
    con = simular(d, perfil(consistencia_pct=40.0), simulaciones=300, bloque=1)
    assert con.dias_pasar["mediana"] > sin.dias_pasar["mediana"]


def test_paseo_aleatorio_simetrico() -> None:
    """Días de ±1 % al azar, objetivo +10 % y pérdida total del 10 % (sin regla diaria): la ruina
    del jugador simétrica da 1/2 a cada lado."""
    rng = np.random.default_rng(1)
    d = dias(list(rng.permutation([-100.0, 100.0] * 1000)))  # sin deriva
    r = simular(d, perfil(perdida_diaria_pct=0.0), simulaciones=4000, bloque=1)
    assert abs(r.p_pasar - r.p_violar["total"]) < 0.05
    assert r.p_pasar + r.p_violar["total"] + r.p_sin_terminar == pytest.approx(1.0)


def test_tiempo_y_coste_por_pase() -> None:
    """Con 0,5 % al día no llega al 10 % en 14 días de calendario (10 del bróker)."""
    d = dias([50.0] * 30)
    r = simular(
        d, perfil(fases=[Fase(objetivo_pct=10.0, dias_max=14)], tarifa=100.0), simulaciones=100
    )
    assert r.p_violar["tiempo"] == 1.0 and r.coste_por_pase is None
    r2 = simular(d, perfil(tarifa=100.0), simulaciones=100)
    assert r2.p_pasar == 1.0 and r2.coste_por_pase == pytest.approx(100.0)


def test_el_ajuste_compara_riesgos_con_la_misma_semilla() -> None:
    rng = np.random.default_rng(3)
    d = dias(list(rng.normal(20.0, 150.0, 400)))
    rs = ajustar(d, perfil(), [0.5, 1.0, 2.0, 4.0], simulaciones=1000)
    assert [r.factor_riesgo for r in rs] == [0.5, 1.0, 2.0, 4.0]
    m = mejor(rs)
    assert m.p_pasar == max(r.p_pasar for r in rs)
    # Determinista: misma entrada, mismo resultado.
    assert (
        simular(d, perfil(), simulaciones=500).p_pasar
        == simular(d, perfil(), simulaciones=500).p_pasar
    )


def test_dos_fases_y_cuenta_financiada() -> None:
    d = dias([100.0] * 60)
    r = simular(d, perfil(fases=[Fase(objetivo_pct=8.0), Fase(objetivo_pct=5.0)], reparto_pct=80.0),
                simulaciones=100)  # fmt: skip
    assert r.p_pasar == 1.0 and r.dias_pasar["mediana"] == 8 + 5
    # Financiada: 30 días de calendario son 21 del bróker a +1 % compuesto, por el 80 %.
    assert r.pago_medio == pytest.approx(CAP * (1.01**21 - 1) * 0.8)


def test_el_perfil_necesita_una_regla_de_perdida() -> None:
    with pytest.raises(ValueError, match="regla de pérdida"):
        perfil(perdida_diaria_pct=0.0, perdida_total_pct=0.0)
