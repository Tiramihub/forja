"""La campaña (plan de la fase 9): tramos sin fugas, la corrección global, la confirmación a una
cola, las plantillas que entran donde mide la radiografía y el flujo reanudable con su registro."""

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pytest
from scipy import stats

from core.campana import medir
from core.campana.patrones import grafo, patrones
from core.data.almacen import Almacen
from core.data.ficha import fichas_ejemplo
from core.data.tiempo import Calendario
from core.engine.mercado import construir
from core.engine.motor import Config, ejecutar
from core.flujos.campana import campana
from core.trials.registro import Registro
from core.validate.sinteticas import serie_sintetica

HORA = 3600 * 10**9
PRECIOS = ("open", "high", "low", "close", "ask_open", "ask_high", "ask_low", "ask_close")


def con_sesgo_horario(tabla: pa.Table, horas: dict[int, float]) -> pa.Table:
    """Desplaza el log-precio `d` en cada barra que abre a esa hora del bróker, de su apertura a
    su cierre; las barras siguientes heredan el desplazamiento."""
    f = fichas_ejemplo()["EURUSD"]
    ts = tabla.column("ts").to_numpy()
    hora = (Calendario(f.zona_sesion, f.cierre_diario).broker(ts) // HORA) % 24
    salto = np.zeros(len(ts))
    for h, d in horas.items():
        salto[hora == h] = d
    tras = np.exp(np.cumsum(salto))  # factor al cierre de cada barra
    antes = tras / np.exp(salto)  # al abrir
    cols = {}
    for k in tabla.column_names:
        v = tabla.column(k).to_numpy()
        if k in PRECIOS:
            v = v * (antes if k.endswith("open") else tras)
        cols[k] = v
    for lado in ("", "ask_"):
        o, c = cols[f"{lado}open"], cols[f"{lado}close"]
        cols[f"{lado}high"] = np.maximum(cols[f"{lado}high"], np.maximum(o, c))
        cols[f"{lado}low"] = np.minimum(cols[f"{lado}low"], np.minimum(o, c))
    return pa.table(cols, schema=tabla.schema)


def con_reversion_tras_racha(tabla: pa.Table, k: int, d: float) -> pa.Table:
    """Tras `k` barras seguidas al alza, la siguiente pierde `d` de log-precio de su apertura a su
    cierre (y a la baja, gana `d`). Se recorre en orden: el desplazamiento cambia las rachas."""
    o0, c0 = tabla.column("open").to_numpy(), tabla.column("close").to_numpy()
    n = len(o0)
    salto = np.zeros(n)
    signo = np.zeros(n)
    for t in range(n):
        if t >= k and abs(signo[t - k : t].sum()) == k:
            salto[t] = -d * signo[t - 1]
        signo[t] = np.sign(np.log(c0[t] / o0[t]) + salto[t])
    tras = np.exp(np.cumsum(salto))
    antes = tras / np.exp(salto)
    cols = {}
    for nombre in tabla.column_names:
        v = tabla.column(nombre).to_numpy()
        if nombre in PRECIOS:
            v = v * (antes if nombre.endswith("open") else tras)
        cols[nombre] = v
    for lado in ("", "ask_"):
        o, c = cols[f"{lado}open"], cols[f"{lado}close"]
        cols[f"{lado}high"] = np.maximum(cols[f"{lado}high"], np.maximum(o, c))
        cols[f"{lado}low"] = np.minimum(cols[f"{lado}low"], np.minimum(o, c))
    return pa.table(cols, schema=tabla.schema)


def _serie(dias: int, semilla: int) -> pa.Table:
    """Con precios de EURUSD: a 100, 0,01 lotes de su ficha no caben en el margen de la cuenta."""
    return serie_sintetica(dias=dias, semilla=semilla, precio0=1.1, spread=0.00015)


def _mercado(tabla: pa.Table, simbolo: str = "EURUSD") -> Any:
    return construir(tabla, "H1", "H1", fichas_ejemplo()[simbolo])


def test_los_tramos_no_cruzan_la_frontera() -> None:
    m = _mercado(_serie(300, 1))
    t = medir.tramos(m, 0.6)
    ts = m.barra.ts
    d, c = np.flatnonzero(t.descubrimiento), np.flatnonzero(t.confirmacion)
    assert len(d) and len(c) and not (t.descubrimiento & t.confirmacion).any()
    assert (ts[d + 1] < t.frontera_ns).all() and (ts[c] >= t.frontera_ns).all()
    assert c.max() < m.barra.n - 1  # siempre hay barra siguiente que medir


def test_el_descubrimiento_no_lee_la_confirmacion() -> None:
    tabla = _serie(300, 2)
    m = _mercado(tabla)
    t = medir.tramos(m, 0.6)
    pats = patrones("H1")
    base = medir.descubrir(m, pats, t, medir.senales(m, pats))
    # Otros precios después de la frontera: el descubrimiento sale igual.
    tras = pc.greater_equal(tabla.column("ts"), t.frontera_ns).to_numpy(zero_copy_only=False)
    cols = {k: tabla.column(k).to_numpy() for k in tabla.column_names}
    for k in PRECIOS:
        cols[k] = np.where(tras, cols[k] * 1.3, cols[k])
    otra = _mercado(pa.table(cols, schema=tabla.schema))
    t2 = medir.tramos(otra, 0.6)
    assert t2.frontera_ns == t.frontera_ns
    assert [f.a_dict() for f in medir.descubrir(otra, pats, t2, medir.senales(otra, pats))] == [
        f.a_dict() for f in base
    ]


def test_la_correccion_global_es_benjamini_hochberg() -> None:
    rng = np.random.default_rng(0)
    filas = [medir.Descubierto("s", str(k), 100, 0, 0, 0.1, 0.5, float(p), True)
             for k, p in enumerate(rng.uniform(0, 0.02, 50))]  # fmt: skip
    medir.corregir(filas)
    esperado = stats.false_discovery_control([f.p for f in filas])
    assert np.allclose([f.q for f in filas], esperado)
    filas[0].estable = False
    medir.corregir(filas)
    assert not filas[0].hipotesis  # sin estabilidad no hay hipótesis


def test_la_confirmacion_es_a_una_cola_y_cuenta_el_coste() -> None:
    tabla = con_sesgo_horario(_serie(400, 3), {14: 0.003})
    m = _mercado(tabla)
    t = medir.tramos(m, 0.6)
    p = next(x for x in patrones("H1") if x.clave == "hora:14:00")
    sen = medir.senales(m, [p])[p.clave]
    a_favor = medir.confirmar(m, fichas_ejemplo()["EURUSD"], t, sen, +1)
    en_contra = medir.confirmar(m, fichas_ejemplo()["EURUSD"], t, sen, -1)
    assert a_favor.p < 1e-6 < 0.99 < en_contra.p
    assert a_favor.bruto > 0 > en_contra.bruto and a_favor.coste > 0
    assert a_favor.cubre_coste and not en_contra.cubre_coste


def test_el_coste_cuenta_el_spread_de_la_salida() -> None:
    """Como en el cierre diario del bróker: el spread se dispara al abrir las 00:00, justo donde
    sale una operación de las 23:00. Lo paga (medio spread al salir), sea larga o corta."""
    tabla = _serie(300, 9)
    f = fichas_ejemplo()["EURUSD"]
    ts = tabla.column("ts").to_numpy()
    cero = (Calendario(f.zona_sesion, f.cierre_diario).broker(ts) // HORA) % 24 == 0
    cols = {k: tabla.column(k).to_numpy() for k in tabla.column_names}
    for k in ("ask_open", "ask_high", "ask_low", "ask_close"):
        cols[k] = np.where(cero, cols[k] + 0.002, cols[k])
    m = _mercado(pa.table(cols, schema=tabla.schema))
    p = next(x for x in patrones("H1") if x.clave == "hora:23:00")
    otra = next(x for x in patrones("H1") if x.clave == "hora:12:00")
    sen = medir.senales(m, [p, otra])
    a_las_23 = medir.coste_por_operacion(m, f, sen[p.clave], +1)
    assert a_las_23 == medir.coste_por_operacion(m, f, sen[p.clave], -1)
    # Medio spread de 0,002 sobre un precio de 1,1: unos 0,0008 más que a cualquier otra hora.
    assert a_las_23 - medir.coste_por_operacion(m, f, sen[otra.clave], +1) > 0.0007
    # Fase 11: en spot la confirmación solo marca el patrón cuyo retorno medido (la barra de las
    # 00:00) cae en las barras del pico; el de las 23:00 sale al abrir las 00:00, y eso ya lo
    # cobra el coste.
    t = medir.tramos(m, 0.6)
    cero_p = next(x for x in patrones("H1") if x.clave == "hora:00:00")
    s0 = medir.senales(m, [cero_p])[cero_p.clave]
    c00 = medir.confirmar(m, f, t, s0, +1)
    c23 = medir.confirmar(m, f, t, sen[p.clave], +1)
    assert c00.sospechosa and c00.anomalos > 0.9
    assert not c23.sospechosa and c23.anomalos == 0.0


def test_el_precio_medio_no_ve_el_rollover() -> None:
    """El spread se abre por los dos lados a las 23:00 y se cierra a las 00:00: el bid cae y sube
    sin que el precio se mueva. Sobre el bid era un patrón; sobre el medio no hay nada."""
    tabla = _serie(600, 10)
    f = fichas_ejemplo()["EURUSD"]
    ts = tabla.column("ts").to_numpy()
    hora = (Calendario(f.zona_sesion, f.cierre_diario).broker(ts) // HORA) % 24
    cols = {k: tabla.column(k).to_numpy().copy() for k in tabla.column_names}
    w = 0.0004
    cols["close"] = np.where(hora == 23, cols["close"] - w, cols["close"])
    cols["ask_close"] = np.where(hora == 23, cols["ask_close"] + w, cols["ask_close"])
    cols["open"] = np.where(hora == 0, cols["open"] - w, cols["open"])
    cols["ask_open"] = np.where(hora == 0, cols["ask_open"] + w, cols["ask_open"])
    for lado in ("", "ask_"):
        o, c = cols[f"{lado}open"], cols[f"{lado}close"]
        cols[f"{lado}high"] = np.maximum(cols[f"{lado}high"], np.maximum(o, c))
        cols[f"{lado}low"] = np.minimum(cols[f"{lado}low"], np.minimum(o, c))
    m = _mercado(pa.table(cols, schema=tabla.schema))
    t = medir.tramos(m)
    pats = [x for x in patrones("H1") if x.clave in ("hora:22:00", "hora:23:00")]
    filas = {x.patron: x for x in medir.descubrir(m, pats, t, medir.senales(m, pats))}
    assert filas["22:00"].p > 0.01 and filas["23:00"].p > 0.01  # nada sobre el medio
    b = m.barra  # y sobre el bid sí: la barra de las 23:00 cae siempre
    bid = (b.c - b.o) / b.o
    h23 = (b.hora_broker // 60) == 23
    assert bid[h23].mean() < -w / 2 / 1.1


CLAVES = ["hora:14:00", "dia_semana:martes", "rachas:tras 3 barras al alza",
          "regimenes:paseo_aleatorio", "velas:doji (cuerpo < 10 %)"]  # fmt: skip


@pytest.mark.parametrize("clave", CLAVES)
def test_la_plantilla_entra_en_la_barra_que_mide_la_radiografia(clave: str) -> None:
    m = _mercado(_serie(200, 5))
    p = next(x for x in patrones("H1") if x.clave == clave)
    sen = medir.senales(m, [p])[clave]
    ops = ejecutar(grafo(p, "largo", "H1"), m, Config()).operaciones
    entradas = ops.column("entrada_ts").to_numpy()
    esperadas = m.barra.ts[np.flatnonzero(sen[:-1]) + 1]
    assert len(entradas) and set(entradas.tolist()) <= set(esperadas.tolist())
    # Cada barra medida (la siguiente a una señal) cae dentro de una operación, salvo las que
    # cortó el stop; y ninguna operación sigue en una barra que no es del grupo.
    salidas = ops.column("salida_ts").to_numpy()
    dentro = np.zeros(len(esperadas), bool)
    for e, s in zip(entradas, salidas, strict=True):
        dentro |= (esperadas >= e) & (esperadas < s)
    assert dentro.mean() > 0.95
    # Las que faltan son anteriores a la primera operación (el calentamiento del motor) o vienen
    # detrás de un stop: tras saltar, vuelve a entrar una barra más tarde.
    motivos = ops.column("motivo").to_pylist()
    for u in esperadas[~dentro]:
        assert u < entradas[0] or any(s <= u <= s + HORA and "stop" in mo
                                      for s, mo in zip(salidas, motivos, strict=True))  # fmt: skip
    medidas = set(esperadas.tolist())
    for e, s in zip(entradas, salidas, strict=True):
        barras = m.barra.ts[(m.barra.ts >= e) & (m.barra.ts < s)]
        assert set(barras.tolist()) <= medidas


def _almacen(raiz: Path) -> Almacen:
    a = Almacen(raiz)
    plantado = con_sesgo_horario(_serie(900, 7), {14: 0.002, 15: -0.002})
    a.escribir({("EURUSD", "H1"): plantado}, fuente="dukascopy")
    a.escribir({("GBPUSD", "H1"): _serie(900, 8)}, fuente="dukascopy")
    return a


def _validador(veredicto: str) -> Any:
    llamadas: list[Any] = []

    def validar(g: Any, simbolo: str, tf: str, **kw: Any) -> Any:
        llamadas.append((g.id, simbolo, tf))
        inf = SimpleNamespace(motivos=[])
        carpeta = f"validacion-{len(llamadas)}"
        return SimpleNamespace(veredicto=veredicto, informe=inf, carpeta=carpeta)

    validar.llamadas = llamadas  # type: ignore[attr-defined]
    return validar


def test_la_campana_encuentra_lo_plantado_y_se_reanuda(tmp_path: Path) -> None:
    a = _almacen(tmp_path)
    v = _validador("moderado")
    with Registro(tmp_path / "forja.sqlite") as reg:
        r = campana(almacen=a, registro=reg, tfs=["H1"], validador=v)
        n_pruebas = reg._con.execute("SELECT COUNT(*) FROM prueba").fetchone()[0]
    e = r.datos["embudo"]
    assert e["mirados"] > 100 and e["hipotesis"] >= 2 and e["candidatas"] >= 2
    hs = [h for h in r.datos["hipotesis"] if h["confirmada"] and h["cubre_coste"]]
    confirmadas = {(h["simbolo"], h["patron"], h["direccion"]) for h in hs}
    assert ("EURUSD", "14:00", 1) in confirmadas and ("EURUSD", "15:00", -1) in confirmadas
    assert not any(s == "GBPUSD" and pat in ("14:00", "15:00") for s, pat, _ in confirmadas)
    assert (r.carpeta / "informe.html").exists()
    estrategia = next(h["estrategia"] for h in r.datos["hipotesis"] if h.get("estrategia"))
    assert json.loads((r.carpeta / estrategia).read_text("utf-8"))["simbolo_por_defecto"]
    # Relanzarla no repite nada: ni pruebas en el registro ni validaciones.
    llamadas = len(v.llamadas)  # type: ignore[attr-defined]
    with Registro(tmp_path / "forja.sqlite") as reg:
        r2 = campana(almacen=a, registro=reg, tfs=["H1"], validador=v)
        assert reg._con.execute("SELECT COUNT(*) FROM prueba").fetchone()[0] == n_pruebas
        # La estrategia hereda la familia de la campaña: su N cuenta toda la búsqueda.
        from core.graph.hash import hash_familia
        from core.graph.migrar import cargar_fichero

        g = cargar_fichero(r.carpeta / estrategia)
        assert reg.contar(hash_familia(g)) >= e["mirados"]
    assert len(v.llamadas) == llamadas  # type: ignore[attr-defined]
    assert r2.datos == r.datos


def test_las_reglas_de_calendario_puro() -> None:
    """ADR-0055: el control de beta y el azar las tratan aparte."""
    from core.quantlab.escaner import grafo_familia
    from core.validate.significacion import de_calendario

    pats = {p.clave: p for p in patrones("H1")}
    for clave in ("hora:14:00", "dia_semana:lunes", "calendario:ene", "sesiones:Londres (08-13)"):
        assert de_calendario(grafo(pats[clave], "largo", "H1"))
    for clave in ("rachas:tras 3 barras al alza", "regimenes:choque", "senales:RSI < 30"):
        assert not de_calendario(grafo(pats[clave], "largo", "H1"))
    assert not de_calendario(grafo_familia("sesgo_sesion"))  # hora y una EMA: no es calendario


def test_la_api_lista_las_campanas_y_abre_una_candidata(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    from api.app import crear_app
    from workers.tareas import TAREAS

    raiz = tmp_path / "almacen"
    a = _almacen(raiz)
    with Registro(raiz / "forja.sqlite") as reg:
        r = campana(almacen=a, registro=reg, tfs=["H1"], validador=_validador("moderado"))
    h = next(x for x in r.datos["hipotesis"] if x.get("estrategia"))
    with TestClient(crear_app(raiz, TAREAS)) as c:
        lista = c.get("/api/campanas").json()
        assert len(lista) == 1 and lista[0]["embudo"] == r.datos["embudo"]
        carpeta = lista[0]["carpeta"]
        assert carpeta.startswith("resultados/campana-")
        uno = c.post("/api/campanas/estrategia", json={"carpeta": carpeta, "id": h["id"]})
        assert uno.status_code == 201, uno.text
        otra = c.post("/api/campanas/estrategia", json={"carpeta": carpeta, "id": h["id"]})
        assert otra.json()["estrategia"]["id"] == uno.json()["estrategia"]["id"]  # sin duplicar
        assert (
            c.post("/api/campanas/estrategia", json={"carpeta": carpeta, "id": "nada"}).status_code
            == 404
        )
        fuera = c.post("/api/campanas/estrategia", json={"carpeta": "../x", "id": h["id"]})
        assert fuera.status_code == 404


def test_una_validacion_que_falla_se_reintenta(tmp_path: Path) -> None:
    a = _almacen(tmp_path)

    def roto(*_: Any, **__: Any) -> Any:
        raise MemoryError("sin memoria")

    with Registro(tmp_path / "forja.sqlite") as reg:
        r = campana(almacen=a, registro=reg, tfs=["H1"], validador=roto)
        assert {
            h["validacion"].get("error") for h in r.datos["hipotesis"] if "validacion" in h
        } == {"sin memoria"}
        r2 = campana(almacen=a, registro=reg, tfs=["H1"], validador=_validador("robusto"))
    assert r2.datos["embudo"]["candidatas"] == r2.datos["embudo"]["validadas"] > 0


def test_la_sensibilidad_no_mueve_las_coordenadas_de_calendario() -> None:
    """ADR-0055: otra hora es otra hipótesis. El stop sí se mueve."""
    from core.validate.sensibilidad import parametros

    p = next(x for x in patrones("H1") if x.clave == "hora:14:00")
    claves = {q.clave for q in parametros(grafo(p, "largo", "H1"))}
    assert "stop.multiplo" in claves
    assert not any(c.startswith("senal.") for c in claves)


def test_juntar_dos_patrones_es_la_y_de_sus_senales() -> None:
    """Las parejas de la campaña binaria (fase 10) se abren en el lienzo como un solo grafo."""
    from core.campana.patrones import juntar

    pats = {p.clave: p for p in patrones("H1")}
    a, b = pats["rachas:tras 3 barras al alza"], pats["velas:doji (cuerpo < 10 %)"]
    j = juntar([a, b])
    m = _mercado(_serie(200, 3))
    s = medir.senales(m, [a, b, j])
    assert (s[j.clave] == (s[a.clave] & s[b.clave])).all() and s[j.clave].any()
    assert grafo(j, "corto", "H1").id == "campana-rachas-velas-corto"


def test_el_retorno_a_varias_barras_y_sin_solapes() -> None:
    """Fase 12: de la apertura de t + 1 al cierre de t + N, sin mirar más allá; y la selección sin
    solapes elige cada barra al menos N después de la anterior."""
    t = _serie(60, 4)
    m = _mercado(t)
    b = m.barra
    r3 = medir.retorno_a(m, 3)
    k = 100
    assert r3[k] == pytest.approx((b.mc()[k + 3] - b.mo()[k + 1]) / b.mo()[k + 1])
    assert np.isnan(r3[-3:]).all() and np.isfinite(r3[-4])
    assert np.allclose(medir.retorno_siguiente(m)[:-1], medir.retorno_a(m, 1)[:-1])
    s = np.zeros(20, bool)
    s[[0, 1, 2, 5, 6, 9, 15]] = True
    assert medir.sin_solapes(s, 3).nonzero()[0].tolist() == [0, 5, 9, 15]
    assert (medir.sin_solapes(s, 1) == s).all()
    tr = medir.tramos(m, 0.6, 6)
    idx = np.flatnonzero(tr.descubrimiento)
    assert (b.ts[idx + 6] < tr.frontera_ns).all()  # ningún retorno a 6 barras cruza la frontera


def test_la_plantilla_a_varias_barras_sale_por_tiempo_y_exporta() -> None:
    from core.mql.generador import generar

    p = next(x for x in patrones("H1") if x.clave == "hora:10:00")
    g = grafo(p, "largo", "H1", horizonte=6)
    tiempo = next(n for n in g.nodos if n.tipo == "salida.tiempo")
    assert int(tiempo.params["barras"].valor) == 6  # type: ignore[union-attr]
    assert not any(n.tipo == "salida.senal_contraria" for n in g.nodos)
    assert "OnTick" in generar(g)
