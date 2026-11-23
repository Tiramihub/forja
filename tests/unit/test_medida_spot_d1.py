"""La medida de la campaña spot en D1 (fase 18, ADR-0065): la referencia de signo al azar en las
reglas de dos lados (mismas posiciones, dirección sorteada), la de ADR-0005 estratificada por
trimestre y día de la semana en las de un lado, comprar y mantener como descriptivo, el swap con y
sin, el stop del tamaño y el nulo barajado de varias órdenes. Series sintéticas: nada de datos
reales. La calibración estadística está en `tests/calibration/test_calibracion_signo_al_azar.py`."""

from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import numpy as np
import pyarrow as pa
import pytest

from core.banco import generador_d1 as gd
from core.banco import medida_spot as ms
from core.banco.campana_spot import guardar_ligera, leer_ligera, ligera_de
from core.banco.medida_spot import config_spot, estratos_d1, medir_combinacion, sin_swap
from core.data.ficha import fichas_ejemplo
from core.engine.mercado import construir
from core.engine.motor import ejecutar
from core.trials.registro import Registro
from core.validate.contexto import Contexto
from core.validate.significacion import estratificador, posiciones
from tests.calibration.test_calibracion_signo_al_azar import (
    DIA_NS,
    serie_con_regimenes,
    serie_con_tendencia,
    tabla,
)

FICHA = fichas_ejemplo()["EURUSD"].model_copy(update={"swap_largo": -4.0, "swap_corto": 1.5})
SORTEOS = 30
REMUESTREOS = 199


@pytest.fixture
def reg(tmp_path: Path) -> Iterator[tuple[Registro, Path]]:
    r = Registro(tmp_path / "forja.sqlite")
    yield r, tmp_path
    r.cerrar()


def contexto(reg: tuple[Registro, Path], g: object, t: pa.Table, ficha=FICHA) -> Contexto:  # type: ignore[no-untyped-def]
    ts = t.column("ts").to_numpy()
    return Contexto(
        grafo=g.grafo, tabla=t, simbolo=g.simbolo, ficha=ficha, tf_base="D1", tf="D1",  # type: ignore[attr-defined]
        registro=reg[0], raiz=reg[1], corte_ns=int(ts[-1]) + DIA_NS, motor=config_spot(),
    )  # fmt: skip


def medir(ctx: Contexto, g: object, **kw: object) -> ms.MedidaSpot:
    ts = ctx.tabla.column("ts").to_numpy()
    args: dict[str, object] = {
        "tramo": "is", "seleccion": True, "semilla": 5, "sorteos": SORTEOS,
        "remuestreos": REMUESTREOS, "d1": True, "referencia_con_costes": True,
    }  # fmt: skip
    return medir_combinacion(ctx, g, int(ts[0]), ctx.corte_ns, **(args | kw))  # type: ignore[arg-type]


H3 = gd.montar("H3", "EURUSD")
H7 = gd.montar("H7", "ES")
H6 = gd.montar("H6", "ES")
ES = fichas_ejemplo()["ES"]


def tabla_indice(semilla: int) -> pa.Table:
    """Un índice sintético: la misma serie escalada a 4000 y con un diferencial de 0,5."""
    t = tabla(serie_con_tendencia(semilla), semilla).to_pydict()
    esc = 4000 / 1.1
    d = {k: np.asarray(v) * esc for k, v in t.items() if k != "ts"}
    for k in ("ask_open", "ask_high", "ask_low", "ask_close"):
        d[k] = d[k] - (np.asarray(t[k]) - np.asarray(t[k.removeprefix("ask_")])) * esc + 0.5
    return pa.table({"ts": pa.array(t["ts"], pa.int64()), **d})


# --- qué referencia lleva cada regla --------------------------------------------------------------


def test_dos_lados_llevan_la_referencia_de_signo_al_azar_y_no_la_de_adr0005(
    reg: tuple[Registro, Path],
) -> None:
    ctx = contexto(reg, H3, tabla(serie_con_regimenes(1), 1))
    m = medir(ctx, H3)
    assert set(m.referencias) == {"signo"}  # ni «azar» ni «diaria»
    r = m.referencias["signo"]
    assert r.entradas == m.n_operaciones and len(r.rend) == len(m.dias) and 0 < r.p <= 1
    assert 0 <= m.p_referencia <= 1 and m.p_referencia == r.p
    assert m.grafo.lado == "ambos"
    # sin `d1`, el comportamiento de la fase 17: la de ADR-0005 (y sin descriptivo)
    viejo = medir(ctx, H3, d1=False)
    assert set(viejo.referencias) == {"azar"} and viejo.descriptivo == {}


def test_un_lado_lleva_adr0005_con_control_de_beta_y_los_estratos_de_d1(
    reg: tuple[Registro, Path],
) -> None:
    ctx = contexto(reg, H7, tabla_indice(3), ES)
    m = medir(ctx, H7)
    assert set(m.referencias) == {"azar", "diaria"}  # ADR-0005 y el control de beta
    assert m.n_operaciones > 20
    ctx6 = contexto(reg, H6, tabla_indice(3), ES)
    m6 = medir(ctx6, H6)
    assert set(m6.referencias) == {"azar", "todas_las_barras"}  # regla de calendario (ADR-0055)


def test_los_gemelos_de_d1_comparten_trimestre_y_dia_de_la_semana_con_su_posicion(
    reg: tuple[Registro, Path],
) -> None:
    t = tabla_indice(4)
    m = construir(t, "D1", "D1", ES)
    r = ejecutar(H7.grafo, m, config_spot())
    pos = posiciones(m, r)
    assert len(pos) > 20
    sortear = estratificador(m, pos, True, estratos_d1(m))
    kk = sortear(np.random.default_rng(1), 40)
    b = m.base
    mes = b.dia.astype("datetime64[D]").astype("datetime64[M]").astype(np.int64)
    trimestre = mes // 3
    for fila in kk:
        np.testing.assert_array_equal(trimestre[fila], trimestre[pos.k])
        np.testing.assert_array_equal(b.dia_semana[fila], b.dia_semana[pos.k])
    assert (kk != pos.k[None, :]).any()  # y no son las mismas barras: se mueven dentro del estrato


# --- el signo al azar: las mismas posiciones, otra dirección ------------------------------------


def test_el_signo_al_azar_conserva_las_posiciones_y_su_ganancia_bruta_vale_cero_en_media(
    reg: tuple[Registro, Path],
) -> None:
    """Con una tendencia que dura meses y sin costes, la referencia de ADR-0005 cobra la de la
    regla y la de signo al azar vale cero: es lo que permite ver el acierto de la dirección."""
    ctx = contexto(reg, H3, tabla(serie_con_regimenes(2), 2))
    ctx = replace(ctx, motor=config_spot(sin_costes=True))
    m = medir(ctx, H3, sorteos=400, referencia_con_costes=False)
    signo = m.referencias["signo"].rend
    viejo = medir(ctx, H3, d1=False, sorteos=400, referencia_con_costes=False).referencias["azar"]
    regla = float(m.rend.sum())
    assert regla > 0
    assert abs(float(signo.sum())) < 0.25 * regla  # las mismas posiciones al azar: cero en media
    assert float(viejo.rend.sum()) > 0.5 * regla  # los gemelos de ADR-0005 cobran la tendencia


def test_el_signo_al_azar_es_determinista_y_paga_los_costes_de_la_regla(
    reg: tuple[Registro, Path],
) -> None:
    ctx = contexto(reg, H3, tabla(serie_con_tendencia(5), 5))
    a, b = medir(ctx, H3), medir(ctx, H3)
    np.testing.assert_array_equal(a.referencias["signo"].rend, b.referencias["signo"].rend)
    assert a.referencias["signo"].p == b.referencias["signo"].p
    assert a.coste_medio_r != 0.0  # comisión y swap de la ficha, que la referencia paga también
    otra = medir(ctx, H3, semilla=6).referencias["signo"].rend
    assert not np.array_equal(otra, a.referencias["signo"].rend)  # otra semilla, otros sorteos


def test_las_pruebas_del_registro_llevan_la_marca_del_signo_y_de_d1(
    reg: tuple[Registro, Path],
) -> None:
    ctx = contexto(reg, H3, tabla(serie_con_tendencia(6), 6))
    medir(ctx, H3)
    filas = [
        p for p in reg[0]._con.execute("SELECT params_json, tipo FROM prueba").fetchall()
        if p[1] == "azar"
    ]  # fmt: skip
    assert len(filas) == 1
    assert '"referencia":"signo"' in filas[0][0].replace(" ", "")
    assert '"referencia.d1":3' in filas[0][0].replace(" ", "")


# --- comprar y mantener, descriptivo --------------------------------------------------------------


def test_comprar_y_mantener_es_descriptivo_y_lleva_la_misma_exposicion(
    reg: tuple[Registro, Path],
) -> None:
    # un activo que sube todo el rato: comprar y mantener gana y la regla (H3) está casi siempre
    t = tabla(np.full(1400, 0.002) + np.random.default_rng(1).normal(0, 0.0005, 1400), 1)
    ctx = contexto(reg, H3, t)
    m = medir(ctx, H3)
    bh = m.descriptivo["comprar_y_mantener"]
    assert len(bh) == len(m.dias) and np.isfinite(bh).all()
    assert bh.sum() > 0
    # no cuenta para el contraste ni para los filtros: solo `referencias` decide el p
    assert "comprar_y_mantener" not in m.referencias
    expo = float(m.posicion.mean())
    assert 0.5 < expo <= 1.0
    # lineal en la exposición y en la unidad de riesgo (el stop del tamaño de la barra anterior)
    ts = ctx.tabla.column("ts").to_numpy()
    mer, res = ctx.ejecutar_motor(H3.grafo, int(ts[0]), ctx.corte_ns)
    unidad = res.plan.s_val[0][:-1]
    ok = np.isfinite(unidad)
    esperado = 0.01 * expo * float((np.diff(mer.barra.c)[ok] / unidad[ok]).sum())
    assert bh.sum() == pytest.approx(esperado, rel=1e-9)
    # y viaja en la medida ligera
    lig = ligera_de(m)
    assert "comprar_y_mantener" in lig.descriptivo and lig.n_stops == m.n_stops


def test_la_medida_ligera_guarda_el_descriptivo_y_lee_las_de_la_fase_17(
    reg: tuple[Registro, Path], tmp_path: Path
) -> None:
    ctx = contexto(reg, H3, tabla(serie_con_tendencia(7), 7))
    m = medir(ctx, H3)
    ruta = tmp_path / "x" / "000.npz"
    guardar_ligera(ruta, ligera_de(m))
    lig = leer_ligera(ruta)
    np.testing.assert_array_equal(lig.descriptivo["comprar_y_mantener"],
                                  m.descriptivo["comprar_y_mantener"])  # fmt: skip
    assert set(lig.referencias) == {"signo"}
    # una medida de la fase 17 (sin descriptivo ni n_stops) se escribe y se lee igual que antes
    sin = replace(ligera_de(m), descriptivo={}, n_stops=0)
    guardar_ligera(ruta, sin)
    assert leer_ligera(ruta).descriptivo == {} and leer_ligera(ruta).n_stops == 0


# --- el stop del tamaño ---------------------------------------------------------------------------


def test_el_stop_del_tamano_no_cierra_operaciones_en_un_caso_normal_y_se_cuenta(
    reg: tuple[Registro, Path],
) -> None:
    ctx = contexto(reg, H3, tabla(serie_con_tendencia(8), 8))
    assert medir(ctx, H3).n_stops == 0
    # un hueco enorme contra una posición (+60 % en un día, con el corto abierto en una caída
    # sostenida) toca el stop de 50 ATR de D1 y la medida lo cuenta
    rng = np.random.default_rng(1)
    logret = rng.normal(-0.0002, 0.003, 1400)
    logret[1300] = 0.6
    ctx = contexto(reg, H3, tabla(logret, 8))
    m = medir(ctx, H3)
    assert m.n_stops >= 1
    assert ligera_de(m).n_stops == m.n_stops


# --- el swap, con y sin ---------------------------------------------------------------------------


def test_sin_swap_pone_el_swap_de_la_ficha_a_cero_y_cambia_el_hash_de_costes(
    reg: tuple[Registro, Path],
) -> None:
    ctx = contexto(reg, H3, tabla(serie_con_tendencia(9), 9))
    c0 = sin_swap(ctx)
    assert (c0.ficha.swap_largo, c0.ficha.swap_corto) == (0.0, 0.0)
    assert (ctx.ficha.swap_largo, ctx.ficha.swap_corto) == (-4.0, 1.5)  # el original no cambia
    assert c0.costes.hash != ctx.costes.hash
    con, sin = medir(ctx, H3), medir(c0, H3)
    assert con.n_operaciones == sin.n_operaciones  # el swap no cambia las señales
    # la comisión sigue: sin swap solo queda la comisión, y el coste de la referencia baja
    ops_con, ops_sin = con.operaciones, sin.operaciones
    assert all(o.coste_lote == pytest.approx(6.0) for o in ops_sin)  # 6 por lote ida y vuelta
    assert any(o.coste_lote != pytest.approx(6.0) for o in ops_con)
    assert sin.coste_medio_r < con.coste_medio_r


# --- el nulo barajado con varias órdenes ----------------------------------------------------------


def test_el_barajado_de_dos_ordenes_conserva_los_encendidos_de_cada_una_y_es_determinista(
    reg: tuple[Registro, Path],
) -> None:
    from core.banco.calibracion import encendidos

    ctx = contexto(reg, H3, tabla(serie_con_tendencia(10), 10))
    ts = ctx.tabla.column("ts").to_numpy()
    m, r = ctx.ejecutar_motor(H3.grafo, int(ts[0]), ctx.corte_ns)
    a = ms.plan_barajado(m, r, 3).plan
    b = ms.plan_barajado(m, r, 3).plan
    np.testing.assert_array_equal(a.senal, b.senal)
    np.testing.assert_array_equal(a.co_senal, b.co_senal)
    for o in range(2):  # los encendidos de cada orden (entrada y salida) son los mismos
        assert encendidos(a.senal[o]).sum() == encendidos(r.plan.senal[o]).sum()
        assert encendidos(a.co_senal[o]).sum() == encendidos(r.plan.co_senal[o]).sum()
    assert not np.array_equal(a.senal, r.plan.senal)  # y se movieron
    c = ms.plan_barajado(m, r, 4).plan
    assert not np.array_equal(a.senal, c.senal)


# --- la permutación de signos (opción de la matriz, plan §3) ------------------------------------


def test_la_permutacion_reparte_los_signos_de_la_regla_entre_sus_posiciones(
    reg: tuple[Registro, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cada sorteo usa los mismos signos que la regla (misma proporción de largos y cortos),
    en otro orden; la moneda al 50 % no los conserva."""
    visto: list[np.ndarray] = []
    real = ms.gemelos_k

    def espia(m, r, cfg, k, d, *a):  # type: ignore[no-untyped-def]
        visto.append(np.asarray(d).copy())
        return real(m, r, cfg, k, d, *a)

    monkeypatch.setattr(ms, "gemelos_k", espia)
    ctx = contexto(reg, H3, tabla(serie_con_tendencia(12), 12))
    perm = medir(ctx, H3, signo="permutacion", sorteos=6)
    n = perm.n_operaciones
    d = np.array([o.direccion for o in perm.operaciones], float)
    filas = visto[-1].reshape(-1, n)  # el último llamado es el de la referencia de signo
    assert len(filas) == 6
    for f in filas:
        assert sorted(f) == sorted(d)  # los mismos signos, repartidos
    assert any(not np.array_equal(f, d) for f in filas)
    visto.clear()
    medir(ctx, H3, sorteos=6)  # la moneda
    assert any(sorted(f) != sorted(d) for f in visto[-1].reshape(-1, n))
    # y se anota en el registro de pruebas
    assert any('"signo.modo":"permutacion"' in x[0].replace(" ", "") for x in reg[0]._con.execute(
        "SELECT params_json FROM prueba").fetchall())  # fmt: skip


def test_la_rotacion_conserva_signo_y_duracion_de_cada_posicion_y_las_mueve_juntas(
    reg: tuple[Registro, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cada sorteo desplaza **todas** las posiciones el mismo número de días (circular, dentro de
    los datos), con su mismo signo y duración: conserva la exposición neta en días."""
    visto: list[tuple[np.ndarray, np.ndarray, np.ndarray]] = []
    real = ms.gemelos_k

    def espia(m, r, cfg, k, d, ds, do, o, dur):  # type: ignore[no-untyped-def]
        visto.append((np.asarray(k).copy(), np.asarray(d).copy(), np.asarray(dur).copy()))
        return real(m, r, cfg, k, d, ds, do, o, dur)

    monkeypatch.setattr(ms, "gemelos_k", espia)
    ctx = contexto(reg, H3, tabla(serie_con_regimenes(3), 3))
    rot = medir(ctx, H3, signo="rotacion", sorteos=5)
    n = rot.n_operaciones
    d0 = np.array([o.direccion for o in rot.operaciones], float)
    k, d, dur = (x.reshape(-1, n) for x in visto[-1])
    assert len(k) == 5
    for fila in d:
        np.testing.assert_array_equal(fila, d0)  # los mismos signos, en las mismas posiciones
    for fila in dur:
        np.testing.assert_array_equal(fila, dur[0])  # y las mismas duraciones
    assert len({tuple(f) for f in k}) == 5  # cada sorteo, un desplazamiento distinto
    assert all(f @ dur[0] == d0 @ dur[0] for f in d)  # la exposición neta en días no cambia
    assert rot.referencias["signo"].entradas == n
