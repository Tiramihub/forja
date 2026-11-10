"""El circuito de paridad sin el terminal (§11, plan de la fase 3 §5): configuración del tester,
lectura del volcado del EA, ficha del bróker, comparación de operaciones y el `operar_desde`
del motor. La ejecución real, con MT5, está en `tests/paridad/test_paridad_real.py`."""

from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pytest

from core.data.ficha import fichas_ejemplo
from core.engine.mercado import construir
from core.engine.motor import Config, ejecutar
from core.graph.migrar import cargar_fichero
from core.mql.generador import generar
from core.mql.paridad import (
    OperacionMT5,
    comparar,
    divergencias_de_nodos,
    ficha_de_broker,
    fuente_de_servidor,
    leer_diagnostico,
    leer_volcado,
    operaciones_motor,
)
from core.mql.tester import (
    ConfigTester,
    _registro_de_hoy,
    beneficio_del_informe,
    cuenta_del_terminal,
    ini_tester,
    motivo_del_terminal,
    set_tester,
)

ESTRATEGIA = Path(__file__).resolve().parents[1] / "paridad" / "estrategias" / "01_cruce_ema.json"
H1 = 3600 * 10**9
M15 = H1 // 4
T0 = 1_704_672_000 * 10**9  # lunes 2024-01-08 00:00 UTC


def test_el_ea_vuelca_sus_operaciones() -> None:
    texto = generar(cargar_fichero(ESTRATEGIA))
    assert "input bool   ForjaVolcado = false;" in texto
    # En el tester, el de la paridad; en una cuenta, el del watchdog (por símbolo y cuenta).
    assert '? "Forja\\\\volcado_ref-01-cruce-ema.csv"' in texto
    assert '"Forja\\\\vigilancia_ref-01-cruce-ema_%s_%I64d.csv"' in texto
    assert "FILE_COMMON" in texto and "HistorySelect(0, TimeCurrent())" in texto


def test_ini_del_tester() -> None:
    c = ConfigTester("XAUUSD", "H1", date(2024, 1, 1), date(2024, 12, 31))
    cuenta = ("123", "MetaQuotes-Demo")
    ini = ini_tester("Forja\\ea", c, "Forja\\informe", "ea.set", cuenta)
    for linea in (
        "[Tester]",
        "Expert=Forja\\ea",
        "Symbol=XAUUSD",
        "Period=H1",
        "Model=1",  # 1 minuto OHLC: lo que modela el motor con base M1
        "FromDate=2024.01.01",
        "ToDate=2025.01.01",
        "Deposit=10000",
        "Currency=USD",
        "Leverage=100",
        "ExpertParameters=ea.set",
        "Report=Forja\\informe",
        "ReplaceReport=1",
        "ShutdownTerminal=1",
    ):
        assert linea in ini.splitlines(), linea
    ticks = ConfigTester("XAUUSD", "H1", date(2024, 1, 1), date(2024, 2, 1), modelo="ticks_reales")
    assert "Model=4" in ini_tester("e", ticks, "i", "s", cuenta).splitlines()
    assert set_tester({"ForjaVolcado": "true"}) == "ForjaVolcado=true\n"


def test_el_registro_es_el_del_terminal_no_el_de_metaeditor(tmp_path: Path) -> None:
    logs = tmp_path / "Logs"
    logs.mkdir()
    (logs / "20261102.log").write_text("authorization on X failed (y)", encoding="utf-16")
    (logs / "metaeditor.log").write_text("otra cosa", encoding="utf-16")
    assert "authorization" in _registro_de_hoy(tmp_path)


def test_motivo_del_terminal() -> None:
    linea = "Network\t'1': authorization on MetaQuotes-Demo failed (Invalid account)"
    assert "cuenta" in (motivo_del_terminal(linea) or "")
    assert motivo_del_terminal("GQ\t0\t22:08:34\tTerminal\tstarted") is None


def test_la_cuenta_sale_del_terminal_y_la_contrasena_no_va_en_el_ini(tmp_path: Path) -> None:
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "common.ini").write_text(
        "[Email]\nLogin=correo\n[Common]\nLogin=123\nServer=MetaQuotes-Demo\n[Charts]\nMaxBars=9\n",
        encoding="utf-16",
    )
    assert cuenta_del_terminal(tmp_path) == ("123", "MetaQuotes-Demo")
    assert cuenta_del_terminal(tmp_path / "otra") is None
    c = ConfigTester("XAUUSD", "H1", date(2025, 1, 1), date(2025, 12, 31))
    ini = ini_tester("Forja\\x", c, "Forja\\i", "x.set", ("123", "MetaQuotes-Demo"))
    assert ini.startswith("[Common]\nLogin=123\n\n[Tester]\n")
    assert "Password" not in ini and "Server" not in ini


def test_sin_estrategia_ni_suite_el_comando_lo_dice(capsys: pytest.CaptureFixture[str]) -> None:
    from cli.main import main

    assert main(["paridad", "--desde", "2025-01-01", "--hasta", "2025-02-01"]) == 2
    assert "--suite" in capsys.readouterr().err


def test_el_motivo_es_lo_ultimo_que_paso_con_la_cuenta() -> None:
    fallo = "Network\t'1': authorization on MetaQuotes-Demo failed (Invalid account)"
    entro = "Network\t'2': authorized on MetaQuotes-Demo through Access Point US 1"
    sin_cuenta = "Tester\ttester not started because the account is not specified"
    # Un fallo de hace un rato no explica lo de ahora, si después entró.
    assert motivo_del_terminal(f"{fallo}\n{entro}") is None
    assert "Invalid account" in (motivo_del_terminal(f"{entro}\n{fallo}") or "")
    # Sin contraseña guardada el tester ni lo intenta: el aviso debe decir qué hacer.
    motivo = motivo_del_terminal(f"{fallo}\n{entro}\n{sin_cuenta}") or ""
    assert "cuenta" in motivo and "Guardar contraseña" in motivo


def test_la_fuente_de_los_datos_cumple_el_formato_del_almacen() -> None:
    assert fuente_de_servidor("MetaQuotes-Demo") == "mt5:metaquotes-demo"


@pytest.mark.parametrize(
    ("html", "esperado"),
    [
        ("<td>Total Net Profit:</td>\n<td><b>-123.45</b></td>", -123.45),
        ("<td>Beneficio Neto Total:</td><td><b>1 234.50</b></td>", 1234.5),
        ("<td>nada</td>", None),
    ],
)
def test_beneficio_del_informe(html: str, esperado: float | None) -> None:
    assert beneficio_del_informe(html) == esperado


VOLCADO = """# forja volcado v1
# id=ref-01-cruce-ema
# servidor=MetaQuotes-Demo
ticket,posicion,tiempo_servidor,tipo,entrada,lotes,precio,beneficio,comision,swap,magico,motivo
2,2,1704711600,buy,in,0.10,2000.50,0.00,-0.50,0.00,7,DEAL_REASON_EXPERT
3,2,1704722400,sell,out,0.10,2010.00,95.00,-0.50,-1.00,7,DEAL_REASON_SL
4,4,1704726000,sell,in,0.10,2011.00,0.00,0.00,0.00,8,DEAL_REASON_EXPERT
5,6,1704729600,buy,in,0.20,2012.00,0.00,0.00,0.00,7,DEAL_REASON_EXPERT
6,6,1704733200,sell,out,0.10,2013.00,10.00,0.00,0.00,7,DEAL_REASON_TP
7,6,1704736800,sell,out,0.10,2014.00,20.00,0.00,0.00,7,DEAL_REASON_EXPERT
"""


def test_leer_volcado_junta_las_posiciones() -> None:
    ops = leer_volcado(VOLCADO, "fijo:2")
    assert [o.direccion for o in ops] == [1, -1, 1]
    a, b, c = ops
    # Hora del servidor (UTC+2) a UTC.
    assert a.entrada_ns == (1704711600 - 7200) * 10**9
    assert a.neto == pytest.approx(95.0 - 0.5 - 0.5 - 1.0)
    assert a.precio_salida == 2010.0 and a.cerrada and not b.cerrada
    # Sin salida en el volcado: el tester la cierra después, al acabar. No hay neto que contar.
    assert b.neto == 0.0
    # Una salida parcial es la misma posición.
    assert c.neto == pytest.approx(30.0) and c.lotes == pytest.approx(0.2) and c.cerrada


def _ops(*filas: tuple[int, int, float]) -> pa.Table:
    """(barra de entrada, dirección, neto), como la tabla de operaciones del motor."""
    n = len(filas)
    return pa.table(
        {
            "orden": pa.array([f"o{d}" for _, d, _ in filas], pa.string()),
            "entrada_ts": pa.array([T0 + k * H1 for k, _, _ in filas], pa.int64()),
            "salida_ts": pa.array([T0 + (k + 1) * H1 for k, _, _ in filas], pa.int64()),
            "direccion": pa.array([d for _, d, _ in filas], pa.int8()),
            "lotes": pa.array(np.full(n, 0.1)),
            "precio_entrada": pa.array(np.full(n, 100.0)),
            "precio_salida": pa.array(np.full(n, 101.0)),
            "neto": pa.array([x for _, _, x in filas], pa.float64()),
            "motivo": pa.array(["stop"] * n, pa.string()),
        }
    )


def mt5(*filas: tuple[int, int, float], desfase: int = 0) -> list[OperacionMT5]:
    return [
        OperacionMT5(1000 + i, T0 + k * H1 + desfase, d, 0.1, 100.0, 101.0, T0, x, True)
        for i, (k, d, x) in enumerate(filas)
    ]


def test_comparar_identicas() -> None:
    filas = [(i * 3, 1 if i % 2 else -1, 10.0) for i in range(100)]
    r = comparar(operaciones_motor(_ops(*filas)), mt5(*filas), H1)
    assert r.coincidentes == 100 and r.pct_coincidencia == 100.0 and r.dif_neto_pct == 0.0
    assert r.pasa and r.primera_divergencia is None


def test_comparar_admite_una_barra_y_no_dos() -> None:
    filas = [(i * 5, 1, 10.0) for i in range(100)]
    assert comparar(operaciones_motor(_ops(*filas)), mt5(*filas, desfase=H1), H1).pasa
    r = comparar(operaciones_motor(_ops(*filas)), mt5(*filas, desfase=2 * H1), H1)
    assert r.coincidentes == 0 and not r.pasa


def test_comparar_exige_la_direccion() -> None:
    r = comparar(operaciones_motor(_ops((0, 1, 10.0))), mt5((0, -1, 10.0)), H1)
    assert r.coincidentes == 0
    assert r.primera_divergencia is not None and "largo" in r.primera_divergencia


def test_comparar_criterios_del_95_y_del_5() -> None:
    base = [(i * 3, 1, 10.0) for i in range(100)]
    # 95 de 100 pasan; 94, no. El denominador es el lado con más operaciones.
    assert comparar(operaciones_motor(_ops(*base)), mt5(*base[:95]), H1, neto_max_pct=100).pasa
    r = comparar(operaciones_motor(_ops(*base)), mt5(*base[:94]), H1, neto_max_pct=100)
    assert r.pct_coincidencia == 94.0 and not r.pasa
    assert r.primera_divergencia is not None and "solo en el motor" in r.primera_divergencia
    # Las operaciones coinciden, pero el neto se va más del 5 %.
    caro = [(k, d, 9.0) for k, d, _ in base]
    r = comparar(operaciones_motor(_ops(*base)), mt5(*caro), H1)
    assert r.pct_coincidencia == 100.0 and r.dif_neto_pct == pytest.approx(100 / 9, abs=1e-6)
    assert not r.pasa and "neto" in (r.primera_divergencia or "")


def test_comparar_junta_las_parciales_del_motor() -> None:
    motor = _ops((0, 1, 5.0), (0, 1, 7.0))
    i = motor.schema.get_field_index("motivo")
    motor = motor.set_column(i, "motivo", pa.array(["parcial", "stop"], pa.string()))
    r = comparar(operaciones_motor(motor), mt5((0, 1, 12.0)), H1)
    assert r.n_motor == 1 and r.coincidentes == 1 and r.dif_neto_pct == 0.0


def test_dos_posiciones_que_entran_a_la_vez_no_se_juntan() -> None:
    motor = operaciones_motor(_ops((0, 1, 5.0), (0, 1, 7.0)))
    assert [p.neto for p in motor] == [5.0, 7.0]
    r = comparar(motor, mt5((0, 1, 5.0), (0, 1, 7.0)), H1)
    assert r.n_motor == 2 and r.coincidentes == 2 and r.pasa
    assert r.dinero_movido == 12.0


def test_una_posicion_abierta_al_acabar_no_cuenta_en_el_neto() -> None:
    abierta = OperacionMT5(1, T0, 1, 0.1, 100.0, None, None, 0.0, False)
    r = comparar(operaciones_motor(_ops((0, 1, 40.0))), [abierta], H1)
    assert r.coincidentes == 1 and r.dif_neto_pct == 0.0 and r.neto_motor == 0.0


def test_las_sesiones_de_la_ficha_salen_de_mt5() -> None:
    base = fichas_ejemplo()["XAUUSD"]
    meta = {
        "punto": "0.01",
        "digitos": "2",
        "contrato": "100.0",
        "lote_min": "0.01",
        "lote_max": "50.0",
        "lote_paso": "0.01",
        "stops_nivel": "0",
        "swap_modo": "SYMBOL_SWAP_MODE_POINTS",
        "swap_largo": "-1",
        "swap_corto": "-1",
        "swap_triple": "3",
        "sesiones": "1:3600-82800;5:0-79200;2:0-0",
    }
    s = ficha_de_broker(meta, base).sesiones
    assert [(x.dias, x.desde, x.hasta) for x in s] == [
        (["lunes"], "01:00", "23:00"),
        (["viernes"], "00:00", "22:00"),
    ]
    # Sin ese dato, no se inventa ningún cierre.
    meta.pop("sesiones")
    assert ficha_de_broker(meta, base).sesiones[0].hasta == "24:00"


def test_ficha_del_broker() -> None:
    base = fichas_ejemplo()["XAUUSD"]
    meta = {
        "punto": "0.01000",
        "digitos": "2",
        "contrato": "100.0",
        "lote_min": "0.01",
        "lote_max": "50.0",
        "lote_paso": "0.01",
        "stops_nivel": "20",
        "swap_modo": "SYMBOL_SWAP_MODE_POINTS",
        "swap_largo": "-30.5",
        "swap_corto": "12.0",
        "swap_triple": "3",
        "servidor": "MetaQuotes-Demo",
    }
    f = ficha_de_broker(meta, base)
    assert (
        f.fuente_ficha == "mt5:metaquotes-demo"
        and f.lote_max == 50.0
        and f.stops_nivel_min_puntos == 20
    )
    assert (f.swap_modo, f.swap_largo, f.swap_corto) == ("puntos", -30.5, 12.0)
    assert f.triple_swap_dia == "miercoles"
    # El día del motor es el del servidor: la medianoche de su zona.
    assert (f.zona_sesion, f.cierre_diario) == ("Europe/Athens", "00:00")
    assert f.comision_modo == "ninguna"  # SymbolInfo no la da: el demo de MetaQuotes no cobra
    assert "MetaQuotes-Demo" in (f.nota or "")
    with pytest.raises(ValueError, match="swap"):
        ficha_de_broker(meta | {"swap_modo": "SYMBOL_SWAP_MODE_DISABLED_RARO"}, base)
    # Una cabecera antigua, sin los datos del símbolo, no sirve.
    with pytest.raises(ValueError, match="contrato"):
        ficha_de_broker({"punto": "0.01"}, base)


def _serie(n: int = 96 * 40) -> Any:
    rng = np.random.Generator(np.random.PCG64(5))
    c = 2000 + np.cumsum(rng.normal(0, 2.0, n))
    o = np.r_[c[0], c[:-1]]
    h, lo = np.maximum(o, c) + 1, np.minimum(o, c) - 1
    return pa.table(
        {"ts": T0 + np.arange(n) * M15, "open": o, "high": h, "low": lo, "close": c,
         "ask_open": o + 0.3, "ask_high": h + 0.3, "ask_low": lo + 0.3, "ask_close": c + 0.3,
         "tick_volume": np.ones(n)}
    )  # fmt: skip


def test_operar_desde_no_abre_antes_y_no_cambia_lo_demas() -> None:
    g = cargar_fichero(ESTRATEGIA)
    m = construir(_serie(), "M15", "H1", fichas_ejemplo()["XAUUSD"])
    todas = ejecutar(g, m, Config()).operaciones
    assert todas.num_rows > 2
    corte = int(todas.column("entrada_ts")[todas.num_rows // 2].as_py())
    parte = ejecutar(g, m, Config(operar_desde_ns=corte)).operaciones
    entradas = parte.column("entrada_ts").to_numpy()
    assert len(entradas) and entradas.min() >= corte
    # Las señales de después son las mismas: los indicadores llegan calientes.
    resto = todas.column("entrada_ts").to_numpy()
    assert set(entradas.tolist()) >= {t for t in resto.tolist() if t >= corte + 48 * H1}
    # Por defecto no cambia nada.
    assert ejecutar(g, m, Config(operar_desde_ns=None)).operaciones.equals(todas)


def test_el_diagnostico_se_lee_por_nodo() -> None:
    texto = "tiempo_servidor,a.valor,b.evento\n1735689600,1.5,1.0000000000\n1735693200,nan,0\n"
    ts, v = leer_diagnostico(texto, "eet")
    assert len(ts) == 2 and ts[1] - ts[0] == 3600 * 10**9
    assert v["a.valor"][0] == 1.5 and np.isnan(v["a.valor"][1])
    with pytest.raises(ValueError, match="cabecera"):
        leer_diagnostico("otra cosa\n", "eet")


def test_las_divergencias_de_los_nodos() -> None:
    ts = np.array([1, 2, 3, 4], np.int64) * 10**9
    mt5 = {"a.valor": np.array([np.nan, 2.0, 3.0, 4.0]), "b.evento": np.array([0.0, 1.0, 0.0, 0.0])}
    igual = {"a.valor": np.array([np.nan, 2.0, 3.0000000001, 4.0]), "b.evento": mt5["b.evento"]}
    assert divergencias_de_nodos(ts, mt5, ts, igual) == {}
    # El calentamiento distinto no cuenta si es antes del corte.
    otra = {"a.valor": np.array([1.0, 2.0, 3.0, 4.0]), "b.evento": mt5["b.evento"]}
    assert divergencias_de_nodos(ts, mt5, ts, otra, desde_ns=2 * 10**9) == {}
    assert "a.valor" in divergencias_de_nodos(ts, mt5, ts, otra)
    mal = {"a.valor": igual["a.valor"], "b.evento": np.array([0.0, 0.0, 0.0, 0.0])}
    d = divergencias_de_nodos(ts, mt5, ts, mal)
    assert list(d) == ["b.evento"] and "1 barras" in d["b.evento"]
    assert "no est" in divergencias_de_nodos(ts, mt5, ts, {"b.evento": mt5["b.evento"]})["a.valor"]
    with pytest.raises(ValueError, match="ninguna barra"):
        divergencias_de_nodos(ts, mt5, ts + 10**12, igual)


def test_el_neto_cumple_tambien_sobre_el_dinero_movido() -> None:
    """ADR-0031. Dos posiciones casi iguales y opuestas: neto casi 0, y mucho dinero movido."""
    tester = mt5((0, 1, 100.0), (2, 1, -99.0))  # neto 1, movido 199
    cerca = comparar(operaciones_motor(_ops((0, 1, 101.0), (2, 1, -99.0))), tester, H1)
    assert cerca.dif_neto_pct == pytest.approx(100.0)  # 1 de diferencia sobre un neto de 1
    assert cerca.dinero_movido == 199.0
    assert cerca.dif_movido_pct == pytest.approx(100 / 199)
    assert cerca.pasa
    lejos = comparar(operaciones_motor(_ops((0, 1, 103.0), (2, 1, -99.0))), tester, H1)
    assert lejos.dif_movido_pct is not None and lejos.dif_movido_pct > 1.0 and not lejos.pasa
    assert "neto" in (lejos.primera_divergencia or "")


def test_el_dinero_movido_no_salva_una_mala_coincidencia() -> None:
    tester = mt5((0, 1, 100.0), (2, 1, -99.0))
    r = comparar(operaciones_motor(_ops((0, 1, 1.0))), tester, H1)
    assert r.pct_coincidencia == 50.0 and not r.pasa


def test_sin_dinero_movido_no_hay_ese_porcentaje() -> None:
    r = comparar([], [], H1)
    assert r.dif_movido_pct is None and r.pasa


def test_solapa_holdout(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from datetime import date

    from core.flujos.paridad import solapa_holdout
    from core.trials.registro import Registro

    with Registro(tmp_path / "forja.sqlite") as reg:
        assert solapa_holdout(reg, "XAUUSD", date(2025, 6, 30)) is None  # sin corte aún
        reg.fijar_corte("XAUUSD", "M15", "2025-03-01T00:00:00+00:00")
        assert solapa_holdout(reg, "XAUUSD", date(2025, 2, 27)) is None
        assert solapa_holdout(reg, "XAUUSD", date(2025, 2, 28)) is None  # acaba justo en el corte
        assert solapa_holdout(reg, "XAUUSD", date(2025, 3, 1)) == "2025-03-01T00:00:00Z"
