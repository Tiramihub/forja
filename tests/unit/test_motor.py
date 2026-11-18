"""Motor: escenarios calculados a mano (§14) con barras sintéticas.

Las barras son M15 desde el lunes 2024-01-08 00:00 UTC (invierno: el día del bróker cambia a
las 22:00 UTC). El ask es el bid + 0,10 salvo que la prueba diga otra cosa. La ficha de
prueba tiene punto 0,01, contrato 1 y sin costes de comisión ni swap, para que las cuentas
se hagan a mano.
"""

from datetime import UTC, datetime
from typing import Any

import numpy as np
import pyarrow as pa
import pytest

from core.data.ficha import FichaSimbolo, fichas_ejemplo
from core.engine import nucleo as nu
from core.engine.compilar import ErrorCompilacion
from core.engine.mercado import ErrorMercado, SerieConversion, construir
from core.engine.motor import Config, Resultado, ejecutar, slippage
from core.engine.nucleo import simular_lote
from core.graph.migrar import cargar

M15 = 15 * 60 * 10**9
T0 = int(datetime(2024, 1, 8, tzinfo=UTC).timestamp()) * 10**9
SPREAD = 0.10
SIN_SLIP = Config(slippage_valor=0.0)


def ficha(**cambios: Any) -> FichaSimbolo:
    base = fichas_ejemplo()["XAUUSD"].model_dump()
    base |= {
        "simbolo": "PRUEBA",
        "contrato": 1.0,
        "lote_min": 0.01,
        "lote_paso": 0.01,
        "lote_max": 1000.0,
        "comision_modo": "ninguna",
        "comision": 0.0,
        "swap_modo": "dinero_por_lote",
        "swap_largo": 0.0,
        "swap_corto": 0.0,
        "stops_nivel_min_puntos": 0,
    }
    base |= cambios
    return FichaSimbolo.model_validate(base)


def barras(filas: list[tuple[float, float, float, float]], spread: float = SPREAD) -> pa.Table:
    o, h, lo, c = (list(x) for x in zip(*filas, strict=True))
    return pa.table(
        {
            "ts": [T0 + i * M15 for i in range(len(filas))],
            "open": o,
            "high": h,
            "low": lo,
            "close": c,
            "ask_open": [x + spread for x in o],
            "ask_high": [x + spread for x in h],
            "ask_low": [x + spread for x in lo],
            "ask_close": [x + spread for x in c],
            "tick_volume": [1.0] * len(filas),
        }
    )


def plano(n: int, p: float = 100.0) -> list[tuple[float, float, float, float]]:
    return [(p, p + 0.2, p - 0.2, p)] * n


def grafo(
    salidas: list[dict[str, Any]],
    *,
    umbral: float = 100.5,
    orden: dict[str, Any] | None = None,
    riesgo: dict[str, Any] | None = None,
    excepcion: str | None = None,
    extra: list[dict[str, Any]] | None = None,
) -> Any:
    """Señal: el cierre cruza por encima de `umbral`. Orden a mercado larga, 1 lote."""
    nodos: list[dict[str, Any]] = [
        {"id": "umbral", "tipo": "matematica.constante", "params": {"valor": {"valor": umbral}}},
        {
            "id": "cruce",
            "tipo": "logica.cruza_arriba",
            "entradas": {"a": "precio.close", "b": "umbral"},
        },
        orden
        or {
            "id": "entrada",
            "tipo": "orden.mercado",
            "entradas": {"senal": "cruce"},
            "params": {"direccion": {"valor": "largo"}},
        },
        riesgo
        or {
            "id": "riesgo",
            "tipo": "riesgo.lote_fijo",
            "entradas": {"orden": "entrada"},
            "params": {"lotes": {"valor": 1.0}},
        },
        *salidas,
        *(extra or []),
    ]
    return cargar(
        {
            "schema_version": "1.0",
            "id": "prueba",
            "nombre": "prueba",
            "timeframe": "M15",
            "nodos": nodos,
            "excepcion_sin_stop": excepcion,
        }
    )


def stop(dist: float, tipo: str = "salida.stop_fijo") -> dict[str, Any]:
    return {
        "id": "stop",
        "tipo": tipo,
        "entradas": {"orden": "entrada"},
        "params": {"distancia": {"valor": dist}, "unidad": {"valor": "precio"}},
    }


def objetivo(dist: float) -> dict[str, Any]:
    return {
        "id": "objetivo",
        "tipo": "salida.objetivo_fijo",
        "entradas": {"orden": "entrada"},
        "params": {"distancia": {"valor": dist}, "unidad": {"valor": "precio"}},
    }


def correr(filas: list[tuple[float, float, float, float]], g: Any, f: FichaSimbolo | None = None,
           config: Config = SIN_SLIP, spread: float = SPREAD) -> Resultado:  # fmt: skip
    m = construir(barras(filas, spread), "M15", "M15", f or ficha())
    return ejecutar(g, m, config)


def unica(r: Resultado) -> dict[str, Any]:
    ops = r.operaciones.to_pylist()
    assert len(ops) == 1, ops
    op: dict[str, Any] = ops[0]
    return op


# Barras: 0-4 planas en 100; la 5 cierra en 101 (cruza 100,5): señal al cierre de la 5,
# entrada en la apertura de la 6 al ask (100,8 + 0,10 = 100,9 si la 6 abre en 100,8).
SENAL = [*plano(5), (100.0, 101.0, 99.9, 101.0)]


def test_senal_al_cierre_entrada_en_la_apertura_siguiente() -> None:
    filas = [*SENAL, (100.8, 101.0, 100.6, 100.9), *plano(3, 100.9)]
    r = correr(filas, grafo([stop(5.0)]))
    op = unica(r)
    assert op["k_entrada"] == 6
    assert op["precio_entrada"] == pytest.approx(100.8 + SPREAD)
    assert op["motivo"] == "fin_datos"
    # Sale al bid del último cierre.
    assert op["precio_salida"] == pytest.approx(100.9)


def test_stop_y_objetivo_en_la_misma_barra_cuenta_el_stop() -> None:
    filas = [*SENAL, (100.8, 101.0, 100.6, 100.9), (100.9, 103.0, 98.0, 100.0), *plano(2)]
    op = unica(correr(filas, grafo([stop(1.0), objetivo(1.0)])))
    assert op["motivo"] == "stop"
    assert op["k_salida"] == 7
    assert op["precio_salida"] == pytest.approx(100.9 - 1.0)  # el nivel, no el mínimo


def test_gap_que_salta_el_stop_sale_en_la_apertura() -> None:
    entrada = 100.8 + SPREAD
    filas = [*SENAL, (100.8, 101.0, 100.6, 100.9), (98.0, 98.5, 97.5, 98.2), *plano(2, 98.2)]
    op = unica(correr(filas, grafo([stop(1.0)])))
    assert op["motivo"] == "stop"
    assert op["precio_salida"] == pytest.approx(98.0)  # la apertura del gap, no entrada - 1
    assert op["precio_salida"] < entrada - 1.0


def test_gap_en_una_orden_stop_rellena_en_la_apertura() -> None:
    orden = {
        "id": "entrada",
        "tipo": "orden.stop",
        "entradas": {"senal": "cruce", "nivel_largo": "umbral_entrada"},
        "params": {"direccion": {"valor": "largo"}, "cancelar": {"valor": "nunca"}},
    }
    nivel = {"id": "umbral_entrada", "tipo": "nivel.fijo", "params": {"valor": {"valor": 102.0}}}
    # La señal coloca una compra stop en 102 (ask). La barra 6 abre con gap en 103.
    filas = [*SENAL, (103.0, 103.5, 102.8, 103.2), *plano(2, 103.2)]
    g = grafo([stop(5.0)], orden=orden, extra=[nivel])
    op = unica(correr(filas, g))
    assert op["k_entrada"] == 6
    assert op["precio_entrada"] == pytest.approx(103.0 + SPREAD)  # ask de apertura, no 102


def test_orden_stop_sin_gap_rellena_en_su_nivel_y_revisa_la_barra_de_entrada() -> None:
    orden = {
        "id": "entrada",
        "tipo": "orden.stop",
        "entradas": {"senal": "cruce", "nivel_largo": "umbral_entrada"},
        "params": {"direccion": {"valor": "largo"}, "cancelar": {"valor": "nunca"}},
    }
    nivel = {"id": "umbral_entrada", "tipo": "nivel.fijo", "params": {"valor": {"valor": 101.5}}}
    # Barra 6: el ask sube hasta 101,6 (toca 101,5) y el bid baja a 100,4: stop en la misma
    # barra de entrada, con el nivel (101,5 - 1 = 100,5), no con la apertura.
    filas = [*SENAL, (100.9, 101.5, 100.4, 101.0), *plano(2, 101)]
    op = unica(correr(filas, grafo([stop(1.0)], orden=orden, extra=[nivel])))
    assert op["precio_entrada"] == pytest.approx(101.5)
    assert op["k_entrada"] == op["k_salida"] == 6
    assert op["precio_salida"] == pytest.approx(100.5)


def _tiempo(modo: str, n: int = 1) -> dict[str, Any]:
    return {
        "id": "salida_tiempo",
        "tipo": "salida.tiempo",
        "entradas": {"orden": "entrada"},
        "params": {"modo": {"valor": modo}, "barras": {"valor": n}},
    }


def test_salida_por_tiempo_en_barras() -> None:
    filas = [*SENAL, *plano(10, 101)]
    op = unica(correr(filas, grafo([stop(5.0), _tiempo("barras", 3)])))
    assert op["motivo"] == "tiempo"
    assert (op["k_entrada"], op["k_salida"]) == (6, 9)
    assert op["precio_salida"] == pytest.approx(101.0)  # bid de apertura


def test_swap_y_triple_swap() -> None:
    """Largo de lunes a viernes con 2 por lote y noche y el triple el miércoles."""
    f = ficha(swap_largo=-2.0)
    # Una barra cada día del bróker: el lunes a las 00:00 UTC, y luego a las 22:00 UTC.
    n_dias = 5
    filas = [*SENAL]
    for _ in range(n_dias * 96):
        filas.append((101.0, 101.2, 100.8, 101.0))
    op = unica(correr(filas, grafo([stop(5.0)]), f))
    # Entrada el lunes (bróker); salida al final de los datos, el sábado UTC 0:00 + ...
    assert op["noches"] >= 4
    peso = op["noches"] + 2  # el miércoles cuenta 3
    assert op["swap"] == pytest.approx(-2.0 * peso)


def test_salida_al_cierre_del_dia_no_paga_esa_noche() -> None:
    """Salida por tiempo `fin_dia`: en la apertura de la barra de las 17:00 NY (22:00 UTC)."""
    f = ficha(swap_largo=-2.0)
    filas = [*SENAL, *plano(120, 101)]
    op = unica(correr(filas, grafo([stop(5.0), _tiempo("fin_dia")]), f))
    assert op["motivo"] == "tiempo"
    assert op["k_salida"] == 88  # 22:00 UTC del lunes = primera barra del martes del bróker
    assert op["noches"] == 0
    assert op["swap"] == 0.0


def test_conversion_a_la_divisa_de_la_cuenta() -> None:
    """Beneficio en JPY de un USDJPY: se pasa a USD con 1/precio."""
    f = ficha(simbolo="USDJPY", divisa_base="USD", divisa_beneficio="JPY", punto=0.001, digitos=3)
    filas = [*plano(5, 150.0), (150.0, 151.0, 149.9, 151.0), (151.0, 152.0, 150.9, 152.0),
             (152.0, 152.1, 151.9, 152.0)]  # fmt: skip
    g = grafo([stop(5.0)], umbral=150.5)
    op = unica(correr(filas, g, f, spread=0.0))
    bruto_jpy = (152.0 - 151.0) * 1.0
    assert op["bruto"] == pytest.approx(bruto_jpy)
    assert op["neto"] == pytest.approx(bruto_jpy / 152.0)


def test_cierre_parcial() -> None:
    parcial = {
        "id": "parcial",
        "tipo": "salida.parcial",
        "entradas": {"orden": "entrada"},
        "params": {"fraccion": {"valor": 0.5}, "objetivo_r": {"valor": 1.0}},
    }
    entrada = 100.8 + SPREAD
    filas = [
        *SENAL,
        (100.8, 101.0, 100.6, 100.9),
        (100.9, entrada + 1.2, 100.8, 101.5),
        *plano(3, 101.5),
    ]
    r = correr(filas, grafo([stop(1.0), parcial]))
    ops = r.operaciones.to_pylist()
    assert [o["motivo"] for o in ops] == ["parcial", "fin_datos"]
    assert ops[0]["lotes"] == pytest.approx(0.5)
    assert ops[0]["precio_salida"] == pytest.approx(entrada + 1.0)
    assert ops[1]["lotes"] == pytest.approx(0.5)


def test_breakeven() -> None:
    be = {
        "id": "be",
        "tipo": "salida.breakeven",
        "entradas": {"orden": "entrada"},
        "params": {"activar_r": {"valor": 1.0}, "margen_r": {"valor": 0.0}},
    }
    entrada = 100.8 + SPREAD
    filas = [*SENAL, (100.8, 101.0, 100.6, 100.9), (100.9, entrada + 1.1, 100.85, 101.5),
             (101.5, 101.6, entrada - 0.5, 100.5), *plano(2, 100.5)]  # fmt: skip
    op = unica(correr(filas, grafo([stop(1.0), be])))
    assert op["motivo"] == "stop"
    assert op["precio_salida"] == pytest.approx(entrada)  # el stop subió a la entrada


def test_nivel_minimo_de_stops() -> None:
    f = ficha(stops_nivel_min_puntos=50)  # 0,50 en precio
    filas = [*SENAL, (100.8, 101.0, 100.6, 100.9), (100.9, 101.0, 100.0, 100.5), *plano(2, 100.5)]
    r = correr(filas, grafo([stop(0.2)]), f)
    op = unica(r)
    assert op["precio_salida"] == pytest.approx(100.8 + SPREAD - 0.5)
    assert "stop_ajustado_al_nivel_minimo" in r.eventos.column("evento").to_pylist()


def test_comisiones() -> None:
    filas = [*SENAL, *plano(4, 101)]
    op = unica(
        correr(filas, grafo([stop(5.0)]), ficha(comision_modo="por_lote_ida_vuelta", comision=7.0))
    )
    assert op["comision"] == pytest.approx(7.0)
    op = unica(
        correr(
            filas, grafo([stop(5.0)]), ficha(comision_modo="pct_nominal_ida_vuelta", comision=0.1)
        )
    )
    assert op["comision"] == pytest.approx(0.1 / 100 * (101.0 + SPREAD))
    assert op["neto"] == pytest.approx(op["bruto"] - op["comision"])


def _comision_en_cuenta(f: FichaSimbolo, filas: list[tuple[float, float, float, float]],
                        conversion: SerieConversion | None = None) -> float:
    """Lo que la comisión resta del neto, en la divisa de la cuenta (USD): el neto sin
    comisión menos el neto con la ficha dada (mismo mercado, mismo spread)."""
    g = grafo([stop(5.0)], umbral=150.5 if f.simbolo == "USDJPY" else 100.5)
    netos = []
    for ficha_i in (f.model_copy(update={"comision_modo": "ninguna", "comision": 0.0}), f):
        m = construir(barras(filas, 0.0), "M15", "M15", ficha_i, conversion=conversion)
        netos.append(unica(ejecutar(g, m, SIN_SLIP))["neto"])
    return float(netos[0] - netos[1])


def test_comision_por_lote_en_la_divisa_de_la_cuenta_usdjpy() -> None:
    """ADR-0064: 6 por lote son 6 USD aunque el par gane en yenes (antes: 6 yenes, ~0,04 USD)."""
    f = ficha(simbolo="USDJPY", divisa_base="USD", divisa_beneficio="JPY", punto=0.001,
              digitos=3, comision_modo="por_lote_ida_vuelta", comision=6.0)  # fmt: skip
    filas = [*plano(5, 150.0), (150.0, 151.0, 149.9, 151.0), (151.0, 152.0, 150.9, 152.0),
             (152.0, 152.1, 151.9, 152.0)]  # fmt: skip
    assert _comision_en_cuenta(f, filas) == pytest.approx(6.0)


def test_comision_por_lote_con_el_par_ya_en_dolares_no_cambia() -> None:
    """EURUSD gana en USD: la conversión es 1 y la comisión sigue siendo la de la ficha."""
    f = ficha(simbolo="EURUSD", divisa_base="EUR", divisa_beneficio="USD",
              comision_modo="por_lote_ida_vuelta", comision=6.0)  # fmt: skip
    filas = [*SENAL, *plano(4, 101)]
    assert _comision_en_cuenta(f, filas) == pytest.approx(6.0)
    op = unica(correr(filas, grafo([stop(5.0)]), f))
    assert op["comision"] == pytest.approx(6.0)  # en divisa de beneficio = USD


def test_comision_por_lote_en_un_par_cotizado_en_libras() -> None:
    """EURGBP gana en GBP: con la libra a 1,25 USD, 6 USD por lote son 4,8 GBP en la tabla y
    6 USD en la cuenta."""
    f = ficha(simbolo="EURGBP", divisa_base="EUR", divisa_beneficio="GBP",
              comision_modo="por_lote_ida_vuelta", comision=6.0)  # fmt: skip
    filas = [*SENAL, *plano(4, 101)]
    conv = SerieConversion(np.array([T0 - M15], np.int64), np.array([1.25]))
    assert _comision_en_cuenta(f, filas, conv) == pytest.approx(6.0)
    m = construir(barras(filas, SPREAD), "M15", "M15", f, conversion=conv)
    op = unica(ejecutar(grafo([stop(5.0)]), m, SIN_SLIP))
    assert op["comision"] == pytest.approx(6.0 / 1.25)


def test_comision_porcentual_sigue_en_la_divisa_de_beneficio() -> None:
    """ADR-0064: el porcentaje del nominal es de la divisa de beneficio y se convierte con el
    resto del neto; no cambia."""
    f = ficha(simbolo="USDJPY", divisa_base="USD", divisa_beneficio="JPY", punto=0.001,
              digitos=3, comision_modo="pct_nominal_ida_vuelta", comision=0.1)  # fmt: skip
    filas = [*plano(5, 150.0), (150.0, 151.0, 149.9, 151.0), (151.0, 152.0, 150.9, 152.0),
             (152.0, 152.1, 151.9, 152.0)]  # fmt: skip
    m = construir(barras(filas, 0.0), "M15", "M15", f)
    op = unica(ejecutar(grafo([stop(5.0)], umbral=150.5), m, SIN_SLIP))
    assert op["comision"] == pytest.approx(0.1 / 100 * op["precio_entrada"])
    assert op["neto"] == pytest.approx((op["bruto"] - op["comision"]) / 152.0)


def test_riesgo_porcentaje_y_lotes() -> None:
    riesgo = {
        "id": "riesgo",
        "tipo": "riesgo.porcentaje",
        "entradas": {"orden": "entrada"},
        "params": {"riesgo_pct": {"valor": 1.0}},
    }
    filas = [*SENAL, *plano(4, 101)]
    op = unica(correr(filas, grafo([stop(2.0)], riesgo=riesgo)))
    # 1 % de 10.000 = 100; 100 / (2 × contrato 1) = 50 lotes.
    assert op["lotes"] == pytest.approx(50.0)
    assert op["riesgo"] == pytest.approx(100.0)


def test_lote_por_debajo_del_minimo_se_rechaza() -> None:
    riesgo = {
        "id": "riesgo",
        "tipo": "riesgo.dinero",
        "entradas": {"orden": "entrada"},
        "params": {"importe": {"valor": 0.01}},
    }
    r = correr([*SENAL, *plano(4, 101)], grafo([stop(2.0)], riesgo=riesgo))
    assert r.operaciones.num_rows == 0
    assert "rechazo_lote_minimo" in r.eventos.column("evento").to_pylist()


def test_margen_insuficiente_se_rechaza() -> None:
    riesgo = {
        "id": "riesgo",
        "tipo": "riesgo.lote_fijo",
        "entradas": {"orden": "entrada"},
        "params": {"lotes": {"valor": 10000.0}},
    }
    r = correr([*SENAL, *plano(4, 101)], grafo([stop(2.0)], riesgo=riesgo), ficha(lote_max=20000.0))
    assert r.operaciones.num_rows == 0  # 10.000 × 101 / 100 > 10.000
    assert "rechazo_margen" in r.eventos.column("evento").to_pylist()


def test_stop_out() -> None:
    riesgo = {
        "id": "riesgo",
        "tipo": "riesgo.lote_fijo",
        "entradas": {"orden": "entrada"},
        "params": {"lotes": {"valor": 900.0}},
    }
    # Margen 900 × 101 / 100 ≈ 909. Una caída de 10,5 deja la cuenta casi a cero.
    filas = [*SENAL, (100.8, 101.0, 100.6, 100.9), (100.9, 100.9, 90.0, 90.0), *plano(2, 90)]
    r = correr(filas, grafo([stop(50.0)], riesgo=riesgo))
    op = unica(r)
    assert op["motivo"] == "stop_out"
    assert "stop_out" in r.eventos.column("evento").to_pylist()


def test_trailing_atr() -> None:
    trailing = {
        "id": "stop",
        "tipo": "salida.trailing_atr",
        "entradas": {"orden": "entrada"},
        "params": {"multiplo": {"valor": 1.0}, "periodo_atr": {"valor": 3}},
    }
    sube = [(100.0 + i, 100.0 + i + 0.5, 100.0 + i - 0.5, 100.0 + i + 0.4) for i in range(1, 8)]
    filas = [*plano(5), *sube, (107.0, 107.1, 100.0, 101.0), *plano(2, 101)]
    op = unica(correr(filas, grafo([trailing])))
    assert op["motivo"] == "stop"
    assert op["precio_salida"] > op["precio_entrada"]  # el stop subió con el precio


def test_oco_ambiguo_se_descarta() -> None:
    orden = {
        "id": "entrada",
        "tipo": "orden.stop",
        "entradas": {"senal": "cruce", "nivel_largo": "alto", "nivel_corto": "bajo"},
        "params": {"direccion": {"valor": "ambos"}, "cancelar": {"valor": "nunca"}},
    }
    extra = [
        {"id": "alto", "tipo": "nivel.fijo", "params": {"valor": {"valor": 102.0}}},
        {"id": "bajo", "tipo": "nivel.fijo", "params": {"valor": {"valor": 99.0}}},
    ]
    filas = [*SENAL, (101.0, 103.0, 98.0, 101.0), *plano(2, 101)]  # toca los dos
    r = correr(filas, grafo([stop(5.0)], orden=orden, extra=extra))
    assert r.operaciones.num_rows == 0
    assert "oco_ambiguo_descartado" in r.eventos.column("evento").to_pylist()


def test_orden_limite() -> None:
    orden = {
        "id": "entrada",
        "tipo": "orden.limite",
        "entradas": {"senal": "cruce", "nivel_largo": "nivel"},
        "params": {"direccion": {"valor": "largo"}, "cancelar": {"valor": "nunca"}},
    }
    nivel = {"id": "nivel", "tipo": "nivel.fijo", "params": {"valor": {"valor": 100.5}}}
    filas = [*SENAL, (101.0, 101.2, 100.3, 100.8), *plano(2, 100.8)]
    op = unica(correr(filas, grafo([stop(5.0)], orden=orden, extra=[nivel])))
    assert op["precio_entrada"] == pytest.approx(100.5)


def test_orden_pendiente_caduca_al_final_del_dia() -> None:
    orden = {
        "id": "entrada",
        "tipo": "orden.stop",
        "entradas": {"senal": "cruce", "nivel_largo": "nivel"},
        "params": {"direccion": {"valor": "largo"}},  # cancelar = fin_dia
    }
    nivel = {"id": "nivel", "tipo": "nivel.fijo", "params": {"valor": {"valor": 105.0}}}
    filas = [*SENAL, *plano(90, 101), (101.0, 106.0, 100.9, 105.5), *plano(2, 105.5)]
    r = correr(filas, grafo([stop(5.0)], orden=orden, extra=[nivel]))
    assert r.operaciones.num_rows == 0  # la barra que toca 105 ya es otro día del bróker
    assert "orden_cancelada" in r.eventos.column("evento").to_pylist()


def test_senal_contraria() -> None:
    contraria = {
        "id": "contraria",
        "tipo": "salida.senal_contraria",
        "entradas": {"orden": "entrada", "senal": "cae"},
    }
    cae = {
        "id": "cae",
        "tipo": "logica.cruza_abajo",
        "entradas": {"a": "precio.close", "b": "umbral"},
    }
    filas = [*SENAL, (101.0, 101.1, 100.9, 101.0), (101.0, 101.0, 100.0, 100.2), *plano(3, 100.2)]
    op = unica(correr(filas, grafo([stop(5.0), contraria], extra=[cae])))
    assert op["motivo"] == "senal_contraria"
    assert op["k_salida"] == 8


def test_maximo_de_posiciones() -> None:
    sube_baja = [
        *SENAL,
        (101.0, 101.1, 100.0, 100.0),
        (100.0, 101.2, 99.9, 101.2),
        *plano(3, 101.2),
    ]
    r = correr(sube_baja, grafo([stop(5.0)]))
    assert r.operaciones.num_rows == 1  # la segunda señal llega con la posición abierta
    assert "maximo_de_posiciones" in r.eventos.column("evento").to_pylist()


def test_slippage_aleatorio_con_semilla() -> None:
    filas = [*SENAL, *plano(4, 101)]
    c1 = Config(slippage="aleatorio", slippage_valor=10.0, semilla=7)
    a = unica(correr(filas, grafo([stop(5.0)]), config=c1))
    b = unica(correr(filas, grafo([stop(5.0)]), config=c1))
    assert a == b
    assert a["precio_entrada"] > 101.0 + SPREAD


# --- slippage en fracción del spread (ADR-0034) ------------------------------------


def test_el_slippage_por_defecto_es_un_cuarto_del_spread_de_la_barra() -> None:
    filas = [*SENAL, (100.8, 101.0, 100.6, 100.9), (100.9, 101.0, 98.0, 100.0), *plano(2)]
    m = construir(barras(filas), "M15", "M15", ficha())
    assert Config().slippage == "spread"
    np.testing.assert_allclose(slippage(m, Config()), 0.25 * SPREAD)
    op = unica(ejecutar(grafo([stop(1.0)]), m, Config()))
    entrada = 100.8 + SPREAD + 0.25 * SPREAD
    assert op["precio_entrada"] == pytest.approx(entrada)
    assert op["precio_salida"] == pytest.approx(entrada - 1.0 - 0.25 * SPREAD)


def test_cada_activo_y_cada_barra_tienen_su_slippage() -> None:
    t = barras([*plano(3), *plano(3)])
    ask = t.column("ask_open").to_numpy().copy()
    ask[3:] += 0.30  # spread de 0,40 en las tres últimas
    t = t.set_column(t.schema.get_field_index("ask_open"), "ask_open", pa.array(ask))
    m = construir(t, "M15", "M15", ficha())
    np.testing.assert_allclose(slippage(m, Config()), [0.025] * 3 + [0.1] * 3)
    np.testing.assert_allclose(slippage(m, Config(slippage_valor=0.5)), [0.05] * 3 + [0.2] * 3)


def test_un_spread_negativo_no_da_slippage_a_favor() -> None:
    m = construir(barras(plano(4), spread=-0.10), "M15", "M15", ficha())
    np.testing.assert_array_equal(slippage(m, Config()), 0.0)


def test_el_estres_de_spread_no_toca_el_slippage() -> None:
    m = construir(barras(plano(4)), "M15", "M15", ficha())
    np.testing.assert_array_equal(slippage(m, Config(spread_mult=2.0)), slippage(m, Config()))


def test_el_slippage_al_azar_tiene_la_media_del_base_y_la_semilla() -> None:
    m = construir(barras(plano(4000)), "M15", "M15", ficha())
    base = slippage(m, Config())
    a = slippage(m, Config(slippage_azar=True, semilla=3))
    np.testing.assert_array_equal(a, slippage(m, Config(slippage_azar=True, semilla=3)))
    assert not np.array_equal(a, slippage(m, Config(slippage_azar=True, semilla=4)))
    assert (a >= 0).all() and (a <= 2 * base).all()
    assert a.mean() == pytest.approx(base.mean(), rel=0.05)
    # También sobre un modo en puntos: el azar escala el slippage del modelo, sea cual sea.
    fijo = Config(slippage="fijo", slippage_valor=2.0, slippage_azar=True, semilla=3)
    assert slippage(m, fijo).max() <= 2 * 2.0 * 0.01


def test_sin_costes() -> None:
    filas = [*SENAL, *plano(4, 101)]
    r = correr(filas, grafo([stop(5.0)]), ficha(comision_modo="por_lote_ida_vuelta", comision=7.0),
               config=Config(sin_costes=True))  # fmt: skip
    op = unica(r)
    assert r.sin_costes
    assert op["comision"] == 0.0
    assert op["precio_entrada"] == pytest.approx(101.0)  # sin spread


def test_equity_y_suma_de_operaciones() -> None:
    filas = [*SENAL, (100.8, 101.0, 100.6, 100.9), (100.9, 103.0, 100.8, 102.0), *plano(3, 102)]
    r = correr(filas, grafo([stop(5.0)]))
    assert r.equity[-1] == pytest.approx(10_000 + r.operaciones.column("neto").to_numpy().sum())
    assert len(r.equity) == len(filas)


@pytest.mark.parametrize("config", [SIN_SLIP, Config(slippage="fijo", slippage_valor=5.0)])
def test_lote_arbitrario_usa_la_misma_maquinaria(config: Config) -> None:
    """ADR-0005: las mismas entradas por el lote dan las mismas salidas que el motor."""
    rng = np.random.Generator(np.random.PCG64(5))
    c = 100 + np.cumsum(rng.normal(0, 0.3, 400))
    filas = [(float(x), float(x) + 0.4, float(x) - 0.4, float(x) + rng.normal(0, 0.1)) for x in c]
    filas = [(o, max(h, cc), min(lo, cc), cc) for o, h, lo, cc in filas]
    g = grafo([stop(1.0), objetivo(1.5)], umbral=float(np.median(c)))
    m = construir(barras(filas), "M15", "M15", ficha())
    r = ejecutar(g, m, config)
    ops = r.operaciones
    assert ops.num_rows > 3
    k = ops.column("k_entrada").to_numpy()
    pe = ops.column("precio_entrada").to_numpy()
    b = m.base
    xp, xi, _mot = simular_lote(
        k, np.ones(len(k)), pe - 1.0, pe + 1.5, np.full(len(k), b.n + 1),
        b.o, b.h, b.lo, b.c, b.ao, b.ah, b.al, b.ac, slippage(m, config),
    )  # fmt: skip
    np.testing.assert_array_equal(xi, ops.column("k_salida").to_numpy())
    np.testing.assert_allclose(xp, ops.column("precio_salida").to_numpy())


# --- slippage en las salidas (ADR-0033). Punto 0,01: 5 puntos son 0,05 en precio ---------

SLIP = 0.05
CON_SLIP = Config(slippage="fijo", slippage_valor=5.0)
CORTO = {
    "id": "entrada",
    "tipo": "orden.mercado",
    "entradas": {"senal": "cruce"},
    "params": {"direccion": {"valor": "corto"}},
}


def test_el_stop_paga_slippage() -> None:
    entrada = 100.8 + SPREAD + SLIP
    filas = [*SENAL, (100.8, 101.0, 100.6, 100.9), (100.9, 101.0, 98.0, 100.0), *plano(2)]
    op = unica(correr(filas, grafo([stop(1.0)]), config=CON_SLIP))
    assert op["motivo"] == "stop"
    assert op["precio_salida"] == pytest.approx(entrada - 1.0 - SLIP)
    assert op["neto"] == pytest.approx(-(1.0 + SLIP))


def test_el_stop_saltado_por_un_gap_paga_slippage_sobre_la_apertura() -> None:
    filas = [*SENAL, (100.8, 101.0, 100.6, 100.9), (98.0, 98.5, 97.5, 98.2), *plano(2, 98.2)]
    op = unica(correr(filas, grafo([stop(1.0)]), config=CON_SLIP))
    assert op["motivo"] == "stop"
    assert op["precio_salida"] == pytest.approx(98.0 - SLIP)


def test_el_stop_en_la_barra_de_entrada_paga_slippage() -> None:
    entrada = 100.8 + SPREAD + SLIP
    filas = [*SENAL, (100.8, 101.0, 99.0, 100.0), *plano(2)]
    op = unica(correr(filas, grafo([stop(1.0)]), config=CON_SLIP))
    assert op["k_entrada"] == op["k_salida"] == 6
    assert op["precio_salida"] == pytest.approx(entrada - 1.0 - SLIP)


def test_el_stop_de_un_corto_paga_slippage_hacia_arriba() -> None:
    entrada = 100.8 - SLIP
    filas = [*SENAL, (100.8, 101.0, 100.6, 100.9), (100.9, 102.5, 100.8, 102.0), *plano(2, 102)]
    op = unica(correr(filas, grafo([stop(1.0)], orden=CORTO), config=CON_SLIP))
    assert op["motivo"] == "stop"
    assert op["precio_salida"] == pytest.approx(entrada + 1.0 + SLIP)


def test_el_objetivo_no_paga_slippage() -> None:
    entrada = 100.8 + SPREAD + SLIP
    filas = [*SENAL, (100.8, 101.0, 100.6, 100.9), (100.9, 102.5, 100.8, 102.0), *plano(2, 102)]
    op = unica(correr(filas, grafo([stop(5.0), objetivo(1.0)]), config=CON_SLIP))
    assert op["motivo"] == "objetivo"
    assert op["precio_salida"] == pytest.approx(entrada + 1.0)
    # Con gap a favor, en la apertura, también sin slippage.
    filas = [*SENAL, (100.8, 101.0, 100.6, 100.9), (103.0, 103.5, 102.8, 103.2), *plano(2, 103)]
    op = unica(correr(filas, grafo([stop(5.0), objetivo(1.0)]), config=CON_SLIP))
    assert op["motivo"] == "objetivo"
    assert op["precio_salida"] == pytest.approx(103.0)


def test_la_salida_por_tiempo_paga_slippage() -> None:
    filas = [*SENAL, *plano(10, 101)]
    op = unica(correr(filas, grafo([stop(5.0), _tiempo("barras", 3)]), config=CON_SLIP))
    assert op["motivo"] == "tiempo"
    assert op["precio_salida"] == pytest.approx(101.0 - SLIP)
    # Un corto sale al ask, más el slippage.
    g = grafo([stop(5.0), _tiempo("barras", 3)], orden=CORTO)
    op = unica(correr(filas, g, config=CON_SLIP))
    assert op["motivo"] == "tiempo"
    assert op["precio_salida"] == pytest.approx(101.0 + SPREAD + SLIP)


def test_el_cierre_parcial_y_el_fin_de_datos_pagan_slippage() -> None:
    parcial = {
        "id": "parcial",
        "tipo": "salida.parcial",
        "entradas": {"orden": "entrada"},
        "params": {"fraccion": {"valor": 0.5}, "objetivo_r": {"valor": 1.0}},
    }
    entrada = 100.8 + SPREAD + SLIP
    filas = [*SENAL, (100.8, 101.0, 100.6, 100.9), (100.9, 102.2, 100.8, 101.5), *plano(3, 101.5)]
    ops = correr(filas, grafo([stop(1.0), parcial]), config=CON_SLIP).operaciones.to_pylist()
    assert [o["motivo"] for o in ops] == ["parcial", "fin_datos"]
    assert ops[0]["precio_salida"] == pytest.approx(entrada + 1.0 - SLIP)
    assert ops[1]["precio_salida"] == pytest.approx(101.5 - SLIP)


def test_el_stop_out_no_paga_slippage() -> None:
    riesgo = {
        "id": "riesgo",
        "tipo": "riesgo.lote_fijo",
        "entradas": {"orden": "entrada"},
        "params": {"lotes": {"valor": 900.0}},
    }
    filas = [*SENAL, (100.8, 101.0, 100.6, 100.9), (100.9, 101.0, 90.0, 100.5), *plano(2, 100.5)]
    op = unica(correr(filas, grafo([stop(50.0)], riesgo=riesgo), config=CON_SLIP))
    assert (op["motivo"], op["precio_salida"]) == ("stop_out", pytest.approx(90.0))


def test_sin_costes_la_salida_tampoco_paga_slippage() -> None:
    filas = [*SENAL, (100.8, 101.0, 100.6, 100.9), (100.9, 101.0, 98.0, 100.0), *plano(2)]
    config = Config(slippage="fijo", slippage_valor=5.0, sin_costes=True)
    op = unica(correr(filas, grafo([stop(1.0)]), config=config))
    assert op["precio_salida"] == pytest.approx(100.8 - 1.0)


def test_el_slippage_aleatorio_de_la_salida_es_el_de_su_barra() -> None:
    filas = [*SENAL, (100.8, 101.0, 100.6, 100.9), (100.9, 101.0, 98.0, 100.0), *plano(2)]
    config = Config(slippage="aleatorio", slippage_valor=10.0, semilla=7)
    m = construir(barras(filas), "M15", "M15", ficha())
    op = unica(ejecutar(grafo([stop(1.0)]), m, config))
    slip = slippage(m, config)
    assert op["precio_entrada"] == pytest.approx(100.8 + SPREAD + slip[6])
    assert op["precio_salida"] == pytest.approx(op["precio_entrada"] - 1.0 - slip[7])


def test_el_lote_cobra_el_slippage_en_el_tiempo_y_en_el_fin_de_datos() -> None:
    n = 6
    o = np.full(n, 100.0)
    slip = np.arange(n) / 100.0
    xp, xi, mot = simular_lote(
        np.array([0, 1]), np.array([1.0, -1.0]), np.array([-np.inf, np.inf]),
        np.array([np.inf, -np.inf]), np.array([3, n + 1]),
        o, o, o, o, o + 1, o + 1, o + 1, o + 1, slip,
    )  # fmt: skip
    assert xi.tolist() == [3, 5]
    assert mot.tolist() == [nu.TIEMPO, nu.FIN_DATOS]
    np.testing.assert_allclose(xp, [100.0 - 0.03, 101.0 + 0.05])


def test_errores_de_compilacion() -> None:
    filas = [*SENAL, *plano(4, 101)]
    m = construir(barras(filas), "M15", "M15", ficha())
    dos_stops = grafo([stop(5.0), {**stop(3.0), "id": "stop2"}])
    with pytest.raises(ErrorCompilacion, match="un stop"):
        ejecutar(dos_stops, m)
    orden = {
        "id": "entrada",
        "tipo": "orden.stop",
        "entradas": {"senal": "cruce"},
        "params": {"direccion": {"valor": "largo"}},
    }
    with pytest.raises(ErrorCompilacion, match="nivel_largo"):
        ejecutar(grafo([stop(5.0)], orden=orden), m)


def test_mercado_sin_ask_ni_spread() -> None:
    t = barras(plano(4)).drop_columns(["ask_open", "ask_high", "ask_low", "ask_close"])
    with pytest.raises(ErrorMercado, match="spread"):
        construir(t, "M15", "M15", ficha())
    m = construir(t, "M15", "M15", ficha(), spread_puntos=10)
    assert m.base.ao[0] == pytest.approx(100.1)


def test_colocacion_al_inicio_del_dia() -> None:
    """La orden se coloca en la apertura del día con la última barra cerrada del anterior,
    aunque falte la barra que cierra el día por calendario (un cierre anticipado)."""
    orden = {
        "id": "entrada",
        "tipo": "orden.stop",
        "entradas": {"senal": "siempre", "nivel_largo": "dia.maximo"},
        "params": {"direccion": {"valor": "largo"}, "colocacion": {"valor": "inicio_dia"}},
    }
    extra = [
        {"id": "siempre", "tipo": "filtro.horario"},
        {"id": "dia", "tipo": "nivel.dia", "params": {"cual": {"valor": "en_curso"}}},
    ]
    nodos_base = [
        n for n in grafo([stop(5.0)]).model_dump()["nodos"] if n["id"] not in ("umbral", "cruce")
    ]
    # Lunes: 60 barras planas con un máximo de 101 (falta el final del día); martes: sube a 102.
    lunes = [*plano(30), (100.0, 101.0, 99.9, 100.0), *plano(29)]
    hueco = 28  # barras que faltan hasta las 22:00 UTC (cierre anticipado)
    filas = [*lunes, *plano(10, 100.5), (100.5, 102.0, 100.4, 101.8), *plano(5, 101.8)]
    ts = [T0 + i * M15 for i in range(len(lunes))]
    ts += [T0 + (len(lunes) + hueco + i) * M15 for i in range(len(filas) - len(lunes))]
    tabla = barras(filas).set_column(0, "ts", pa.array(ts, pa.int64()))
    g = cargar(
        {
            "schema_version": "1.0",
            "id": "inicio-dia",
            "nombre": "inicio de día",
            "timeframe": "M15",
            "nodos": [orden, *extra, *[n for n in nodos_base if n["id"] != "entrada"]],
        }
    )
    op = unica(ejecutar(g, construir(tabla, "M15", "M15", ficha()), SIN_SLIP))
    # El ask llega a 101 en la primera barra del martes que sube (102 + 0,10 de spread).
    assert op["precio_entrada"] == pytest.approx(101.0)
    assert op["k_entrada"] == len(lunes) + 10


# --- Correcciones de la revisión del cierre de la fase 1 ---------------------------------


def test_limite_solo_revisa_el_stop_en_la_barra_de_llenado() -> None:
    """El máximo de la barra que llena una límite larga pudo llegar antes del llenado: el
    objetivo espera a la barra siguiente; el stop sí cuenta (es lo conservador)."""
    orden = {
        "id": "entrada",
        "tipo": "orden.limite",
        "entradas": {"senal": "cruce", "nivel_largo": "nivel"},
        "params": {"direccion": {"valor": "largo"}, "cancelar": {"valor": "nunca"}},
    }
    nivel = {"id": "nivel", "tipo": "nivel.fijo", "params": {"valor": {"valor": 100.5}}}
    g = grafo([stop(5.0), objetivo(1.0)], orden=orden, extra=[nivel])
    # Llena en 100,5; el máximo 102,5 supera el objetivo 101,5 en la misma barra.
    filas = [*SENAL, (101.0, 102.5, 100.3, 101.0), (100.8, 101.6, 100.7, 101.0), *plano(2, 101)]
    op = unica(correr(filas, g))
    assert (op["k_entrada"], op["precio_entrada"]) == (6, pytest.approx(100.5))
    assert (op["motivo"], op["k_salida"]) == ("objetivo", 7)
    # El stop sí se revisa en la barra de llenado.
    filas = [*SENAL, (101.0, 101.2, 94.0, 95.0), *plano(2, 95)]
    op = unica(correr(filas, g))
    assert (op["motivo"], op["k_salida"]) == ("stop", 6)
    assert op["precio_salida"] == pytest.approx(95.5)


def test_stop_out_dentro_de_la_barra() -> None:
    """La barra baja a 90 y se recupera: al cierre la cuenta está sana, pero en el mínimo
    el nivel de margen cayó por debajo del 50 %. Se liquida en el peor precio."""
    riesgo = {
        "id": "riesgo",
        "tipo": "riesgo.lote_fijo",
        "entradas": {"orden": "entrada"},
        "params": {"lotes": {"valor": 900.0}},
    }
    filas = [*SENAL, (100.8, 101.0, 100.6, 100.9), (100.9, 101.0, 90.0, 100.5), *plano(2, 100.5)]
    r = correr(filas, grafo([stop(50.0)], riesgo=riesgo))
    op = unica(r)
    assert (op["motivo"], op["k_salida"]) == ("stop_out", 7)
    assert op["precio_salida"] == pytest.approx(90.0)
    assert "stop_out" in r.eventos.column("evento").to_pylist()


def test_sin_casilla_libre_queda_en_los_eventos() -> None:
    """Tres órdenes límite que nunca se tocan, hasta 100 pendientes cada una: 300 no caben
    en las 256 casillas y las que sobran quedan registradas, no se pierden en silencio."""
    nodos: list[dict[str, Any]] = [
        {"id": "siempre", "tipo": "filtro.horario"},
        {"id": "lejos", "tipo": "nivel.fijo", "params": {"valor": {"valor": 50.0}}},
    ]
    for i in range(3):
        nodos += [
            {
                "id": f"entrada{i}",
                "tipo": "orden.limite",
                "entradas": {"senal": "siempre", "nivel_largo": "lejos"},
                "params": {
                    "direccion": {"valor": "largo"},
                    "cancelar": {"valor": "nunca"},
                    "max_posiciones": {"valor": 100},
                },
            },
            {
                "id": f"riesgo{i}",
                "tipo": "riesgo.lote_fijo",
                "entradas": {"orden": f"entrada{i}"},
                "params": {"lotes": {"valor": 1.0}},
            },
            {
                "id": f"stop{i}",
                "tipo": "salida.stop_fijo",
                "entradas": {"orden": f"entrada{i}"},
                "params": {"distancia": {"valor": 5.0}, "unidad": {"valor": "precio"}},
            },
        ]
    g = cargar(
        {"schema_version": "1.0", "id": "casillas", "nombre": "casillas", "timeframe": "M15",
         "nodos": nodos}
    )  # fmt: skip
    r = correr(plano(120), g)
    eventos = r.eventos.column("evento").to_pylist()
    assert r.operaciones.num_rows == 0
    # Se colocan 3 por barra (una por orden) desde la barra 1: tras 85 barras hay 255; en la
    # 86 cabe una y fallan dos; de la 87 a la 119 fallan las tres en cada barra.
    assert eventos.count("sin_casilla_libre") == 2 + 3 * (119 - 86)


def test_stop_u_objetivo_atr_sin_valor_no_entra() -> None:
    """En el calentamiento del ATR no hay distancia: sin stop o sin objetivo no se entra,
    y queda el evento (antes, sin objetivo, se entraba sin él)."""
    objetivo_atr = {
        "id": "objetivo",
        "tipo": "salida.objetivo_atr",
        "entradas": {"orden": "entrada"},
        "params": {"multiplo": {"valor": 1.0}, "periodo_atr": {"valor": 50}},
    }
    stop_atr = {
        "id": "stop",
        "tipo": "salida.stop_atr",
        "entradas": {"orden": "entrada"},
        "params": {"multiplo": {"valor": 1.0}, "periodo_atr": {"valor": 50}},
    }
    filas = [*SENAL, *plano(4, 101)]
    for salidas in ([stop(5.0), objetivo_atr], [stop_atr]):
        r = correr(filas, grafo(salidas))
        assert r.operaciones.num_rows == 0
        assert "orden_sin_nivel" in r.eventos.column("evento").to_pylist()


def test_conversion_con_la_apertura() -> None:
    """La conversión de un USDJPY se toma de la apertura de cada barra: el motor la usa ya
    en la apertura (tamaño de la entrada), cuando el cierre aún no existe."""
    f = ficha(simbolo="USDJPY", divisa_base="USD", divisa_beneficio="JPY", punto=0.001, digitos=3)
    filas = [(150.0, 151.0, 149.0, 150.5), (150.5, 152.0, 150.0, 151.5)]
    m = construir(barras(filas, 0.0), "M15", "M15", f)
    assert m.conversion == pytest.approx([1 / 150.0, 1 / 150.5])


def test_conversion_con_una_serie_externa_sin_mirar_adelante() -> None:
    """GDAXI gana en EUR: la serie del EURUSD, más lenta que la base, se alinea con el último
    valor conocido en cada barra y nunca con uno posterior."""
    f = ficha(simbolo="GDAXI", divisa_beneficio="EUR")
    filas = plano(4)
    ts = np.array([T0 - M15, T0 + 2 * M15], np.int64)
    conv = SerieConversion(ts, np.array([1.10, 1.20]))
    m = construir(barras(filas), "M15", "M15", f, conversion=conv)
    assert m.conversion == pytest.approx([1.10, 1.10, 1.20, 1.20])
    with pytest.raises(ErrorMercado, match="empieza después"):
        construir(
            barras(filas), "M15", "M15", f, conversion=SerieConversion(ts[1:], np.array([1.20]))
        )
    with pytest.raises(ErrorMercado, match="serie de conversión"):
        construir(barras(filas), "M15", "M15", f)


# --- Estrés para el Monte Carlo de la suite (fase 2) -------------------------------


def test_spread_mult_y_comision_mult() -> None:
    filas = [*SENAL, (100.8, 101.0, 100.6, 100.9), *plano(3, 100.9)]
    g = grafo([stop(5.0)])
    f = ficha(comision_modo="por_lote_ida_vuelta", comision=2.0)
    base = unica(correr(filas, g, f))
    doble = unica(correr(filas, g, f, Config(slippage_valor=0.0, spread_mult=2.0)))
    # Entra al ask: con el spread al doble, 0,10 más caro.
    assert doble["precio_entrada"] == pytest.approx(base["precio_entrada"] + SPREAD)
    assert doble["neto"] == pytest.approx(base["neto"] - SPREAD)
    com = unica(correr(filas, g, f, Config(slippage_valor=0.0, comision_mult=1.5)))
    assert com["comision"] == pytest.approx(1.5 * base["comision"])
    assert unica(correr(filas, g, f, Config(slippage_valor=0.0, spread_mult=1.0))) == base


def test_retraso_de_una_barra() -> None:
    """La misma señal, ejecutada una barra de la estrategia más tarde."""
    filas = [*SENAL, (100.8, 101.0, 100.6, 100.9), (101.2, 101.4, 101.0, 101.3), *plano(3, 101.3)]
    g = grafo([stop(5.0)])
    a = unica(correr(filas, g))
    b = unica(correr(filas, g, config=Config(slippage_valor=0.0, retraso_barras=1)))
    assert (a["k_entrada"], b["k_entrada"]) == (6, 7)
    assert b["precio_entrada"] == pytest.approx(101.2 + SPREAD)


def test_huella_de_costes_distingue_la_comision_corregida() -> None:
    """ADR-0064: la identidad de los costes cambia solo donde el resultado cambia (par que no
    gana en USD con comisión por lote); EURUSD conserva la suya."""
    from core.flujos.backtest import costes_de

    fichas = fichas_ejemplo()
    assert costes_de(fichas["EURUSD"], Config()).comision == "por_lote_ida_vuelta 6.0"
    assert costes_de(fichas["USDJPY"], Config()).comision == "por_lote_ida_vuelta 6.0 USD"
