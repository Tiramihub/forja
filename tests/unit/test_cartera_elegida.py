"""La cartera elegida a mano por Adrián (plan §4b, ADR-0063): la validación de la lista da avisos
(nunca errores), la cadena acepta esa lista y el contraste se calcula también sin los componentes
«ya mirada», que es con el que se juzga la puerta P1-a. Series sintéticas."""

from dataclasses import replace

import numpy as np
import pytest

from core.banco import cartera_spot as cs
from core.banco import contraste_cartera as cc
from core.banco.cartera_spot import Candidata


def _cand(
    id_: str,
    semilla: int,
    *,
    simbolo: str = "EURUSD",
    familia: str = "canal",
    sharpes: tuple[float, float] = (1.0, 1.0),
    n: int = 400,
    **kw: object,
) -> Candidata:
    r = np.random.default_rng(semilla).normal(0.0, 0.01, n)
    return Candidata(
        id=id_, simbolo=simbolo, lado="largo", familia=familia,
        sharpe_a=sharpes[0], sharpe_b=sharpes[1], dias=np.arange(n), rend=r,
        posicion=np.ones(n, bool), filtros=_filtros(), **kw,  # type: ignore[arg-type]
    )  # fmt: skip


def _filtros(**kw: object) -> cs.FiltrosDescubrimiento:
    base: dict[str, object] = {
        "operaciones": 300, "q_bh": 0.02, "coste_pct_bruta": 0.08, "positivo_spread_x15": True,
    }  # fmt: skip
    base.update(kw)
    return cs.FiltrosDescubrimiento(**base)  # type: ignore[arg-type]


def _codigos(avisos: list[cs.Aviso]) -> list[str]:
    return sorted(a.codigo for a in avisos)


# --- Validar una lista elegida ----------------------------------------------------------------


def test_eleccion_limpia_no_da_avisos() -> None:
    a = _cand("a", 1, simbolo="EURUSD")
    b = _cand("b", 2, simbolo="AUDUSD")
    assert cs.validar_eleccion([a, b]) == []


def test_avisa_de_cada_filtro_del_descubrimiento() -> None:
    malo = _cand("m", 1, sharpes=(0.2, 1.0))
    malo = replace(
        malo,
        filtros=_filtros(operaciones=100, q_bh=0.4, coste_pct_bruta=0.3, positivo_spread_x15=False),
    )
    assert _codigos(cs.validar_eleccion([malo])) == [
        "coste", "operaciones", "q_bh", "sharpe_mitades", "spread_x15",
    ]  # fmt: skip


def test_sin_datos_de_filtro_avisa() -> None:
    c = replace(_cand("c", 1), filtros=None)
    assert _codigos(cs.validar_eleccion([c])) == ["sin_filtros"]


def test_avisa_de_correlacion_y_de_repetida() -> None:
    a = _cand("a", 1)
    copia = _cand("copia", 1, simbolo="GBPUSD")  # mismos rendimientos: correlación 1
    mismo = _cand("mismo", 3)  # mismo activo, lado y familia que a
    av = cs.validar_eleccion([a, copia, mismo])
    assert "correlacion" in _codigos(av) and "repetida" in _codigos(av)
    assert next(x for x in av if x.codigo == "correlacion").componentes == ("a", "copia")


def test_avisa_de_la_exposicion_a_divisa() -> None:
    cands = [
        _cand("u0", 10, simbolo="USDJPY"),
        _cand("u1", 11, simbolo="USDCHF"),
        _cand("u2", 12, simbolo="USDCAD"),
        _cand("u3", 13, simbolo="USDJPY", familia="momento"),
    ]
    av = [a for a in cs.validar_eleccion(cands) if a.codigo == "divisa"]
    assert len(av) == 1 and "USD" in av[0].texto and "u3" in av[0].componentes


def test_avisa_de_ya_mirada_y_de_mas_de_diez() -> None:
    assert _codigos(cs.validar_eleccion([_cand("m", 1, ya_mirada=True)])) == ["ya_mirada"]
    once = [_cand(f"c{k}", 50 + k, familia=f"f{k}") for k in range(11)]
    assert "mas_de_diez" in _codigos(cs.validar_eleccion(once, max_divisa_neta=99))


def test_validar_no_lanza_ni_cambia_la_lista() -> None:
    cands = [_cand("a", 1), _cand("b", 1, simbolo="GBPUSD")]
    antes = [c.id for c in cands]
    cs.validar_eleccion(cands)
    assert [c.id for c in cands] == antes


def test_la_seleccion_mecanica_sigue_igual_y_no_exige_los_filtros() -> None:
    a = _cand("a", 1)
    b = replace(_cand("b", 2, simbolo="AUDUSD"), filtros=None, ya_mirada=True)
    assert [c.id for c in cs.seleccionar([a, b])] == ["a", "b"]


# --- La cadena con una lista dada a mano ------------------------------------------------------


def test_la_cadena_acepta_una_lista_dada_a_mano() -> None:
    u = cc.universo_sintetico(3, n_candidatas=12, n_plantadas=0, dias_desc=500, dias_conf=300)
    ids = ["c001", "c004", "c007"]
    r = cc.cadena(u, vol_objetivo=0.01, remuestreos=99, semilla=0, ids=ids)
    assert [c.id for c in r.elegidas] == ids  # en el orden que se da
    elegidas = [c.candidata for c in u if c.candidata.id in ids]
    f = cs.riesgo_igualado(elegidas, 0.01)
    np.testing.assert_allclose(r.factores, f)
    _, rend = cs.combinar([(c.dias_conf, c.rend_conf) for c in u if c.candidata.id in ids], f)
    assert r.sharpe_conf == pytest.approx(cs.sharpe_anual(rend))
    with pytest.raises(ValueError, match="c999"):
        cc.cadena(u, vol_objetivo=0.01, remuestreos=99, semilla=0, ids=["c999"])


def test_sin_ya_miradas_el_contraste_excluye_esos_componentes() -> None:
    # c000 «ya mirada» con un efecto enorme; los otros dos, sin efecto
    u = cc.universo_sintetico(
        5, n_candidatas=3, n_plantadas=1, efecto=6.0, dias_desc=500, dias_conf=500,
        ya_miradas=[0],
    )  # fmt: skip
    r = cc.cadena(u, vol_objetivo=0.01, remuestreos=499, semilla=2, ids=["c000", "c001", "c002"])
    assert r.contraste is not None and r.contraste_sin_ya_miradas is not None
    assert r.p < 0.05  # con la ya mirada dentro, parece que gana
    assert r.contraste_sin_ya_miradas.p > 0.05  # sin ella, no
    assert r.p_p1a == r.contraste_sin_ya_miradas.p  # la puerta se juzga con esta versión
    assert r.ya_miradas == ["c000"]


def test_sin_ya_miradas_la_puerta_usa_el_contraste_completo() -> None:
    u = cc.universo_sintetico(5, n_candidatas=3, dias_desc=500, dias_conf=500)
    r = cc.cadena(u, vol_objetivo=0.01, remuestreos=99, semilla=2, ids=["c000", "c001"])
    assert r.contraste_sin_ya_miradas is None and r.ya_miradas == []
    assert r.p_p1a == r.p


def test_todas_ya_miradas_no_hay_contraste_valido_para_p1a() -> None:
    u = cc.universo_sintetico(5, n_candidatas=2, dias_desc=500, dias_conf=500, ya_miradas=[0, 1])
    r = cc.cadena(u, vol_objetivo=0.01, remuestreos=99, semilla=2, ids=["c000", "c001"])
    assert r.contraste_sin_ya_miradas is None and r.p_p1a == 1.0


def test_sin_ya_miradas_reiguala_el_riesgo_con_el_descubrimiento_y_es_determinista() -> None:
    u = cc.universo_sintetico(8, n_candidatas=3, dias_desc=500, dias_conf=300, ya_miradas=[0])
    ids = ["c000", "c001", "c002"]
    a = cc.cadena(u, vol_objetivo=0.01, remuestreos=99, semilla=1, ids=ids)
    esperados = cs.riesgo_igualado([c.candidata for c in u if c.candidata.id != "c000"], 0.01)
    np.testing.assert_allclose(a.factores_sin_ya_miradas, esperados)
    b = cc.cadena(u, vol_objetivo=0.01, remuestreos=99, semilla=1, ids=ids)
    assert a.contraste_sin_ya_miradas == b.contraste_sin_ya_miradas


def test_la_eleccion_a_mano_tampoco_mira_la_confirmacion() -> None:
    u1 = cc.universo_sintetico(1, n_candidatas=6, dias_desc=500, dias_conf=300)
    u2 = [
        replace(c, rend_conf=np.random.default_rng(i).normal(0, 0.05, len(c.rend_conf)))
        for i, c in enumerate(u1)
    ]
    ids = ["c000", "c002", "c003"]
    a = cc.cadena(u1, vol_objetivo=0.01, remuestreos=99, semilla=0, ids=ids)
    b = cc.cadena(u2, vol_objetivo=0.01, remuestreos=99, semilla=0, ids=ids)
    np.testing.assert_array_equal(a.factores, b.factores)
