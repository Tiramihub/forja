"""El límite al dólar de la cartera como cuenta (fase 18, plan §2, aprobado por Adrián): la
exposición neta a cada divisa no pasa de 3 posiciones abiertas en el mismo sentido; las que sobran
no se abren. Operaciones a mano."""

import pytest

from core.banco.cuenta_cartera import (
    Operacion,
    ParametrosCuenta,
    exposicion_divisas,
    simular_cuenta,
    supera_limite_divisa,
)

H = 3600 * 10**9
LIMITE = ParametrosCuenta(100_000.0, 0.01, 0.01, 100.0, max_divisa_neta=3)
SIN_LIMITE = ParametrosCuenta(100_000.0, 0.01, 0.01, 100.0)


def op(simbolo: str, direccion: int, t_ent: int, t_sal: int = 20 * H, comp: str = "") -> Operacion:
    return Operacion(
        componente=comp or f"{simbolo}{direccion}", simbolo=simbolo, direccion=direccion,
        t_entrada=t_ent, t_salida=t_sal, precio_entrada=1.1, precio_salida=1.1005,
        dist_stop=0.002, riesgo=0.001, valor_punto=100_000.0, margen_lote=0.0, coste_lote=0.0,
    )  # fmt: skip


# tres posiciones largas de dólar: largo USDJPY, corto EURUSD y corto GBPUSD
TRES_EN_DOLAR = [op("USDJPY", 1, 1 * H), op("EURUSD", -1, 2 * H), op("GBPUSD", -1, 3 * H)]


def test_la_exposicion_de_cada_par() -> None:
    assert exposicion_divisas("EURUSD", 1) == {"EUR": 1, "USD": -1}
    assert exposicion_divisas("USDJPY", -1) == {"USD": -1, "JPY": 1}
    assert exposicion_divisas("XAUUSD", 1) == {"XAU": 1, "USD": -1}  # el oro también va en dólares
    for indice in ("ES", "NQ", "USA30.IDX", "GDAXI", "EUS.IDX"):
        assert exposicion_divisas(indice, 1) == {}  # un índice no tiene exposición a divisas


def test_tres_posiciones_en_el_mismo_sentido_caben_y_la_cuarta_no_se_abre() -> None:
    cuarta = op("AUDUSD", -1, 4 * H)  # otra larga de dólar: USD neto +4
    r = simular_cuenta([*TRES_EN_DOLAR, cuarta], LIMITE)
    assert [a.simbolo for a in r.aceptadas] == ["USDJPY", "EURUSD", "GBPUSD"]
    assert r.rechazadas == {"divisa": 1}
    # sin el parámetro (la fase 17), las cuatro entran
    assert len(simular_cuenta([*TRES_EN_DOLAR, cuarta], SIN_LIMITE).aceptadas) == 4


def test_la_que_reduce_la_exposicion_se_abre_siempre() -> None:
    contraria = op("AUDUSD", 1, 4 * H)  # largo AUDUSD: vende USD (−1): reduce el neto
    r = simular_cuenta([*TRES_EN_DOLAR, contraria], LIMITE)
    assert len(r.aceptadas) == 4 and r.rechazadas == {}


def test_es_neta_el_dolar_largo_y_el_corto_se_compensan() -> None:
    # las que no llevan dólar no lo mueven: con tres largas de dólar abiertas, la siguiente sobra
    sin_dolar = [op("EURGBP", 1, 4 * H), op("EURJPY", 1, 5 * H)]
    r = simular_cuenta([*TRES_EN_DOLAR, *sin_dolar, op("AUDUSD", -1, 6 * H)], LIMITE)
    assert r.rechazadas == {"divisa": 1}  # USD +4
    # con dos que sí venden dólar (largos de pares con el dólar a la derecha) el neto baja a +1
    vende = [op("AUDUSD", 1, 4 * H), op("NZDUSD", 1, 5 * H)]
    mas = [op("USDCAD", 1, 6 * H), op("USDCHF", 1, 7 * H), op("USDSEK", 1, 8 * H)]
    r2 = simular_cuenta([*TRES_EN_DOLAR, *vende, *mas], LIMITE)
    # tras las cinco primeras el neto es +1; USDCAD (+2) y USDCHF (+3) caben; USDSEK (+4), no
    assert [a.simbolo for a in r2.aceptadas][-2:] == ["USDCAD", "USDCHF"]
    assert r2.rechazadas == {"divisa": 1}


def test_al_cerrar_una_la_siguiente_si_entra() -> None:
    corta = op("EURUSD", -1, 2 * H, t_sal=5 * H)  # sale antes de la quinta
    base = [op("USDJPY", 1, 1 * H), op("GBPUSD", -1, 3 * H)]
    sobra = op("AUDUSD", -1, 4 * H)  # con EURUSD abierta el dólar iría a +4
    cabe = op("USDCHF", 1, 6 * H)  # ya cerró EURUSD: +3
    r = simular_cuenta([*base, corta, sobra, cabe], LIMITE)
    assert [a.simbolo for a in r.aceptadas] == ["USDJPY", "EURUSD", "GBPUSD", "USDCHF"]
    assert r.rechazadas == {"divisa": 1}


def test_los_indices_no_cuentan_ni_se_limitan() -> None:
    indices = [op(s, 1, (4 + i) * H) for i, s in enumerate(("ES", "NQ", "GDAXI", "USA30.IDX"))]
    r = simular_cuenta([*TRES_EN_DOLAR, *indices], LIMITE)
    assert len(r.aceptadas) == 7 and r.rechazadas == {}


def test_otra_divisa_tambien_tiene_su_tope() -> None:
    euros = [op("EURUSD", 1, 1 * H), op("EURJPY", 1, 2 * H), op("EURGBP", 1, 3 * H)]
    r = simular_cuenta([*euros, op("EURCHF", 1, 4 * H)], LIMITE)  # el cuarto largo de euro
    assert len(r.aceptadas) == 3 and r.rechazadas == {"divisa": 1}


def test_supera_limite_divisa_solo_mira_lo_abierto() -> None:
    abiertas = [(o, 1.0) for o in TRES_EN_DOLAR]
    assert supera_limite_divisa(abiertas, op("AUDUSD", -1, 0), 3)
    assert not supera_limite_divisa(abiertas, op("AUDUSD", -1, 0), 4)
    assert not supera_limite_divisa(abiertas, op("EURUSD", 1, 0), 3)
    assert not supera_limite_divisa([], op("AUDUSD", -1, 0), 1)


@pytest.mark.parametrize("limite", [1, 2, 3])
def test_nunca_hay_mas_del_limite_abierto_en_el_mismo_sentido(limite: int) -> None:
    ops = [op(s, -1, (i + 1) * H) for i, s in enumerate(("EURUSD", "GBPUSD", "AUDUSD", "NZDUSD"))]
    r = simular_cuenta(ops, ParametrosCuenta(100_000.0, 0.01, 0.01, 100.0, max_divisa_neta=limite))
    assert len(r.aceptadas) == limite
