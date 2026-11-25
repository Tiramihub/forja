"""Fase 22 (ADR-0070): el stop y el objetivo en un precio del grafo, el beneficio/riesgo mínimo y la
salida `medio` de `nivel.dia`.

- Los niveles son PRECIO (ADR-0013) y solo valen con `orden.mercado`.
- El nivel se lee al cierre de la barra de la señal y queda fijo: el stop de cada operación es el
  nivel de esa barra.
- Un nivel del lado equivocado al llenar y un beneficio/riesgo por debajo del mínimo son dos
  descartes con su contador.
- Sin lookahead: cambiar el futuro no cambia ninguna operación anterior.
- Nada cambia para lo que existe: los tres hashes de los grafos del repo, idénticos a la referencia
  tomada antes de tocar el código.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pytest

from core.data.ficha import fichas_ejemplo
from core.engine.compilar import evaluar_series
from core.engine.mercado import construir
from core.engine.motor import Config, ejecutar
from core.graph.catalogo import CATALOGO
from core.graph.hash import hash_completo, hash_familia, hash_logica
from core.graph.migrar import cargar, cargar_fichero
from core.graph.tipos import TipoPuerto
from core.graph.validar import validar, validar_datos

RAIZ = Path(__file__).resolve().parents[2]
MIN = 60 * 10**9
LUNES = np.datetime64("2018-01-01", "D").astype(np.int64) * 86_400 * 10**9
CRT = {x: RAIZ / "docs" / "redes21" / "grafos" / f"crt-oro-d1-{x}.json" for x in ("a", "b")}


def _m1(dias: int = 30, semilla: int = 0) -> pa.Table:
    """M1 de oro sintético, de lunes a viernes (sin fines de semana), con 0,3 de diferencial."""
    rng = np.random.default_rng(semilla)
    ts = []
    for d in range(dias):
        if d % 7 < 5:
            ts.append(LUNES + d * 86_400 * 10**9 + np.arange(1440, dtype=np.int64) * MIN)
    t = np.concatenate(ts)
    c = 1800.0 * np.exp(np.cumsum(rng.normal(0, 0.0006, len(t))))
    o = np.r_[1800.0, c[:-1]]
    h = np.maximum(o, c) + rng.uniform(0, 0.3, len(t))
    lo = np.minimum(o, c) - rng.uniform(0, 0.3, len(t))
    sp = 0.3
    return pa.table({"ts": t, "open": o, "high": h, "low": lo, "close": c, "ask_open": o + sp,
                     "ask_high": h + sp, "ask_low": lo + sp, "ask_close": c + sp,
                     "tick_volume": np.ones(len(t))})  # fmt: skip


def _mercado(t: pa.Table | None = None, tf: str = "H1") -> Any:
    f = fichas_ejemplo()["XAUUSD"]
    return construir(t if t is not None else _m1(), "M1", tf, f, divisa_cuenta="USD")


def _grafo(stop: str | None, objetivo: str | None, rr: float | None = None,
           orden: str = "orden.mercado", direccion: str = "largo") -> dict[str, Any]:  # fmt: skip
    """Entra siempre que está fuera (una posición), con el stop y el objetivo en esos niveles."""
    lado = "nivel_largo" if direccion == "largo" else "nivel_corto"
    n: list[dict[str, Any]] = [
        {"id": "v1", "tipo": "nivel.dia", "params": {"cual": {"valor": "anterior"}}},
        {"id": "hora", "tipo": "filtro.horario"},
        {"id": "entrada", "tipo": orden, "entradas": {"senal": "hora.senal"},
         "params": {"direccion": {"valor": direccion}}},
        {"id": "riesgo", "tipo": "riesgo.porcentaje", "entradas": {"orden": "entrada.orden"},
         "params": {"riesgo_pct": {"valor": 1.0}}},
        {"id": "sale", "tipo": "salida.tiempo", "entradas": {"orden": "entrada.orden"},
         "params": {"modo": {"valor": "barras"}, "barras": {"valor": 6}}},
    ]  # fmt: skip
    if orden != "orden.mercado":
        n[2]["entradas"][lado] = "v1.maximo" if direccion == "largo" else "v1.minimo"
    if stop:
        n.append({"id": "stop", "tipo": "salida.stop_nivel",
                  "entradas": {"orden": "entrada.orden", lado: stop}})  # fmt: skip
    if objetivo:
        n.append({"id": "objetivo", "tipo": "salida.objetivo_nivel",
                  "entradas": {"orden": "entrada.orden", lado: objetivo}})  # fmt: skip
    if rr is not None:
        n.append({"id": "rr", "tipo": "guardian.rr_minimo", "entradas": {"orden": "entrada.orden"},
                  "params": {"minimo": {"valor": rr}}})  # fmt: skip
    return {"schema_version": "1.1", "id": "prueba-niveles", "nombre": "Niveles",
            "timeframe": "H1", "nodos": n}  # fmt: skip


def _codigos(g: dict[str, Any]) -> set[str]:
    return {e.codigo for e in validar_datos(g)}


# --- catálogo y validación ---------------------------------------------------------------------


def test_los_nodos_nuevos_estan_en_el_catalogo_con_niveles_precio() -> None:
    for tipo in ("salida.stop_nivel", "salida.objetivo_nivel"):
        t = CATALOGO.obtener(tipo)
        assert t.exportable
        assert t.entradas_opcionales["nivel_largo"] is TipoPuerto.PRECIO
        assert t.entradas_opcionales["nivel_corto"] is TipoPuerto.PRECIO
    assert CATALOGO.obtener("salida.stop_nivel").es_stop
    assert not CATALOGO.obtener("salida.objetivo_nivel").es_stop
    rr = CATALOGO.obtener("guardian.rr_minimo")
    assert rr.categoria == "guardian" and rr.exportable and "minimo" in rr.params
    assert CATALOGO.obtener("nivel.dia").salidas["medio"] is TipoPuerto.PRECIO


def test_los_grafos_de_la_crt_validan() -> None:
    for ruta in CRT.values():
        g = cargar_fichero(ruta)
        assert validar(g) == []


def test_un_nivel_que_no_es_precio_no_valida() -> None:
    g = _grafo("osc.valor", None)
    g["nodos"].append({"id": "osc", "tipo": "indicador.rsi", "entradas": {"serie": "precio.close"},
                       "params": {"periodo": {"valor": 14}}})  # fmt: skip
    assert _codigos(g) & {"G04", "G05"}


def test_los_niveles_solo_con_orden_a_mercado() -> None:
    assert "G17" in _codigos(_grafo("v1.minimo", None, orden="orden.stop"))
    assert "G17" not in _codigos(_grafo("v1.minimo", "v1.maximo"))


def test_falta_el_nivel_de_la_direccion() -> None:
    g = _grafo("v1.minimo", None)
    g["nodos"][-1]["entradas"] = {"orden": "entrada.orden", "nivel_corto": "v1.maximo"}
    assert "G17" in _codigos(g)


def test_el_minimo_pide_stop_y_objetivo() -> None:
    assert "G17" in _codigos(_grafo("v1.minimo", None, rr=0.5))
    assert "G17" not in _codigos(_grafo("v1.minimo", "v1.maximo", rr=0.5))


# --- el motor --------------------------------------------------------------------------------


def _signal_bar(m: Any, entrada_ts: np.ndarray) -> np.ndarray:
    return np.searchsorted(m.barra.ts, entrada_ts) - 1


def test_el_stop_y_el_objetivo_son_los_niveles_de_la_barra_de_la_senal() -> None:
    m = _mercado()
    g = cargar(json.dumps(_grafo("v1.minimo", "v1.maximo")))
    r = ejecutar(g, m, Config())
    op = r.operaciones
    assert op.num_rows > 20
    ev = evaluar_series(g, m, CATALOGO)
    bajo, alto = ev.resolver("v1.minimo"), ev.resolver("v1.maximo")
    j = _signal_bar(m, op.column("entrada_ts").to_numpy())
    pe = op.column("precio_entrada").to_numpy()
    np.testing.assert_allclose(pe - op.column("dist_stop").to_numpy(), bajo[j], atol=1e-9)
    np.testing.assert_allclose(pe + op.column("dist_objetivo").to_numpy(), alto[j], atol=1e-9)


def test_un_nivel_del_lado_equivocado_no_entra_y_se_cuenta() -> None:
    m = _mercado()
    # el máximo de ayer como stop de un largo: casi siempre por encima de la entrada
    r = ejecutar(cargar(json.dumps(_grafo("v1.maximo", None))), m, Config())
    assert r.descartes["nivel_del_lado_equivocado"] > 0
    assert (r.operaciones.column("dist_stop").to_numpy() > 0).all()
    # y el objetivo por debajo de la entrada, igual
    r2 = ejecutar(cargar(json.dumps(_grafo("v1.minimo", "v1.minimo"))), m, Config())
    assert r2.operaciones.num_rows == 0
    assert r2.descartes["nivel_del_lado_equivocado"] > 0
    # «sin nivel» solo en el calentamiento (el primer día no hay día anterior), igual en los dos
    assert r2.descartes["orden_sin_nivel"] == r.descartes["orden_sin_nivel"]


def test_el_beneficio_riesgo_minimo_descarta_y_se_cuenta() -> None:
    m = _mercado()
    sin = ejecutar(cargar(json.dumps(_grafo("v1.minimo", "v1.maximo"))), m, Config())
    con = ejecutar(cargar(json.dumps(_grafo("v1.minimo", "v1.maximo", rr=1.5))), m, Config())
    assert con.descartes["beneficio_riesgo_minimo"] > 0
    assert sin.descartes["beneficio_riesgo_minimo"] == 0
    op = con.operaciones
    d_s, d_o = op.column("dist_stop").to_numpy(), op.column("dist_objetivo").to_numpy()
    assert (d_o >= 1.5 * d_s - 1e-9).all()


def test_un_corto_con_niveles() -> None:
    m = _mercado()
    r = ejecutar(cargar(json.dumps(_grafo("v1.maximo", "v1.minimo", direccion="corto"))), m,
                 Config())  # fmt: skip
    op = r.operaciones
    assert op.num_rows > 20
    ev = evaluar_series(cargar(json.dumps(_grafo("v1.maximo", "v1.minimo", direccion="corto"))),
                        m, CATALOGO)  # fmt: skip
    j = _signal_bar(m, op.column("entrada_ts").to_numpy())
    pe = op.column("precio_entrada").to_numpy()
    np.testing.assert_allclose(pe + op.column("dist_stop").to_numpy(), ev.resolver("v1.maximo")[j],
                               atol=1e-9)  # fmt: skip


def test_medio_es_la_mitad_del_dia() -> None:
    m = _mercado()
    g = cargar(json.dumps(_grafo("v1.minimo", "v1.medio")))
    ev = evaluar_series(g, m, CATALOGO)
    mitad = (ev.resolver("v1.maximo") + ev.resolver("v1.minimo")) / 2
    np.testing.assert_allclose(ev.resolver("v1.medio"), mitad)


@pytest.mark.parametrize("lectura", ["a", "b"])
def test_sin_lookahead_en_la_crt(lectura: str) -> None:
    """Cambiar los precios desde un día no cambia ninguna operación que acabe antes."""
    t = _m1(dias=120, semilla=3)
    g = cargar_fichero(CRT[lectura])
    m = _mercado(t, "D1")
    r = ejecutar(g, m, Config())
    corte = int(m.barra.ts[60])
    cols = {c: t.column(c).to_numpy().copy() for c in t.column_names}
    desde = cols["ts"] >= corte
    for c in cols:
        if c not in ("ts", "tick_volume"):
            cols[c][desde] *= 1.05
    r2 = ejecutar(g, _mercado(pa.table(cols), "D1"), Config())

    def antes(x: Any) -> list[tuple[int, float, float]]:
        o = x.operaciones
        s = o.column("salida_ts").to_numpy()
        e = o.column("entrada_ts").to_numpy()
        pe = o.column("precio_entrada").to_numpy()
        ps = o.column("precio_salida").to_numpy()
        return [(int(e[k]), float(pe[k]), float(ps[k])) for k in range(len(s)) if s[k] < corte]

    assert antes(r) == antes(r2)


def test_la_crt_genera_operaciones_en_los_dos_lados() -> None:
    m = _mercado(_m1(dias=400, semilla=5), "D1")
    r = ejecutar(cargar_fichero(CRT["a"]), m, Config())
    lados = set(r.operaciones.column("direccion").to_pylist())
    assert r.operaciones.num_rows > 0 and lados <= {1, -1}


# --- lo que existe no cambia ----------------------------------------------------------------


def test_los_hashes_de_los_grafos_del_repo_no_cambian() -> None:
    antes = json.loads((RAIZ / "tests" / "fixtures" / "hashes_fase22.json").read_text("utf-8"))
    assert len(antes) > 100
    for rel, (hl, hf, hc) in antes.items():
        g = cargar_fichero(RAIZ / rel)
        assert (hash_logica(g), hash_familia(g), hash_completo(g)) == (hl, hf, hc), rel


def test_sin_el_nivel_del_otro_lado_no_hay_espejo() -> None:
    """La suite mide el espejo (ADR-0005) cambiando largo por corto: un stop en un nivel con solo
    el nivel de su lado no tiene espejo, como una pendiente de un solo lado."""
    from core.validate.significacion import tiene_espejo

    assert not tiene_espejo(cargar(json.dumps(_grafo("v1.minimo", "v1.maximo"))))
    assert not tiene_espejo(cargar_fichero(CRT["b"]))
    con_los_dos = _grafo("v1.minimo", "v1.maximo")
    for n in con_los_dos["nodos"]:
        if n["tipo"] == "salida.stop_nivel":
            n["entradas"]["nivel_corto"] = "v1.maximo"
        if n["tipo"] == "salida.objetivo_nivel":
            n["entradas"]["nivel_corto"] = "v1.minimo"
    assert tiene_espejo(cargar(json.dumps(con_los_dos)))
