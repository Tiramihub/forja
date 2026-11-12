"""La pausa por noticias en el motor (plan de la fase 8, §2): no abre en la ventana de un evento de
las monedas del símbolo, sale con «cerrar» y no mira el futuro."""

import json
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pytest

from core.data.calendario import ESQUEMA
from core.data.ficha import fichas_ejemplo
from core.engine.compilar import ErrorCompilacion
from core.engine.mercado import construir
from core.engine.motor import Config, ejecutar
from core.engine.noticias import ventana
from core.graph.migrar import cargar
from core.validate.sinteticas import serie_sintetica

HORA = 3600 * 10**9
REF = Path(__file__).resolve().parents[1] / "paridad" / "estrategias"


def _mercado(dias: int = 30) -> Any:
    return construir(serie_sintetica(dias=dias, semilla=2), "H1", "H1", fichas_ejemplo()["EURUSD"])


def _calendario(eventos: list[tuple[int, str, int]]) -> Any:
    return pa.table({
        "ts": pa.array([e[0] for e in eventos], pa.int64()),
        "moneda": pa.array([e[1] for e in eventos], pa.string()),
        "importancia": pa.array([e[2] for e in eventos], pa.int8()),
        "evento_id": pa.array(range(len(eventos)), pa.int64()),
        "nombre": pa.array(["e"] * len(eventos), pa.string()),
    }, schema=ESQUEMA)  # fmt: skip


Q = {"minutos_antes": 30, "minutos_despues": 30, "importancia": "alta",
     "monedas": "del_simbolo", "cerrar": "no"}  # fmt: skip


def test_la_ventana_mira_la_apertura_siguiente() -> None:
    m = _mercado()
    ts = m.barra.ts
    # Un evento a las 14:20 de la barra 100: la apertura de la 101 (100 + 1 h) cae en la ventana
    # si está entre 13:50 y 14:50; con barras de 1 h, la que abre a las 14:00.
    ev = int(ts[101]) + 20 * 60 * 10**9
    m.memo["calendario"] = _calendario([(ev, "USD", 3), (int(ts[300]), "JPY", 3),
                                        (int(ts[400]), "EUR", 1)])  # fmt: skip
    v = ventana(m, Q)
    assert np.flatnonzero(v).tolist() == [100]  # el JPY no es de EURUSD y el EUR es de baja
    assert np.flatnonzero(ventana(m, Q | {"monedas": "todas"})).tolist() == [100, 299]
    assert np.flatnonzero(ventana(m, Q | {"importancia": "baja"})).tolist() == [100, 399]
    larga = ventana(m, Q | {"minutos_antes": 90, "minutos_despues": 90})
    assert np.flatnonzero(larga).tolist() == [99, 100, 101]


def _grafo(cerrar: str) -> Any:
    return cargar({
        "schema_version": "1.1", "id": "noticias", "nombre": "noticias", "timeframe": "H1",
        "excepcion_sin_stop": "prueba del Guardian: sale por tiempo",
        "nodos": [
            {"id": "siempre", "tipo": "logica.comparar", "entradas": {"a": "precio.close",
             "b": "precio.close"}, "params": {"operador": {"valor": ">="}}},
            {"id": "compra", "tipo": "orden.mercado", "entradas": {"senal": "siempre"}},
            {"id": "riesgo", "tipo": "riesgo.lote_fijo", "entradas": {"orden": "compra"},
             "params": {"lotes": {"valor": 0.01}}},
            {"id": "salida", "tipo": "salida.tiempo", "entradas": {"orden": "compra"},
             "params": {"modo": {"valor": "barras"}, "barras": {"valor": 6}}},
            {"id": "pausa", "tipo": "guardian.pausa_noticias", "entradas": {"orden": "compra"},
             "params": {"cerrar": {"valor": cerrar}}},
        ],
    })  # fmt: skip


def test_no_abre_en_la_ventana_y_cierra_si_se_pide() -> None:
    m = _mercado()
    ts, i0 = m.barra.ts, m.i0
    eventos = [int(ts[j]) + 10 * 60 * 10**9 for j in (120, 250, 400)]
    m.memo["calendario"] = _calendario([(e, "USD", 3) for e in eventos])
    v = ventana(m, Q)
    ops = ejecutar(_grafo("no"), m, Config(sin_costes=True)).operaciones.to_pylist()
    entradas = {int(np.searchsorted(i0, o["k_entrada"], side="right")) - 1 for o in ops}
    bloqueadas = {j + 1 for j in np.flatnonzero(v)}  # la barra en cuya apertura se entraría
    assert ops and not entradas & bloqueadas
    # Con «cerrar», nada sigue abierto al abrir la barra del evento.
    ops_c = ejecutar(_grafo("si"), m, Config(sin_costes=True)).operaciones.to_pylist()
    for j in bloqueadas:
        k = int(i0[j])
        assert not [o for o in ops_c if o["k_entrada"] < k < o["k_salida"]], j
    assert any(o["motivo"] == "senal_contraria" for o in ops_c)


def test_no_mira_el_futuro() -> None:
    """El bloqueo de la barra j no cambia al añadir barras después: solo dependen de los eventos y
    de la hora de su apertura siguiente."""
    tabla = serie_sintetica(dias=30, semilla=2)
    corto = construir(tabla.slice(0, 400), "H1", "H1", fichas_ejemplo()["EURUSD"])
    largo = construir(tabla, "H1", "H1", fichas_ejemplo()["EURUSD"])
    ev = _calendario([(int(largo.barra.ts[j]) + HORA // 2, "USD", 3) for j in (50, 200, 398, 500)])
    corto.memo["calendario"] = largo.memo["calendario"] = ev
    a, b = ventana(corto, Q), ventana(largo, Q)
    assert (a[:-1] == b[: len(a) - 1]).all()


def test_sin_calendario_no_compila(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    monkeypatch.setenv("FORJA_DATA_STORE", str(tmp_path))
    with pytest.raises(ErrorCompilacion, match="calendario"):
        ejecutar(_grafo("no"), _mercado(5))


def test_la_huella_del_calendario_entra_en_la_prueba(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from core.data import calendario as cal
    from core.flujos.backtest import params_de

    monkeypatch.setenv("FORJA_DATA_STORE", str(tmp_path))
    assert params_de(_grafo("no"))["calendario.sha"] is None
    cal.guardar(tmp_path, _calendario([(10**18, "USD", 3)]), "prueba")
    huella = params_de(_grafo("no"))["calendario.sha"]
    assert huella and len(huella) == 16
    cal.guardar(tmp_path, _calendario([(10**18, "USD", 3), (2 * 10**18, "EUR", 3)]), "otra")
    import os

    os.utime(tmp_path / "calendario" / "calendario.parquet", (1, 1))  # otra fecha, otra huella
    assert params_de(_grafo("no"))["calendario.sha"] != huella


def test_la_regla_de_noticias_de_las_prop_firms(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fase 8, §3: las operaciones que se abren o cierran cerca de una noticia de alta importancia
    del símbolo cuentan como incumplimiento; las de otras monedas o de menos importancia, no."""
    from core.data import calendario as cal
    from core.flujos.propfirm import operaciones_en_noticias

    monkeypatch.setenv("FORJA_DATA_STORE", str(tmp_path))
    ficha = fichas_ejemplo()["EURUSD"]
    minuto = 60 * 10**9
    t0 = 1_700_000_000 * 10**9
    ops = pa.table({
        "orden": ["a", "b", "c", "d"],
        "entrada_ts": [t0, t0 + 100 * minuto, t0 + 200 * minuto, t0 + 300 * minuto],
        "salida_ts": [t0 + 50 * minuto, t0 + 150 * minuto, t0 + 250 * minuto, t0 + 400 * minuto],
        "motivo": ["stop", "stop", "stop", "fin_datos"],
    })  # fmt: skip
    assert operaciones_en_noticias(ops, ficha, 2) is None  # sin calendario
    cal.guardar(tmp_path, _calendario([
        (t0 + 1 * minuto, "USD", 3),     # a: entra a 1 minuto
        (t0 + 151 * minuto, "EUR", 3),   # b: sale a 1 minuto
        (t0 + 200 * minuto, "JPY", 3),   # c: otra moneda
        (t0 + 250 * minuto, "USD", 2),   # c: importancia media
        (t0 + 400 * minuto, "USD", 3),   # d: el final de los datos no es una salida
    ]), "prueba")  # fmt: skip
    r = operaciones_en_noticias(ops, ficha, 2)
    assert r is not None and [x["orden"] for x in r] == ["a", "b"]
    assert "entrada" in r[0] and "salida" in r[1]
    assert operaciones_en_noticias(ops, ficha, 0) == []


def test_un_calendario_nuevo_no_reutiliza_ventanas_viejas() -> None:
    """Revisión del cierre de la fase 8: el mercado del lienzo vive en caché en la API."""
    m = _mercado()
    ts = m.barra.ts
    m.memo["calendario"] = _calendario([(int(ts[101]) + 20 * 60 * 10**9, "USD", 3)])
    assert np.flatnonzero(ventana(m, Q)).tolist() == [100]
    m.memo["calendario"] = _calendario([(int(ts[201]) + 20 * 60 * 10**9, "USD", 3)])
    assert np.flatnonzero(ventana(m, Q)).tolist() == [200]


def test_el_aviso_de_cobertura(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from core.data import calendario as cal
    from core.engine.noticias import aviso_cobertura

    monkeypatch.setenv("FORJA_DATA_STORE", str(tmp_path))
    inicio = 1_700_000_000 * 10**9
    cal.guardar(tmp_path, _calendario([(inicio, "USD", 3)]), "prueba")
    g = _grafo("no")
    assert "no actúa" in (aviso_cobertura(g, inicio - 10**15) or "")
    assert aviso_cobertura(g, inicio + 1) is None
    sin = cargar(json.loads((REF / "01_cruce_ema.json").read_text(encoding="utf-8")))
    assert aviso_cobertura(sin, inicio - 10**15) is None
