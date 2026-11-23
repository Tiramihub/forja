"""El contraste por bloques, el nulo barajado, la función que planta el efecto y la calibración de
la cadena (fase 17, plan §5 y §6, paso 6). Series sintéticas, semillas fijas; el p-valor con efecto
0 tiene que ser ~uniforme y con un efecto grande tiene que detectarse."""

import numpy as np
import pytest
from scipy import stats

from core.banco import contraste_cartera as cc
from core.campana.medir import Tramos

SQ252 = np.sqrt(252.0)


def _par(semilla: int, n: int = 500, efecto: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """Cartera y referencia con ruido propio y un ruido común; el efecto es un Sharpe anual
    plantado en la cartera."""
    rng = np.random.default_rng(semilla)
    comun = rng.normal(0, 0.01, n)
    ref = comun + rng.normal(0, 0.005, n)
    car = comun + rng.normal(0, 0.005, n)
    return cc.plantar_efecto(car, efecto), ref


def _p(semilla: int, efecto: float = 0.0, remuestreos: int = 499) -> float:
    car, ref = _par(semilla, efecto=efecto)
    return cc.contraste_bloques(car - ref, remuestreos=remuestreos, semilla=semilla + 10_000).p


# --- Plantar un efecto -------------------------------------------------------------------------


def test_plantar_efecto_suma_la_deriva_del_sharpe_pedido() -> None:
    r = np.random.default_rng(0).normal(0, 0.01, 1000)
    out = cc.plantar_efecto(r, 1.5)
    assert out is not r
    deriva = float(np.mean(out - r))
    assert deriva == pytest.approx(1.5 / SQ252 * float(np.std(r, ddof=1)))
    np.testing.assert_allclose(out - r, deriva)  # una deriva constante: nada más cambia


def test_plantar_efecto_cero_devuelve_una_copia_igual() -> None:
    r = np.random.default_rng(0).normal(0, 0.01, 100)
    out = cc.plantar_efecto(r, 0.0)
    assert out is not r
    np.testing.assert_array_equal(out, r)


def test_plantar_efecto_no_mira_el_futuro() -> None:
    """La deriva se calcula con la volatilidad del tramo dado, que es parámetro: con `vol` fija,
    cada día solo depende de sí mismo; el prefijo no cambia aunque cambie lo posterior."""
    rng = np.random.default_rng(1)
    r = rng.normal(0, 0.01, 300)
    r2 = r.copy()
    r2[200:] = rng.normal(0, 0.5, 100)
    a = cc.plantar_efecto(r, 1.0, vol=0.01)
    b = cc.plantar_efecto(r2, 1.0, vol=0.01)
    np.testing.assert_array_equal(a[:200], b[:200])


# --- El contraste por bloques ------------------------------------------------------------------


def test_bloques_son_tiras_de_dias_seguidos() -> None:
    rng = np.random.default_rng(0)
    idx = cc.indices_de_bloques(100, 10, 50, rng)
    assert idx.shape == (50, 100)
    por_bloque = idx.reshape(50, 10, 10)
    assert (np.diff(por_bloque, axis=2) == 1).all()
    assert idx.min() >= 0 and idx.max() < 100


def test_contraste_determinista_con_la_misma_semilla() -> None:
    car, ref = _par(3, efecto=0.5)
    a = cc.contraste_bloques(car - ref, remuestreos=999, semilla=7)
    b = cc.contraste_bloques(car - ref, remuestreos=999, semilla=7)
    c = cc.contraste_bloques(car - ref, remuestreos=999, semilla=8)
    assert a == b
    assert a.p != c.p or a.p in (0.001, 1.0)
    assert a.semilla == 7 and a.bloque == 10 and a.remuestreos == 999


def test_contraste_detecta_un_efecto_grande() -> None:
    assert _p(5, efecto=4.0, remuestreos=999) < 0.01


def test_contraste_a_una_cola() -> None:
    # una cartera peor que su referencia no «gana»: p cerca de 1, no cerca de 0
    assert _p(5, efecto=-4.0, remuestreos=999) > 0.99


def test_p_es_aproximadamente_uniforme_sin_efecto() -> None:
    ps = np.array([_p(s) for s in range(200)])
    assert stats.kstest(ps, "uniform").pvalue > 0.01
    assert 0.02 < (ps < 0.05).mean() < 0.10  # error de tipo I cerca del 5 %


def test_contraste_con_diez_mil_remuestreos_por_defecto() -> None:
    assert cc.REMUESTREOS == 10_000 and cc.BLOQUE == 10
    car, ref = _par(9, n=250, efecto=1.0)
    r = cc.contraste_bloques(car - ref, semilla=1)
    assert r.remuestreos == 10_000
    assert 0.0 < r.p <= 1.0


def test_contraste_de_cartera_alinea_por_dia() -> None:
    car, ref = _par(4, n=300, efecto=2.0)
    dias_c = np.arange(300)
    dias_r = np.arange(50, 350)  # 250 días en común
    r = cc.contraste_cartera(dias_c, car, dias_r, ref, remuestreos=499, semilla=1)
    assert r.n == 250
    directa = cc.contraste_bloques(car[50:] - ref[:250], remuestreos=499, semilla=1)
    assert r.p == directa.p


def test_contraste_pide_dias_suficientes() -> None:
    with pytest.raises(ValueError, match="días"):
        cc.contraste_bloques(np.zeros(15), remuestreos=99, semilla=0)


# --- El nulo barajado --------------------------------------------------------------------------


def test_nulo_barajado_conserva_la_suma_y_cambia_los_papeles() -> None:
    car, ref = _par(2, efecto=3.0)
    c2, r2 = cc.nulo_barajado(car, ref, semilla=5)
    np.testing.assert_allclose(c2 + r2, car + ref)
    assert not np.array_equal(c2, car)
    c3, r3 = cc.nulo_barajado(car, ref, semilla=5)
    np.testing.assert_array_equal(c2, c3)
    np.testing.assert_array_equal(r2, r3)


def test_nulo_barajado_da_p_uniforme_aunque_haya_efecto_real() -> None:
    ps = []
    for s in range(200):
        car, ref = _par(s, efecto=3.0)
        c2, r2 = cc.nulo_barajado(car, ref, semilla=s)
        ps.append(cc.contraste_bloques(c2 - r2, remuestreos=499, semilla=s + 1).p)
    assert stats.kstest(ps, "uniform").pvalue > 0.01


def test_barajar_senal_conserva_encendidos_por_hora_y_es_determinista() -> None:
    n = 24 * 60
    hora = np.arange(n) % 24
    rng = np.random.default_rng(0)
    real = np.zeros(n, bool)
    real[rng.choice(n, 40, replace=False)] = True
    real[1:] &= ~real[:-1]  # sin dos seguidas
    t = Tramos(np.arange(n) < 900, np.arange(n) >= 900, 900)
    a = cc.barajar_senal(real, hora, t, semilla=3)
    b = cc.barajar_senal(real, hora, t, semilla=3)
    np.testing.assert_array_equal(a, b)
    assert not np.array_equal(a, real)
    for h in range(24):
        assert int((a & (hora == h) & t.descubrimiento).sum()) == int(
            (real & (hora == h) & t.descubrimiento).sum()
        )


# --- Potencia y calibración de la cadena -------------------------------------------------------


def test_potencia_sube_con_el_efecto() -> None:
    tabla = cc.potencia([0.0, 1.0, 4.0], repeticiones=60, semilla=1, remuestreos=299, alfa=0.05)
    assert tabla[0.0] < 0.15
    assert tabla[4.0] > 0.95
    assert tabla[0.0] <= tabla[1.0] <= tabla[4.0]


def test_calibracion_sin_ventaja_da_p_uniforme_y_es_determinista() -> None:
    kw = {"semillas": range(60), "remuestreos": 199, "n_candidatas": 20, "dias_desc": 500,
          "dias_conf": 400}  # fmt: skip
    a = cc.calibrar_sin_ventaja(**kw)
    b = cc.calibrar_sin_ventaja(**kw)
    assert a.p == b.p
    assert len(a.p) == 60
    assert a.ks_p > 0.01
    assert a.pasa


def test_calibracion_con_ventaja_tabla_sube_con_el_efecto() -> None:
    t = cc.calibrar_con_ventaja(
        [0.6, 1.0, 1.5], semillas=range(8), remuestreos=199, n_candidatas=30, n_plantadas=10,
        dias_desc=750, dias_conf=500,
    )  # fmt: skip
    assert [f.efecto for f in t] == [0.6, 1.0, 1.5]
    sharpes = [f.sharpe_medio for f in t]
    assert sharpes[0] < sharpes[1] < sharpes[2]
    assert all(f.elegidas_medias > 0 for f in t)
    assert t[2].plantadas_elegidas_medias >= t[0].plantadas_elegidas_medias
    assert t[2].p_mediana < t[0].p_mediana


def test_la_cadena_no_usa_la_confirmacion_para_elegir() -> None:
    u1 = cc.universo_sintetico(1, n_candidatas=20, n_plantadas=5, efecto=1.0,
                               dias_desc=500, dias_conf=300)  # fmt: skip
    u2 = cc.universo_sintetico(1, n_candidatas=20, n_plantadas=5, efecto=1.0,
                               dias_desc=500, dias_conf=300)  # fmt: skip
    # mismo descubrimiento, confirmación distinta: la selección es la misma
    from dataclasses import replace

    u2 = [
        replace(c, rend_conf=np.random.default_rng(99 + i).normal(0, 0.05, len(c.rend_conf)))
        for i, c in enumerate(u2)
    ]
    a = cc.cadena(u1, vol_objetivo=0.01, remuestreos=99, semilla=0)
    b = cc.cadena(u2, vol_objetivo=0.01, remuestreos=99, semilla=0)
    assert [c.id for c in a.elegidas] == [c.id for c in b.elegidas]
    np.testing.assert_array_equal(a.factores, b.factores)
