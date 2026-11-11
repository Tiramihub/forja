"""La operación (plan de la fase 7, §5): paper trading con el mismo motor, deriva contra el abanico,
semáforo y alertas. Sin red: las klines de Binance llegan con un `abrir` falso."""

import io
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from core.data.ficha import fichas_ejemplo
from core.data.remuestreo import TF_NS
from core.engine.mercado import construir
from core.engine.motor import Config, ejecutar
from core.graph.migrar import cargar
from core.validate.particion import recortar
from core.validate.sinteticas import serie_sintetica
from core.vivo import alertas
from core.vivo.binance import klines
from core.vivo.deriva import Abanico, deriva
from core.vivo.papel import calentamiento_ns, nuevas_cerradas, paso

REF = Path(__file__).resolve().parents[1] / "paridad" / "estrategias"


def _grafo() -> Any:
    d = json.loads((REF / "01_cruce_ema.json").read_text(encoding="utf-8"))
    for n in d["nodos"]:
        if n["tipo"] == "salida.stop_fijo":
            n["params"]["distancia"]["valor"] = 1.0  # la serie sintética ronda 100
    return cargar(d)


def test_el_papel_barra_a_barra_da_lo_mismo_que_el_backtest() -> None:
    """Sobre barras grabadas: el papel, avanzando de barra en barra, acaba con las mismas
    operaciones que el backtest de esas barras operando desde el mismo momento."""
    tabla = serie_sintetica(dias=200, semilla=5)
    ficha = fichas_ejemplo()["XAUUSD"]
    g = _grafo()
    ts = tabla.column("ts").to_numpy()
    desde = int(ts[0]) + calentamiento_ns("H1") + 30 * 86_400 * 10**9
    estado = None
    nuevas: list[dict[str, Any]] = []
    # El papel ve las barras una a una (cada 6 horas para no tardar); al final, todas.
    for corte in [*range(int(np.searchsorted(ts, desde)) + 1, len(ts), 6), len(ts)]:
        ahora = paso(g, tabla.slice(0, corte), "H1", ficha, desde)
        nuevas += nuevas_cerradas(estado, ahora)
        estado = ahora
    assert estado is not None
    m = construir(recortar(tabla, desde - calentamiento_ns("H1"), int(ts[-1]) + TF_NS["H1"],
                           TF_NS["H1"]), "H1", "H1", ficha)  # fmt: skip
    bt = ejecutar(g, m, Config(operar_desde_ns=desde)).operaciones.to_pylist()
    cerradas_bt = [x for x in bt if x["motivo"] != "fin_datos"]
    assert len(cerradas_bt) > 5
    assert [x["neto"] for x in estado.cerradas] == [x["neto"] for x in cerradas_bt]
    assert estado.balance == pytest.approx(10_000 + sum(x["neto"] for x in cerradas_bt))
    # Cada operación cerrada se avisó una vez, en el paso en que se cerró.
    assert len(nuevas) == len(estado.cerradas)


def test_la_barra_que_se_esta_formando_no_entra() -> None:
    tabla = serie_sintetica(dias=60, semilla=5)
    ts = tabla.column("ts").to_numpy()
    g = _grafo()
    desde = int(ts[0]) + calentamiento_ns("H1")
    ficha = fichas_ejemplo()["XAUUSD"]
    a = paso(g, tabla, "H1", ficha, desde, ahora_ns=int(ts[-1]) + 60 * 10**9)  # a media barra
    b = paso(g, tabla.slice(0, len(ts) - 1), "H1", ficha, desde)
    assert a.hasta == b.hasta and a.barras == b.barras


ABANICO = Abanico(
    operacion=[1, 10, 20],
    p5=[9_900, 9_700, 9_600], p25=[9_950, 9_900, 9_900], p50=[10_010, 10_100, 10_200],
    p75=[10_050, 10_300, 10_500], p95=[10_100, 10_500, 10_800], capital=10_000,
)  # fmt: skip


def test_deriva_y_semaforo_con_un_abanico_conocido() -> None:
    assert ABANICO.en(15) == pytest.approx((-350, -100, 150, 400, 650))
    assert deriva([10.0] * 10, ABANICO).color == "verde"
    amarillo = deriva([-15.0] * 10, ABANICO)  # −150: entre el 5 % (−300) y el 25 % (−100)
    assert amarillo.color == "amarillo" and amarillo.fuera is None
    rojo = deriva([-40.0] * 10, ABANICO)
    assert rojo.color == "rojo" and rojo.fuera == "abajo"
    arriba = deriva([60.0] * 10, ABANICO)
    assert arriba.fuera == "arriba" and arriba.color == "verde"
    assert deriva([1.0] * 3, ABANICO).color == "sin_datos"
    assert deriva([10.0] * 10, ABANICO, alerta_vigilancia=True).color == "rojo"
    lejos = deriva([10.0] * 30, ABANICO)
    assert lejos.mas_alla_del_abanico and lejos.banda == ABANICO.en(20)


class _Respuesta(io.BytesIO):
    def __enter__(self) -> _Respuesta:
        return self

    def __exit__(self, *a: Any) -> None:
        self.close()


def test_klines_de_binance_sin_la_que_no_ha_cerrado() -> None:
    pedidas: list[str] = []
    minuto = 60_000

    def abrir(pet: Any, timeout: float) -> _Respuesta:
        pedidas.append(pet.full_url)
        filas = [[t, "1", "2", "0.5", "1.5", "10", t + minuto - 1]
                 for t in (base, base + minuto, base + 2 * minuto)]  # fmt: skip
        return _Respuesta(json.dumps(filas).encode())

    base = 1_700_000_040_000
    t = klines("btcusdt", "M1", base, base + 2 * minuto + 30_000, abrir=abrir)  # la 3.ª no cerró
    assert t.num_rows == 2
    assert t.column("ts").to_pylist() == [base * 10**6, (base + minuto) * 10**6]
    assert "symbol=BTCUSDT" in pedidas[0] and "interval=1m" in pedidas[0]
    assert "data-api.binance.vision" in pedidas[0]


def test_las_alertas_van_al_panel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FORJA_SIN_NOTIFICACIONES", "1")
    monkeypatch.delenv("FORJA_TELEGRAM_TOKEN", raising=False)
    alertas.avisar(tmp_path, "info", "papel:x", "empieza")
    alertas.avisar(tmp_path, "alerta", "deriva:x", "fuera de la banda")
    [ultima, primera] = alertas.leer(tmp_path)
    assert ultima["nivel"] == "alerta" and primera["texto"] == "empieza"
    (tmp_path / "vivo" / "alertas.jsonl").open("a", encoding="utf-8").write("{roto\n")
    assert len(alertas.leer(tmp_path)) == 2


def test_la_sesion_de_papel_de_punta_a_punta(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Crear, actualizar con barras que van llegando (un `bajar` falso), alertas, interruptor."""
    from core.vivo import sesion

    monkeypatch.setenv("FORJA_SIN_NOTIFICACIONES", "1")
    tabla = serie_sintetica(dias=120, semilla=5)  # XAUUSD sintético, se usa como si fuera BTC
    ts = tabla.column("ts").to_numpy()
    paso_ns = TF_NS["M15"]
    # La serie es H1; el papel de una estrategia H1 pide M15: se reparte cada hora en cuatro.
    filas = {c: np.repeat(tabla.column(c).to_numpy(), 4)
             for c in ("open", "high", "low", "close", "tick_volume")}  # fmt: skip
    t15 = (np.repeat(ts, 4) + np.tile(np.arange(4) * paso_ns, len(ts))).astype(np.int64)
    import pyarrow as pa

    from core.data.formato import a_canonico

    m15 = a_canonico(pa.table({"ts": t15, **filas}))
    pedidas: list[tuple[int, int]] = []

    def bajar(simbolo: str, tf: str, desde_ms: int, ahora_ms: int) -> Any:
        assert simbolo == "BTCUSDT" and tf == "M15"
        pedidas.append((desde_ms, ahora_ms))
        t = m15.column("ts").to_numpy() // 10**6
        sel = (t >= desde_ms) & (t + paso_ns // 10**6 <= ahora_ms)
        return m15.filter(pa.array(sel))

    g = _grafo()
    desde = int(ts[0]) + calentamiento_ns("H1") + 5 * 86_400 * 10**9
    ruta_val = tmp_path / "resultados" / "validacion-x"
    ruta_val.mkdir(parents=True)
    (ruta_val / "informe.json").write_text(json.dumps({
        "motor": {"capital": 10_000.0},
        "montecarlo": {"abanico": {"operacion": [1, 200], "p5": [9_999, 9_998],
                                   "p25": [9_999.5, 9_999], "p50": [10_000, 10_000],
                                   "p75": [10_001, 10_002], "p95": [10_002, 10_004]}},
    }), encoding="utf-8")  # fmt: skip
    sid = sesion.crear(tmp_path, g, "btcusdt", validacion="resultados/validacion-x",
                       desde_ns=desde)  # fmt: skip
    ahora = desde + 20 * 86_400 * 10**9
    r1 = sesion.actualizar(tmp_path, sid, ahora_ns=ahora, bajar=bajar)
    r2 = sesion.actualizar(tmp_path, sid, ahora_ns=ahora + 40 * 86_400 * 10**9, bajar=bajar)
    assert r1["nuevas"] > 0 and pedidas[1][0] > pedidas[0][0]  # la 2.ª pide solo lo nuevo
    e = sesion.leer(tmp_path, sid)["estado"]
    assert e["operaciones"] >= r1["estado"]["operaciones"] and e["color"] in (
        "verde", "amarillo", "rojo")  # fmt: skip
    assert r2["estado"]["deriva"]["banda"] is not None
    # La validación también puede venir relativa a resultados (como la da el resumen).
    assert sesion.abanico_de(tmp_path, "validacion-x") == sesion.abanico_de(
        tmp_path, "resultados/validacion-x"
    )
    assert sesion.abanico_de(tmp_path, "../../fuera") is None
    textos = [a["texto"] for a in alertas.leer(tmp_path)]
    assert any("cerrada" in t for t in textos)
    [fila] = sesion.listar(tmp_path)
    assert fila["id"] == sid and "estrategia" not in fila
    sesion.parar(tmp_path, sid)
    assert sesion.leer(tmp_path, sid)["parada"]
    assert sesion.bucle(tmp_path, sid, dormir=lambda s: None) == {}  # parado: no da vueltas
    with pytest.raises(sesion.ErrorSesion):
        sesion.crear(tmp_path, g, "XAUUSD")  # el resto de activos, por el EA de la demo
    with pytest.raises(sesion.ErrorSesion):
        sesion.leer(tmp_path, "../../x")


def _papel_falso(opciones: dict[str, Any], progreso: Any) -> dict[str, Any]:
    return {"sesion": opciones["sesion"]}


def test_las_rutas_de_la_operacion(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from fastapi.testclient import TestClient

    from api.app import crear_app
    from core.vivo import sesion

    monkeypatch.setenv("FORJA_SIN_NOTIFICACIONES", "1")
    from workers.cola import Tarea

    # El papel no corre en la prueba (iría a la red): una tarea falsa con el mismo nombre.
    falsa = Tarea("tests.unit.test_vivo:_papel_falso", pesada=False)
    app = crear_app(tmp_path, tareas={"papel": falsa}, ligeros=1, web=None)
    with TestClient(app) as c:
        p = c.post("/api/proyectos", json={"nombre": "cripto"}).json()
        e = c.post(f"/api/proyectos/{p['id']}/estrategias", json={"nombre": "cruce"}).json()
        g = json.loads((REF / "01_cruce_ema.json").read_text(encoding="utf-8"))
        v = c.post(f"/api/estrategias/{e['id']}/versiones", json={"grafo": g, "comentario": ""})
        assert v.status_code in (200, 201), v.text
        r = c.post("/api/vivo/sesiones", json={"estrategia": e["id"], "numero": 1,
                                               "simbolo": "BTCUSDT"})  # fmt: skip
        assert r.status_code == 202, r.text
        sid = r.json()["sesion"]
        assert r.json()["trabajo"]["tipo"] == "papel"
        assert [x["id"] for x in c.get("/api/vivo/sesiones").json()] == [sid]
        assert c.post(f"/api/vivo/sesiones/{sid}/parar").json()["parada"]
        assert any("Interruptor" in a["texto"] for a in c.get("/api/vivo/alertas").json())
        assert c.get("/api/vivo/sesiones/zzz").status_code == 404
        r = c.post("/api/vivo/sesiones", json={"estrategia": e["id"], "numero": 1,
                                               "simbolo": "XAUUSD"})  # fmt: skip
        assert r.status_code == 422 and "EA" in r.json()["detail"]
    assert sesion.leer(tmp_path, sid)["parada"]


def test_el_interruptor_del_ea(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """La orden de parar al EA es un fichero en la carpeta común de MT5; el watchdog la enseña."""
    from fastapi.testclient import TestClient

    from api.app import crear_app
    from core.vivo import interruptor

    monkeypatch.setenv("FORJA_SIN_NOTIFICACIONES", "1")
    comun = tmp_path / "Common" / "Files" / "Forja"
    monkeypatch.setattr(interruptor, "carpeta_comun", lambda: comun)
    vig = tmp_path / "resultados" / "vigilancia-ref-01"
    vig.mkdir(parents=True)
    (vig / "vigilancia.json").write_text(json.dumps({
        "estrategia": "ref-01", "ea_id": "ref-01", "simbolo": "EURUSD", "alerta": False,
        "color": "verde", "resultado": {"pct_coincidencia": 100.0}, "netos_reales": [1.0],
    }), encoding="utf-8")  # fmt: skip
    with TestClient(crear_app(tmp_path, tareas={}, ligeros=1, web=None)) as c:
        assert c.post("/api/vivo/ea/ref-01/parar").json()["parado"]
        assert (comun / "parar_ref-01.txt").exists()
        [v] = c.get("/api/vivo/vigilancias").json()
        assert v["parado"] and v["color"] == "verde" and v["coincidencia"] == 100.0
        assert not c.post("/api/vivo/ea/ref-01/reanudar").json()["parado"]
        assert not (comun / "parar_ref-01.txt").exists()
        assert c.post("/api/vivo/ea/..%2Fx/parar").status_code in (404, 422)
    with pytest.raises(ValueError):
        interruptor.parar_ea(comun, "../fuera")


def test_revision_del_cierre_7b(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Un papel cuyo proceso murió se ve como tal; otro capital se compara en %; la lista lee
    solo el resumen."""
    from core.flujos.backtest import a_ns
    from core.vivo import sesion

    monkeypatch.setenv("FORJA_SIN_NOTIFICACIONES", "1")
    g = _grafo()
    d = {"estrategia": {"timeframe": "H1"}, "creada": "2026-01-01T00:00:00Z", "estado": None}
    ahora = a_ns("2026-01-01T00:30:00Z")
    assert not sesion._parado_sin_aviso(d, ahora)
    assert sesion._parado_sin_aviso(d, ahora + 2 * 3600 * 10**9)  # 3 barras M15 y algo
    d["estado"] = {"actualizado": "2026-01-01T02:00:00Z"}
    assert not sesion._parado_sin_aviso(d, ahora + 2 * 3600 * 10**9)

    val = tmp_path / "resultados" / "validacion-z"
    val.mkdir(parents=True)
    (val / "informe.json").write_text(json.dumps({"motor": {"capital": 10_000.0}, "montecarlo": {
        "abanico": {"operacion": [1, 100], "p5": [9_000] * 2, "p25": [9_500] * 2,
                    "p50": [10_000] * 2, "p75": [10_500] * 2, "p95": [11_000] * 2}}}),
        encoding="utf-8")  # fmt: skip
    sid = sesion.crear(
        tmp_path, g, "BTCUSDT", capital=2_000.0, validacion="resultados/validacion-z"
    )
    s = sesion.leer(tmp_path, sid)
    from core.vivo.papel import EstadoPapel

    # 10 operaciones de −30 con 2.000: −300 (−15 %); en la escala del abanico, −1.500 < p5 (−1.000).
    e = EstadoPapel("x", 1, 1_700.0, 1_700.0, cerradas=[{"neto": -30.0}] * 10)
    r = sesion._deriva(tmp_path, s, e)
    assert r is not None and r.color == "rojo" and "% del capital" in r.motivos[-1]
    (sesion.carpeta(tmp_path, sid) / "resumen.json").write_text(json.dumps({"color": "verde"}))
    (sesion.carpeta(tmp_path, sid) / "estado.json").write_text("{roto")  # la lista no lo lee
    [fila] = sesion.listar(tmp_path)
    assert fila["estado"]["color"] == "verde" and fila["timeframe"] == "H1"
