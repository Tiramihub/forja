"""La selección mecánica de la cartera y el riesgo igualado (fase 17, plan §4, ADR-0063, paso 6).
Todo con series sintéticas: nada de datos reales."""

import numpy as np
import pytest

from core.banco import cartera_spot as cs
from core.banco.cartera_spot import Candidata, seleccionar


def _rend(semilla: int, n: int = 400, sigma: float = 0.01) -> np.ndarray:
    return np.random.default_rng(semilla).normal(0.0, sigma, n)


def _cand(
    id_: str,
    semilla: int,
    *,
    simbolo: str = "EURUSD",
    lado: str = "largo",
    familia: str = "canal",
    sharpes: tuple[float, float] = (1.0, 1.0),
    n: int = 400,
    sigma: float = 0.01,
    dias: np.ndarray | None = None,
    rend: np.ndarray | None = None,
) -> Candidata:
    d = np.arange(n) if dias is None else dias
    r = _rend(semilla, len(d), sigma) if rend is None else rend
    return Candidata(
        id=id_, simbolo=simbolo, lado=lado, familia=familia,  # type: ignore[arg-type]
        sharpe_a=sharpes[0], sharpe_b=sharpes[1], dias=d, rend=r,
        posicion=np.ones(len(d), bool),
    )  # fmt: skip


# --- Exposición por divisa ---------------------------------------------------------------------


def test_exposicion_por_divisa() -> None:
    assert cs.exposicion("EURUSD", "largo") == {"EUR": 1, "USD": -1}
    assert cs.exposicion("EURUSD", "corto") == {"EUR": -1, "USD": 1}
    assert cs.exposicion("USDJPY", "largo") == {"USD": 1, "JPY": -1}
    assert cs.exposicion("XAUUSD", "largo") == {"XAU": 1, "USD": -1}


# --- Correlación con signo ---------------------------------------------------------------------


def test_correlacion_identicas_y_opuestas() -> None:
    a = _cand("a", 1)
    assert cs.correlacion(a, a) == pytest.approx(1.0)
    b = _cand("b", 1, rend=-a.rend)
    assert cs.correlacion(a, b) == pytest.approx(-1.0)


def test_correlacion_usa_solo_los_dias_con_posicion_de_alguna() -> None:
    n = 400
    base = _rend(7, n)
    otra = _rend(8, n)
    pos = np.zeros(n, bool)
    pos[:200] = True
    # Fuera de los días con posición las dos series son idénticas (correlación espuria alta);
    # dentro, independientes: medida solo con los días activos, la correlación es ~0.
    ra, rb = base.copy(), base.copy()
    rb[:200] = otra[:200]
    a = Candidata("a", "EURUSD", "largo", "canal", 1, 1, np.arange(n), ra, pos)
    b = Candidata("b", "GBPUSD", "largo", "canal", 1, 1, np.arange(n), rb, pos)
    assert abs(cs.correlacion(a, b)) < 0.2
    assert np.corrcoef(ra, rb)[0, 1] > 0.4  # con todos los días, sí engañaría


def test_menos_de_60_dias_comunes_se_toma_como_alta() -> None:
    a = _cand("a", 1, n=100)
    b = _cand("b", 2, dias=np.arange(50, 150))  # 50 días comunes
    assert cs.correlacion(a, b) == 1.0
    assert cs.correlacion(a, _cand("c", 3, dias=np.arange(500, 700))) == 1.0  # ninguno


def test_serie_constante_se_toma_como_alta() -> None:
    a = _cand("a", 1)
    b = _cand("b", 2, rend=np.zeros(400))
    assert cs.correlacion(a, b) == 1.0


# --- Selección ---------------------------------------------------------------------------------


def test_ordena_por_el_minimo_de_las_dos_mitades() -> None:
    a = _cand("a", 1, simbolo="EURUSD", sharpes=(2.0, 0.5))  # mínimo 0,5
    b = _cand("b", 2, simbolo="GBPUSD", sharpes=(0.9, 0.8))  # mínimo 0,8
    assert [c.id for c in seleccionar([a, b])] == ["b", "a"]


def test_rechaza_la_correlacionada_y_acepta_la_independiente() -> None:
    a = _cand("a", 1, simbolo="EURUSD", sharpes=(1.5, 1.5))
    copia = _cand("copia", 1, simbolo="GBPUSD", sharpes=(1.2, 1.2))  # mismos rendimientos
    indep = _cand("indep", 5, simbolo="AUDUSD", sharpes=(1.0, 1.0))
    assert [c.id for c in seleccionar([a, copia, indep])] == ["a", "indep"]


def test_no_repite_activo_lado_y_familia() -> None:
    a = _cand("a", 1, sharpes=(1.5, 1.5))
    mismo = _cand("mismo", 2, sharpes=(1.4, 1.4))  # mismo activo, lado y familia
    otra_familia = _cand("fam", 3, familia="momento", sharpes=(1.3, 1.3))
    otro_lado = _cand("lado", 4, lado="corto", sharpes=(1.2, 1.2))
    otro_activo = _cand("act", 5, simbolo="GBPUSD", sharpes=(1.1, 1.1))
    out = [c.id for c in seleccionar([a, mismo, otra_familia, otro_lado, otro_activo])]
    assert out == ["a", "fam", "lado", "act"]


def test_exposicion_neta_por_divisa_no_pasa_de_3() -> None:
    # Cuatro largos de dólar: USDJPY, USDCHF, USDCAD largos y EURUSD corto. El cuarto sobra; el
    # quinto es corto de dólar y baja la exposición neta, así que entra.
    cands = [
        _cand("jpy", 1, simbolo="USDJPY", sharpes=(1.9, 1.9)),
        _cand("chf", 2, simbolo="USDCHF", sharpes=(1.8, 1.8)),
        _cand("cad", 3, simbolo="USDCAD", sharpes=(1.7, 1.7)),
        _cand("eur", 4, simbolo="EURUSD", lado="corto", sharpes=(1.6, 1.6)),
        _cand("gbp", 5, simbolo="GBPUSD", lado="largo", sharpes=(1.5, 1.5)),
    ]
    assert [c.id for c in seleccionar(cands)] == ["jpy", "chf", "cad", "gbp"]


def test_para_en_diez() -> None:
    cands = [
        _cand(f"c{k}", 100 + k, simbolo="EURUSD", familia=f"f{k}", sharpes=(2.0 - k / 100,) * 2)
        for k in range(15)
    ]
    out = seleccionar(cands, max_divisa_neta=99)
    assert [c.id for c in out] == [f"c{k}" for k in range(10)]


def test_seleccion_determinista_y_no_depende_del_orden_de_entrada() -> None:
    cands = [
        _cand("a", 1, simbolo="EURUSD", sharpes=(1.0, 1.0)),
        _cand("b", 2, simbolo="GBPUSD", sharpes=(1.0, 1.0)),  # empate con a: gana el id
        _cand("c", 3, simbolo="AUDUSD", sharpes=(0.7, 0.9)),
    ]
    uno = [c.id for c in seleccionar(cands)]
    dos = [c.id for c in seleccionar(list(reversed(cands)))]
    assert uno == dos == ["a", "b", "c"]


def test_sin_candidatas_no_elige_nada() -> None:
    assert seleccionar([]) == []


# --- Nada mira el futuro -----------------------------------------------------------------------


def test_candidata_de_serie_solo_usa_el_descubrimiento() -> None:
    n = 600
    dias = np.arange(n)
    r = _rend(11, n)
    pos = np.ones(n, bool)
    a = Candidata.de_serie("x", "EURUSD", "largo", "canal", dias, r, pos, hasta_dia=399)
    r2 = r.copy()
    r2[400:] = 5.0  # la confirmación cambia de arriba abajo
    b = Candidata.de_serie("x", "EURUSD", "largo", "canal", dias, r2, pos, hasta_dia=399)
    assert a.sharpe_a == b.sharpe_a and a.sharpe_b == b.sharpe_b
    assert len(a.dias) == 400 and a.dias.max() == 399
    np.testing.assert_array_equal(a.rend, b.rend)
    assert a.vol == b.vol


def test_sharpe_de_las_mitades() -> None:
    n = 400
    r = np.r_[np.full(200, 0.01), np.full(200, -0.01)] + _rend(3, n, 0.001)
    c = Candidata.de_serie("x", "EURUSD", "largo", "canal", np.arange(n), r, np.ones(n, bool), 399)
    assert c.sharpe_a > 10 and c.sharpe_b < -10
    assert c.minimo_sharpe == c.sharpe_b


# --- Riesgo igualado ---------------------------------------------------------------------------


def test_riesgo_igualado_iguala_la_volatilidad_y_escala_a_la_objetivo() -> None:
    cands = [
        _cand("a", 1, simbolo="EURUSD", sigma=0.005),
        _cand("b", 2, simbolo="GBPUSD", sigma=0.010),
        _cand("c", 3, simbolo="AUDUSD", sigma=0.020),
    ]
    f = cs.riesgo_igualado(cands, vol_objetivo=0.008)
    aporte = [fi * c.vol for fi, c in zip(f, cands, strict=True)]
    assert aporte[0] == pytest.approx(aporte[1]) == pytest.approx(aporte[2])
    dias, r = cs.combinar([(c.dias, c.rend) for c in cands], f)
    assert len(dias) == 400
    assert float(np.std(r, ddof=1)) == pytest.approx(0.008, rel=1e-9)


def test_riesgo_igualado_rechaza_volatilidad_nula() -> None:
    with pytest.raises(ValueError, match="volatilidad"):
        cs.riesgo_igualado([_cand("a", 1, rend=np.zeros(400))], 0.01)


def test_combinar_rellena_con_cero_los_dias_sin_dato() -> None:
    d, r = cs.combinar(
        [
            (np.array([0, 1, 2]), np.array([1.0, 1.0, 1.0])),
            (np.array([1, 2, 3]), np.array([2.0, 2.0, 2.0])),
        ],
        np.array([1.0, 0.5]),
    )
    np.testing.assert_array_equal(d, [0, 1, 2, 3])
    np.testing.assert_allclose(r, [1.0, 2.0, 2.0, 1.0])
