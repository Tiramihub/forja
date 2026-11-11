"""El watchdog (plan de la fase 6, §3): el volcado del EA en la cuenta demo frente al motor."""

import numpy as np

from core.engine.mercado import construir
from core.engine.motor import Config, ejecutar
from core.flujos.vigilancia import vigilar_con_datos
from core.validate.sinteticas import Ventaja, serie_sintetica
from tests.calibration import estrategias as e

M1 = 60 * 10**9


CABECERA = (
    "ticket,posicion,tiempo_servidor,tipo,entrada,lotes,precio,"
    "beneficio,comision,swap,magico,motivo"
)


def _volcado(ops: list[dict]) -> str:  # type: ignore[type-arg]
    """El CSV del EA a partir de operaciones del motor (hora del servidor = UTC)."""
    filas = ["# forja volcado v1", CABECERA]
    for i, o in enumerate(ops):
        tipo_in, tipo_out = ("buy", "sell") if o["direccion"] > 0 else ("sell", "buy")
        lotes = o["lotes"]
        entra, sale = o["entrada_ts"] // 10**9, o["salida_ts"] // 10**9
        filas.append(f"{2 * i},{i},{entra},{tipo_in},in,{lotes},{o['precio_entrada']},0,0,0,1,x")
        px, neto = o["precio_salida"], o["neto"]
        filas.append(f"{2 * i + 1},{i},{sale},{tipo_out},out,{lotes},{px},{neto},0,0,1,x")
    return chr(10).join(filas) + chr(10)


def test_el_watchdog_avisa_cuando_el_ea_se_separa() -> None:
    tabla = serie_sintetica(
        dias=120, semilla=5, tf="M1", ventaja=Ventaja(hora=10, barras=4, delta=0.004)
    )
    ficha = e.ficha_sintetica()
    grafo = e.ventaja()
    ts = tabla.column("ts").to_numpy()
    desde = int(ts[0]) + 60 * 86_400 * 10**9
    m = construir(tabla, "M1", grafo.timeframe, ficha)
    esperadas = ejecutar(grafo, m, Config(slippage_valor=0.0, operar_desde_ns=desde,
                                          como_tester=True)).operaciones.to_pylist()  # fmt: skip
    assert len(esperadas) > 20
    v = vigilar_con_datos(grafo, tabla, ficha, desde, _volcado(esperadas), "fijo:0")
    assert not v.alerta and v.resultado.pct_coincidencia == 100.0
    # El EA se saltó la mitad de las operaciones: alerta.
    v2 = vigilar_con_datos(grafo, tabla, ficha, desde, _volcado(esperadas[::2]), "fijo:0")
    assert v2.alerta and v2.resultado.pct_coincidencia < 95.0
    # El motor esperaba operaciones y el EA no hizo ninguna: alerta (¿está puesto?).
    v3 = vigilar_con_datos(grafo, tabla, ficha, desde, _volcado([]), "fijo:0")
    assert v3.alerta and "no ha hecho ninguna" in v3.avisos[0]
    # Recién puesto, sin nada esperado aún: aviso, sin alerta.
    v4 = vigilar_con_datos(grafo, tabla, ficha, int(ts[-1]) - 3600 * 10**9, _volcado([]), "fijo:0")
    assert not v4.alerta and v4.avisos
    assert np.isfinite(v.resultado.neto_motor)


def test_la_deriva_del_ea_y_sus_alertas(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Fase 7b: la curva real del EA contra el abanico de su validación; lo que se sale avisa."""
    import json

    from core.flujos.vigilancia import _alertas, _deriva
    from core.vivo import alertas

    monkeypatch.setenv("FORJA_SIN_NOTIFICACIONES", "1")
    tabla = serie_sintetica(
        dias=120, semilla=5, tf="M1", ventaja=Ventaja(hora=10, barras=4, delta=0.004)
    )
    ficha, grafo = e.ficha_sintetica(), e.ventaja()
    ts = tabla.column("ts").to_numpy()
    desde = int(ts[0]) + 60 * 86_400 * 10**9
    m = construir(tabla, "M1", grafo.timeframe, ficha)
    esperadas = ejecutar(grafo, m, Config(slippage_valor=0.0, operar_desde_ns=desde,
                                          como_tester=True)).operaciones.to_pylist()  # fmt: skip
    v = vigilar_con_datos(grafo, tabla, ficha, desde, _volcado(esperadas), "fijo:0")
    assert len(v.netos_reales) == len([o for o in esperadas if o["motivo"] != "fin_datos"])
    total = sum(v.netos_reales)
    # Un abanico cuyo 5 % está muy por encima de lo que hizo el EA: deriva por abajo, rojo.
    val = tmp_path / "resultados" / "validacion-y"
    val.mkdir(parents=True)
    alto = 10_000 + total + 1_000
    (val / "informe.json").write_text(json.dumps({"motor": {"capital": 10_000.0}, "montecarlo": {
        "abanico": {"operacion": [1, 500], "p5": [alto] * 2, "p25": [alto + 1] * 2,
                    "p50": [alto + 2] * 2, "p75": [alto + 3] * 2, "p95": [alto + 4] * 2}}}),
        encoding="utf-8")  # fmt: skip
    d = _deriva(tmp_path, "resultados/validacion-y", v)
    assert d is not None and d.color == "rojo" and d.fuera == "abajo"
    _alertas(tmp_path, grafo, v, d.color, "verde", d)
    assert any("semáforo en rojo" in a["texto"] for a in alertas.leer(tmp_path))
    # Revisión del cierre de la 7b: la alerta del watchdog solo al empezar, no en cada vigilancia.
    v.alerta = True
    _alertas(tmp_path, grafo, v, "rojo", "rojo", d)
    _alertas(tmp_path, grafo, v, "rojo", "rojo", d, alerta_antes=True)
    assert sum("se separa" in a["texto"] for a in alertas.leer(tmp_path)) == 1
    assert _deriva(tmp_path, None, v) is None
