"""Fallos encontrados al revisar el código: cada prueba reproduce uno."""

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from cli.main import main
from core.data.almacen import Almacen
from core.data.calidad import informe_calidad
from core.data.remuestreo import TF_NS
from core.data.tiempo import Calendario
from core.engine.mercado import construir
from core.engine.motor import Config
from core.engine.series import EVALUADORES, desde_validos, desde_validos_varias
from core.flujos.backtest import ErrorBacktest, backtest
from core.flujos.lote import validar_lote
from core.flujos.validar import _activos, examinar_en_almacen, validar_en_almacen
from core.graph.migrar import cargar_fichero
from core.indicators import medias, osciladores
from core.metrics.metricas import retornos_diarios
from core.mql import tester
from core.optimize.espacio import Dimension, Espacio
from core.optimize.metodos import sobol
from core.trials.registro import Prueba, Registro
from core.validate import suite
from core.validate.config import ConfigSignificacion, ConfigValidacion, Umbrales
from core.validate.contexto import Contexto
from core.validate.montecarlo import ruido
from core.validate.multiactivo import Activo, multiactivo
from core.validate.significacion import control_beta, familia, posiciones
from core.validate.sinteticas import Ventaja, serie_sintetica
from core.validate.suite import validar
from tests.calibration import estrategias as e

H1 = TF_NS["H1"]
ESTRATEGIAS = Path(__file__).parents[1] / "paridad" / "estrategias"
CFG = ConfigValidacion.rapida()
CFG_EXAMEN = CFG.model_copy(update={"reducida": False})
FICHAS = {"SINT": e.ficha_sintetica()}
VENTAJA = Ventaja(hora=10, barras=4, delta=0.0008)


def contexto(reg: Registro, raiz: Path, tabla: Any, grafo: Any, tf: str = "H1") -> Contexto:
    ts = tabla.column("ts").to_numpy()
    return Contexto(
        grafo=grafo,
        tabla=tabla,
        simbolo="SINT",
        ficha=e.ficha_sintetica(),
        tf_base=tf,
        tf=tf,
        registro=reg,
        raiz=raiz,
        corte_ns=int(ts[-1]) + TF_NS[tf],
    )


@pytest.mark.parametrize("nombre", ["12_limite_minimo_n", "19_varias_posiciones"])
def test_control_beta_con_pendiente_de_un_solo_nivel(tmp_path: Path, nombre: str) -> None:
    """Una pendiente de un lado solo tiene su nivel: no hay espejo que compilar, pero el control
    de beta se hace igual."""
    grafo = cargar_fichero(ESTRATEGIAS / f"{nombre}.json").model_copy(
        update={"timeframe": "H1", "simbolo_por_defecto": "SINT"}
    )
    tabla = serie_sintetica(dias=400, semilla=3, vol_diaria=0.005)
    with Registro(tmp_path / "r.sqlite") as reg:
        r = control_beta(contexto(reg, tmp_path, tabla, grafo), None, ConfigSignificacion())
    assert r.aplica and r.espejo is None


def test_posiciones_separa_dos_entradas_de_la_misma_barra() -> None:
    tabla = pa.table(
        {
            "orden": ["a", "a", "a", "a"],
            "k_entrada": [5, 5, 5, 9],
            "k_salida": [7, 8, 9, 10],
            "direccion": [1, 1, 1, 1],
            "precio_entrada": [100.0, 100.0, 100.0, 100.0],
            "precio_salida": [101.0, 102.0, 103.0, 99.0],
            "lotes": [0.5, 0.5, 1.0, 1.0],
            "dist_stop": [1.0, 1.0, 1.0, 1.0],
            "dist_objetivo": [np.inf, np.inf, np.inf, np.inf],
            "entrada_ts": [50, 50, 50, 90],
            "motivo": ["parcial", "stop", "stop", "stop"],
        }
    )
    r = SimpleNamespace(operaciones=tabla, plan=SimpleNamespace(ordenes=["a"]))
    pos = posiciones(None, r)  # type: ignore[arg-type]
    # La parcial va con el primer cierre; el otro cierre de la misma barra es otra posición.
    assert len(pos) == 3
    assert pos.resultado.tolist() == [1.5, 3.0, -1.0]
    assert pos.duracion.tolist() == [3, 4, 1]


def test_ruido_conserva_los_ask_nulos() -> None:
    t = serie_sintetica(dias=30, semilla=1, vol_diaria=0.005)
    nulos = np.zeros(t.num_rows, bool)
    nulos[50:55] = True
    for c in ("ask_open", "ask_high", "ask_low", "ask_close"):
        i = t.schema.get_field_index(c)
        t = t.set_column(i, c, pa.array(t.column(c).to_numpy(), pa.float64(), mask=nulos))
    r = ruido(t, 0.1, np.random.default_rng(0))
    assert r.column("ask_open").null_count == 5
    assert r.column("ask_close").null_count == 5
    construir(r, "H1", "H1", e.ficha_sintetica())  # antes: ErrorFormato por los NaN


def test_multiactivo_con_un_relacionado_de_base_mayor(tmp_path: Path) -> None:
    """Un relacionado cuya base es mayor que el timeframe no se puede medir en él: no cuenta."""
    grafo = e.ventaja().model_copy(update={"timeframe": "M30"})
    propio = serie_sintetica(dias=300, semilla=1, tf="M30", vol_diaria=0.005)
    otro = serie_sintetica(dias=300, semilla=2, tf="H1", vol_diaria=0.005)
    corte = int(otro.column("ts").to_numpy()[-1]) + H1
    with Registro(tmp_path / "r.sqlite") as reg:
        ctx = contexto(reg, tmp_path, propio, grafo, "M30")
        activo = Activo("OTRO", otro, e.ficha_sintetica(), "H1", corte, "sintetico")
        res = multiactivo(ctx, ctx.espacio.actual, [activo], Umbrales())
    assert ("OTRO", "H1") in res.celdas
    assert res.relacionados == [] and res.pct_relacionados is None


@pytest.mark.parametrize(
    ("formas", "n"), [((3,) * 8, 6560), ((7, 11, 13, 9), 9008), ((2,) * 12, 4095), ((5, 5), 24)]
)
def test_sobol_con_un_espacio_casi_igual_al_presupuesto(formas: tuple[int, ...], n: int) -> None:
    dims = tuple(Dimension("n", f"p{i}", tuple(range(k)), True) for i, k in enumerate(formas))
    espacio = Espacio(dims, tuple(0 for _ in dims))
    x = sobol(espacio, n, 0)
    assert len(x) == n == len(set(x))
    assert x == sobol(espacio, n, 0)


def test_retornos_con_capital_negativo_no_cambian_de_signo() -> None:
    ts = 1_700_000_000_000_000_000 + np.arange(5) * 86_400 * 10**9
    eq = np.array([100.0, 50.0, -50.0, -100.0, -50.0])
    _, r = retornos_diarios(eq, ts, Calendario(), 100.0)
    assert r[:3].tolist() == [0.0, -0.5, -2.0]
    # Sobre un capital negativo no hay retorno definido: una pérdida no sale como ganancia.
    assert np.isnan(r[3:]).all()


def test_la_cache_de_mercados_no_crece_sin_limite(tmp_path: Path) -> None:
    tabla = serie_sintetica(dias=120, semilla=1, vol_diaria=0.005)
    ts = tabla.column("ts").to_numpy()
    with Registro(tmp_path / "r.sqlite") as reg:
        ctx = contexto(reg, tmp_path, tabla, e.ventaja())
        hechos = {}
        for dias in range(10, 70, 5):
            hechos[dias] = ctx.ejecutar_motor(ctx.grafo, int(ts[dias * 24]), ctx.fin)[1]
        assert len(ctx._mercados) <= 4
        # Reconstruir un mercado expulsado da lo mismo.
        otra = ctx.ejecutar_motor(ctx.grafo, int(ts[10 * 24]), ctx.fin)[1]
    assert np.array_equal(otra.equity, hechos[10].equity)


def test_el_nivel_que_decide_sale_de_la_configuracion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Robusto exige el nivel mayor de sensibilidad, sea cual sea (antes, un «20» a mano)."""
    sens = CFG.sensibilidad.model_copy(update={"niveles_pct": (5.0, 10.0, 25.0)})
    cfg = CFG.model_copy(update={"sensibilidad": sens})
    t = serie_sintetica(dias=10 * 260, semilla=8, vol_diaria=0.005, ventaja=VENTAJA)
    llamadas: list[float | None] = []
    original = suite.decidir

    def espia(capas: Any, n: int, n_oos: int, pct: float | None, c: Any) -> Any:
        llamadas.append(pct)
        return original(capas, n, n_oos, pct, c)

    monkeypatch.setattr(suite, "decidir", espia)
    with Registro(tmp_path / "r.sqlite") as reg:
        inf = validar(
            e.ventaja(),
            t,
            simbolo="SINT",
            ficha=e.ficha_sintetica(),
            tf_base="H1",
            tf="H1",
            registro=reg,
            config=cfg,
            raiz=tmp_path,
        )
    assert inf.sensibilidad is not None and "25" in inf.sensibilidad.pct
    assert llamadas[-1] == inf.sensibilidad.pct["25"]


def _sin_almacen_de_otro(tmp_path: Path) -> tuple[Almacen, Any]:
    t = serie_sintetica(dias=10 * 260, semilla=8, vol_diaria=0.005, ventaja=VENTAJA)
    a = Almacen(tmp_path / "almacen")
    a.escribir({("SINT", "H1"): t}, fuente="dukascopy")
    return a, t


def test_el_examen_no_abre_el_holdout_con_otra_ficha_ni_otro_motor(tmp_path: Path) -> None:
    almacen, _ = _sin_almacen_de_otro(tmp_path)
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        v = validar_en_almacen(
            e.ventaja(),
            "SINT",
            "H1",
            almacen=almacen,
            registro=reg,
            config=CFG_EXAMEN,
            fichas=FICHAS,
            motor=Config(capital=20_000.0),
        )
        assert json.loads((v.carpeta / "informe.json").read_text(encoding="utf-8"))["motor"][
            "capital"
        ] == (20_000.0)
        otra = {"SINT": e.ficha_sintetica().model_copy(update={"comision": 99.0})}
        with pytest.raises(ErrorBacktest, match="ficha"):
            examinar_en_almacen(v.carpeta, almacen=almacen, registro=reg, fichas=otra)
        with pytest.raises(ErrorBacktest, match="motor"):
            examinar_en_almacen(
                v.carpeta, almacen=almacen, registro=reg, fichas=FICHAS, motor=Config()
            )
        assert reg.aperturas("SINT") == 0  # el holdout sigue sin gastar
        # Sin decir nada, usa la configuración con la que se validó.
        if v.veredicto != "rechazado":
            ex = examinar_en_almacen(v.carpeta, almacen=almacen, registro=reg, fichas=FICHAS)
            assert ex.resultado.apertura_id
            assert reg.aperturas("SINT") == 1


def test_una_prueba_sin_su_columna_de_retornos_sigue_contando(tmp_path: Path) -> None:
    """Otra versión del motor pudo reescribir el fichero: las columnas que ya no están no se
    leen (antes reventaba), pero la prueba sigue sumando a la N."""
    pq.write_table(
        pa.table({"dia": [1, 2, 3, 4], "x": [0.01, -0.02, 0.03, 0.0]}), tmp_path / "ret.parquet"
    )
    base: dict[str, Any] = {
        "hash_logica": "a" * 64,
        "hash_familia": "f" * 64,
        "dataset_id": "d",
        "simbolo": "S",
        "timeframe": "H1",
        "tramo": "is",
        "tipo": "optimizacion",
        "costes_hash": "c" * 64,
        "manifiesto_ruta": "m",
    }
    with Registro(tmp_path / "r.sqlite") as reg:
        reg.registrar(Prueba(**base, params={"p": 1}, retornos_ruta="ret.parquet#x"))
        reg.registrar(Prueba(**base, params={"p": 2}, retornos_ruta="ret.parquet#viejo"))
        reg.registrar(Prueba(**base, params={"p": 3}, retornos_ruta="no_existe.parquet#z"))
        fam = familia(reg, "f" * 64, tmp_path, 0.7)
    assert fam.n_pruebas == 3 and fam.n_efectiva == 3


def test_backtest_con_otro_capital_es_otra_prueba(tmp_path: Path) -> None:
    t = serie_sintetica(dias=400, semilla=1, vol_diaria=0.005)
    a = Almacen(tmp_path)
    a.escribir({("XAUUSD", "H1"): t}, fuente="dukascopy")
    ruta = tmp_path / "e.json"
    ruta.write_text(e.ventaja().model_dump_json(), encoding="utf-8")
    with Registro(tmp_path / "r.sqlite") as reg:
        uno = backtest(ruta, "XAUUSD", "H1", almacen=a, registro=reg, base=tmp_path)
        otro = backtest(
            ruta,
            "XAUUSD",
            "H1",
            almacen=a,
            registro=reg,
            base=tmp_path,
            config=Config(capital=20_000.0),
        )
        repetido = backtest(ruta, "XAUUSD", "H1", almacen=a, registro=reg, base=tmp_path)
    assert uno.prueba_id != otro.prueba_id and uno.carpeta != otro.carpeta
    assert repetido.prueba_id == uno.prueba_id  # repetir lo mismo no suma


def test_la_base_es_el_timeframe_mas_fino(tmp_path: Path) -> None:
    a = Almacen(tmp_path)
    h1 = serie_sintetica(dias=20, semilla=1)
    m15 = serie_sintetica(dias=20, semilla=2, tf="M15")
    m = a.escribir({("X", "H1"): h1, ("X", "M15"): m15, ("Y", "H1"): h1}, fuente="dukascopy")
    assert m.timeframes[0] == "H1"  # el orden alfabético no es el de la resolución
    assert a.tf_base(m, "X") == "M15"
    assert a.tf_base(m, "Y") == "H1"


def test_la_calidad_cuenta_los_ask_incoherentes() -> None:
    t = serie_sintetica(dias=5, semilla=1, spread=0.02)
    malo = t.column("ask_close").to_numpy().copy()
    malo[3] = t.column("close").to_numpy()[3] - 1.0
    t = t.set_column(t.schema.get_field_index("ask_close"), "ask_close", pa.array(malo))
    inf = informe_calidad(t, paso_ns=H1, calendario=Calendario())
    assert inf["ask_incoherente"]["numero"] == 1


def test_el_lote_no_pisa_otra_configuracion(tmp_path: Path) -> None:
    almacen, _ = _sin_almacen_de_otro(tmp_path)
    ruta = tmp_path / "e.json"
    ruta.write_text(e.ventaja().model_dump_json(), encoding="utf-8")
    # SINT no tiene ficha en el paquete: cada pareja falla enseguida y queda anotada. Basta para
    # ver a qué carpeta va el lote.
    uno = validar_lote([ruta], ["SINT"], "H1", almacen=almacen, config=CFG, semilla=0)
    dos = validar_lote([ruta], ["SINT"], "H1", almacen=almacen, config=CFG, semilla=1)
    assert uno.carpeta != dos.carpeta


@dataclass
class _Capturado:
    comando: list[str] | None = None


def test_los_comandos_guardados_dicen_todas_las_opciones(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    capturado = _Capturado()

    def falso(*_: Any, comando: list[str], **__: Any) -> None:
        capturado.comando = comando
        raise ValueError("parada")

    monkeypatch.setenv("FORJA_DATA_STORE", str(tmp_path))
    ruta = tmp_path / "e.json"
    ruta.write_text("{}", encoding="utf-8")
    monkeypatch.setattr("cli.estres.estres_en_almacen", falso)
    main(["estres", str(ruta), "--data", "X", "--tf", "H4", "--bloque", "3",
          "--min-operaciones", "7"])  # fmt: skip
    assert capturado.comando is not None
    for texto in ("--tf", "H4", "--bloque", "3", "--min-operaciones", "7"):
        assert texto in capturado.comando
    monkeypatch.setattr("cli.autopro.autopro_estrategia", falso)
    main(["autopro", str(ruta), "--data", "X", "--tf", "H4", "--objetivo", "sqn",
          "--min-operaciones", "7"])  # fmt: skip
    for texto in ("--tf", "H4", "--objetivo", "sqn", "--min-operaciones", "7"):
        assert texto in capturado.comando


def test_estres_al_disenar_el_manifiesto_apunta_a_lo_elegido(tmp_path: Path) -> None:
    from core.flujos.estres import estres_en_almacen
    from core.optimize.optimizador import ConfigOptimizacion
    from core.trials.manifiesto import Manifiesto
    from core.validate.vision import ConfigVision

    t = serie_sintetica(dias=500, semilla=1, vol_diaria=0.005)
    a = Almacen(tmp_path)
    a.escribir({("XAUUSD", "H1"): t}, fuente="dukascopy")
    ruta = tmp_path / "e.json"
    ruta.write_text(e.ventaja().model_dump_json(), encoding="utf-8")
    with Registro(tmp_path / "r.sqlite") as reg:
        r = estres_en_almacen(
            ruta,
            "XAUUSD",
            "H1",
            almacen=a,
            registro=reg,
            config=ConfigVision(caminos=2, horizonte_dias=30, calentamiento_dias=0),
            diseno=ConfigOptimizacion(
                metodo="auto", presupuesto=4, finalistas=1, vecinos_aleatorios=0
            ),
        )
    m = Manifiesto.leer(r.carpeta / "manifest.json")
    problemas = [p for p in m.verificar(almacen=a, base=tmp_path) if "estrategia" in p]
    assert problemas == []


def test_un_hueco_en_medio_no_apaga_el_indicador() -> None:
    """Una división entre 0 da NaN en una barra: el indicador vuelve a calentar (ADR-0032)."""
    x = np.array([1.0, 2.0, np.nan, 3.0, 4.0, 5.0, 6.0])
    valor = desde_validos(lambda v: medias.sma(v, 2), x)
    assert np.array_equal(valor, [np.nan, 1.5, np.nan, np.nan, 3.5, 4.5, 5.5], equal_nan=True)
    ema = desde_validos(lambda v: medias.ema(v, 2), x)
    assert np.isfinite(ema[-1])
    # Sin huecos, lo mismo de siempre; con el calentamiento delante, también.
    y = np.r_[np.nan, np.nan, np.arange(1.0, 30.0)]
    assert np.array_equal(
        desde_validos(lambda v: medias.ema(v, 5), y)[2:], medias.ema(y[2:], 5), equal_nan=True
    )
    partes = desde_validos_varias(lambda v: osciladores.macd(v, 3, 6, 2), np.r_[y, np.nan, y])
    assert len(partes) == 3 and np.isfinite(partes[0][-1])
    vacio = desde_validos_varias(lambda v: osciladores.macd(v, 3, 6, 2), np.full(4, np.nan))
    assert all(np.isnan(p).all() for p in vacio)


@pytest.mark.parametrize("incluir", ["si", "no"])
def test_extremo_n_da_lo_mismo_que_la_definicion(incluir: str) -> None:
    t = serie_sintetica(dias=5, semilla=1)
    m = construir(t, "H1", "H1", e.ficha_sintetica())
    n = 7
    x = m.barra.h
    valor = EVALUADORES["nivel.maximo_n"](
        m, {}, {"precio": "bid", "barras": n, "incluir_actual": incluir}
    )["valor"]
    for j in range(len(x)):
        fin = j + 1 if incluir == "si" else j
        esperado = x[fin - n : fin].max() if fin - n >= 0 else np.nan
        assert np.array_equal(valor[j], esperado, equal_nan=True)
    corto = construir(serie_sintetica(dias=1, semilla=1), "H1", "H1", e.ficha_sintetica())
    largo = EVALUADORES["nivel.minimo_n"](
        corto, {}, {"precio": "bid", "barras": 500, "incluir_actual": "si"}
    )["valor"]
    assert np.isnan(largo).all()


def test_un_activo_que_no_se_puede_convertir_no_tumba_la_validacion(tmp_path: Path) -> None:
    almacen, _ = _sin_almacen_de_otro(tmp_path)
    ficha = e.ficha_sintetica()
    otro = ficha.model_copy(update={"simbolo": "OTRO", "divisa_beneficio": "EUR"})
    t = serie_sintetica(dias=300, semilla=2, vol_diaria=0.005)
    almacen.escribir({("OTRO", "H1"): t}, fuente="dukascopy")
    fichas = {"SINT": ficha, "OTRO": otro}
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        # Elegidos por Forja: se salta el que no se puede convertir.
        assert _activos(almacen, reg, "SINT", ficha, None, fichas) == []
        # Pedido a mano: es un error, y se dice.
        with pytest.raises(ErrorBacktest, match="convertir"):
            _activos(almacen, reg, "SINT", ficha, ["OTRO"], fichas)


def test_multiactivo_salta_un_activo_sin_barras(tmp_path: Path) -> None:
    propio = serie_sintetica(dias=300, semilla=1, vol_diaria=0.005)
    vacio = propio.slice(0, 0)
    with Registro(tmp_path / "r.sqlite") as reg:
        ctx = contexto(reg, tmp_path, propio, e.ventaja())
        activo = Activo("OTRO", vacio, e.ficha_sintetica(), "H1", 0, "sintetico")
        res = multiactivo(ctx, ctx.espacio.actual, [activo], Umbrales())
    assert res.relacionados == [] and res.pct_relacionados is None


def test_el_terminal_que_no_acaba_es_un_error_del_terminal(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def tarda(*_: Any, **__: Any) -> None:
        raise subprocess.TimeoutExpired("terminal64", 1)

    monkeypatch.setattr(tester, "terminal_abierto", lambda: False)
    monkeypatch.setattr(tester.subprocess, "run", tarda)
    with pytest.raises(tester.ErrorTerminal, match="no ha terminado"):
        tester._lanzar(tmp_path, tmp_path / "x.ini")


def test_un_profit_factor_infinito_no_tumba_el_registro(tmp_path: Path) -> None:
    """Sin operaciones perdedoras el PF es infinito, que no cabe en JSON: reventaba al registrar,
    también en el examen, con el holdout ya gastado."""
    prueba = Prueba(
        hash_logica="a" * 64,
        hash_familia="f" * 64,
        dataset_id="d",
        simbolo="S",
        timeframe="H1",
        tramo="is",
        tipo="sensibilidad",
        costes_hash="c" * 64,
        manifiesto_ruta="m",
        params={"p": 1},
        metricas={"n": 2, "pf": float("inf"), "dsr": float("nan"), "neto": 5.0},
    )
    with Registro(tmp_path / "r.sqlite") as reg:
        pid = reg.registrar(prueba)
        assert reg.obtener(pid).metricas == {"n": 2, "pf": None, "dsr": None, "neto": 5.0}


def test_multiactivo_salta_un_timeframe_incompatible_con_la_estrategia(tmp_path: Path) -> None:
    """Un vecino mayor que el timeframe que pide `datos.otro_timeframe` no se puede medir."""
    grafo = cargar_fichero(ESTRATEGIAS / "16_otro_timeframe.json")
    superior = next(n for n in grafo.nodos if n.tipo == "datos.otro_timeframe")
    tf = str(superior.params["timeframe"].valor)
    grafo = grafo.model_copy(update={"timeframe": tf})
    tabla = serie_sintetica(dias=300, semilla=1, tf="H1", vol_diaria=0.005)
    with Registro(tmp_path / "r.sqlite") as reg:
        ctx = contexto(reg, tmp_path, tabla, grafo)
        ctx.tf = tf
        res = multiactivo(ctx, ctx.espacio.actual, [], Umbrales())
    assert all(TF_NS[t] <= TF_NS[tf] for _, t in res.celdas)


def test_la_n_efectiva_une_matrices_que_son_la_misma_idea(tmp_path: Path) -> None:
    """Dos optimizaciones de la misma idea sobre los mismos días son un grupo, no dos; una sobre
    días que no se solapan sigue contando aparte (pendiente del plan de la fase 2)."""
    rng = np.random.default_rng(3)
    base_ret = rng.normal(0.0, 0.01, 300)
    dias = np.arange(300)
    pq.write_table(
        pa.table({"dia": dias, "a": base_ret, "b": base_ret * 1.1}), tmp_path / "m1.parquet"
    )
    pq.write_table(pa.table({"dia": dias, "c": base_ret + rng.normal(0, 0.001, 300)}),
                   tmp_path / "m2.parquet")  # fmt: skip
    pq.write_table(pa.table({"dia": dias + 1000, "d": base_ret}), tmp_path / "m3.parquet")
    base: dict[str, Any] = {
        "hash_familia": "f" * 64,
        "dataset_id": "d",
        "simbolo": "S",
        "timeframe": "H1",
        "tramo": "is",
        "tipo": "optimizacion",
        "costes_hash": "c" * 64,
        "manifiesto_ruta": "m",
    }
    with Registro(tmp_path / "r.sqlite") as reg:
        for i, ruta in enumerate(("m1.parquet#a", "m1.parquet#b", "m2.parquet#c", "m3.parquet#d")):
            reg.registrar(Prueba(**base, hash_logica=str(i) * 64, params={"p": i},
                                 retornos_ruta=ruta))  # fmt: skip
        fam = familia(reg, "f" * 64, tmp_path, 0.7)
    assert fam.n_pruebas == 4
    assert fam.n_efectiva == 2  # m1 y m2 juntas; m3, sin días comunes, aparte
