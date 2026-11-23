"""La referencia de ADR-0005 que paga los costes de su regla (fase 17, versión 2 de la medida,
cambio del 2026-11-23). Series sintéticas, nada de datos reales.

- el coste medio de la regla en R es lo que cobró el motor entre el riesgo que anotó;
- cada entrada de la referencia (azar y diaria) paga ese coste: la suma de la referencia baja
  justo `entradas × coste × riesgo`, y la regla no cambia;
- calibración rápida: con señales barajadas y costes (comisión y swap distintos de cero), el p por
  combinación y el de la cadena salen uniformes con la referencia nueva y NO con la de antes."""

# ruff: noqa: F811
import tempfile
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from scipy import stats

from core.banco import medida_spot as ms
from core.banco.contraste_cartera import cadena
from core.banco.generador_spot import GrafoSpot, montar
from core.banco.medida_spot import a_componente, medir_combinacion
from core.data.ficha import FichaSimbolo
from core.trials.registro import Registro
from tests.unit.test_medida_spot import (  # noqa: F401  (el fixture cierra los registros)
    _entrada,
    contexto,
    ficha_con_costes,
    registros,
)

CANAL = montar(_entrada("canal N20"), "largo", "stop_objetivo", "EURUSD")
MOMENTO = montar(_entrada("momento N24"), "corto", "tiempo", "EURUSD")


def costoso(simbolo: str = "EURUSD") -> FichaSimbolo:
    """La ficha con comisión y swap claros (la comisión por lote y el swap por noche pesan)."""
    return ficha_con_costes(simbolo).model_copy(
        update={"comision": 20.0, "swap_largo": -10.0, "swap_corto": 3.3}
    )


KW: dict[str, Any] = {
    "tramo": "simulado", "seleccion": False, "sorteos": 100, "remuestreos": 49,
    "con_spread_x15": False, "con_sin_costes": False,
}  # fmt: skip


# --- El coste medio de la regla, en R -----------------------------------------------------------


@pytest.mark.parametrize("g", [CANAL, MOMENTO], ids=["stop_objetivo", "tiempo"])
def test_el_coste_medio_es_lo_que_cobro_el_motor_entre_el_riesgo(
    tmp_path: Path, registros: list[Registro], g: GrafoSpot
) -> None:
    ctx = contexto(tmp_path, registros, dias=2 * 260, ficha=costoso())
    ts = ctx.tabla.column("ts").to_numpy()
    m, r = ctx.ejecutar_motor(g.grafo, int(ts[0]), ctx.corte_ns)
    t = r.operaciones
    c = {n: t.column(n).to_numpy(zero_copy_only=False) for n in t.column_names}
    k_s = c["k_salida"].astype(np.int64)
    # el dinero que cobró el motor (neto = bruto − comisión + swap, todo × conv) entre su riesgo
    a_mano = float(
        np.mean((c["bruto"] * m.conversion[k_s] - c["neto"]) / c["riesgo"])
    )  # = (comisión − swap) × conv / riesgo
    assert ms.coste_medio_r(m, r) == pytest.approx(a_mano, rel=1e-9)
    assert 0.02 < a_mano < 0.5  # comisión y swap pesan: del orden de una décima de R
    assert (c["swap"] != 0).any() and (c["comision"] > 0).all()


def test_sin_operaciones_o_sin_costes_el_coste_medio_es_cero(
    tmp_path: Path, registros: list[Registro]
) -> None:
    ctx = contexto(tmp_path, registros, dias=2 * 260)
    ts = ctx.tabla.column("ts").to_numpy()
    m, r = ctx.ejecutar_motor(CANAL.grafo, int(ts[0]), ctx.corte_ns)
    m0, r0 = ctx.ejecutar_motor(
        CANAL.grafo, int(ts[0]), ctx.corte_ns, motor=replace(ctx.motor, sin_costes=True)
    )
    assert ms.coste_medio_r(m0, r0) == 0.0 and ms.coste_medio_r(m, r) > 0
    _, vacio = ctx.ejecutar_motor(CANAL.grafo, int(ts[0]), int(ts[5]))
    assert vacio.operaciones.num_rows == 0 and ms.coste_medio_r(m, vacio) == 0.0


# --- La referencia paga ese coste en cada entrada -----------------------------------------------


@pytest.mark.parametrize("g", [CANAL, MOMENTO], ids=["stop_objetivo", "tiempo"])
def test_cada_entrada_de_la_referencia_paga_el_coste_medio_de_su_regla(
    tmp_path: Path, registros: list[Registro], g: GrafoSpot
) -> None:
    ctx = contexto(tmp_path, registros, dias=3 * 260, ficha=costoso())
    ts = ctx.tabla.column("ts").to_numpy()
    kw = KW | {"semilla": 4, "barajar": 9}
    antes = medir_combinacion(ctx, g, int(ts[0]), ctx.corte_ns, **kw)
    ahora = medir_combinacion(ctx, g, int(ts[0]), ctx.corte_ns, referencia_con_costes=True, **kw)
    assert antes.coste_medio_r == 0.0 and ahora.coste_medio_r > 0.02
    np.testing.assert_array_equal(antes.rend, ahora.rend)  # la regla, intacta
    riesgo = g.riesgo_pct / 100.0
    for tipo in ("azar", "diaria"):
        a, b = antes.referencias[tipo], ahora.referencias[tipo]
        assert a.entradas == b.entradas and len(a.rend) == len(b.rend)
        # cada entrada paga `coste_medio_r` (R × riesgo): la suma baja justo eso
        assert a.rend.sum() - b.rend.sum() == pytest.approx(
            b.entradas * ahora.coste_medio_r * riesgo, rel=1e-9
        )
    # y la regla paga lo mismo: sus costes por operación, en R, son ese coste medio
    assert ahora.referencias["azar"].entradas == ahora.n_operaciones


def test_la_version_2_se_anota_en_las_pruebas_de_las_referencias(
    tmp_path: Path, registros: list[Registro]
) -> None:
    ctx = contexto(tmp_path, registros, dias=2 * 260)
    ts = ctx.tabla.column("ts").to_numpy()
    medir_combinacion(
        ctx,
        CANAL,
        int(ts[0]),
        ctx.corte_ns,
        **(KW | {"semilla": 4, "sorteos": 5}),
        referencia_con_costes=True,
    )
    filas = ctx.registro._con.execute("SELECT tipo, params_json FROM prueba").fetchall()
    refs = [f["params_json"] for f in filas if f["tipo"] == "azar"]
    assert len(refs) == 2 and all("referencia.con_costes" in p for p in refs)
    assert not any(
        "referencia.con_costes" in f["params_json"] for f in filas if f["tipo"] != "azar"
    )


# --- La calibración rápida: uniforme con costes y señales barajadas -------------------------------

SEMILLAS_COMBO = range(40)
DIAS = 2 * 260


def _p_por_combinacion() -> dict[bool, list[list[float]]]:
    """Los p (referencia al azar y diaria) de una combinación con la señal barajada, una semilla de
    datos y de barajado cada vez, con la referencia de antes (False) y la corregida (True) sobre
    la misma regla."""
    out: dict[bool, list[list[float]]] = {False: [[], []], True: [[], []]}
    with tempfile.TemporaryDirectory() as tmp:
        registros: list[Registro] = []
        try:
            for s in SEMILLAS_COMBO:
                ctx = contexto(Path(tmp) / f"c{s}", registros, dias=DIAS, semilla=100 + s,
                               ficha=costoso())  # fmt: skip
                ts = ctx.tabla.column("ts").to_numpy()
                g = CANAL if s % 2 == 0 else MOMENTO
                for con in (False, True):
                    me = medir_combinacion(
                        ctx, g, int(ts[0]), ctx.corte_ns, **(KW | {"semilla": s, "sorteos": 30,
                        "remuestreos": 99}), barajar=1000 + s, referencia_con_costes=con,
                    )  # fmt: skip
                    out[con][0].append(me.referencias["azar"].p)
                    out[con][1].append(me.referencias["diaria"].p)
        finally:
            for r in registros:
                r.cerrar()
    return out


def test_la_calibracion_por_combinacion_sale_uniforme_con_costes_y_no_sin_ellos() -> None:
    p = _p_por_combinacion()
    antes_azar = p[False][0]
    ahora_azar, ahora_diaria = p[True]
    ks = lambda x: stats.kstest(x, "uniform").pvalue  # noqa: E731
    # Con el código de antes: p sesgados hacia 1 (la regla paga lo que la referencia no)
    assert ks(antes_azar) < 0.01 and np.mean(antes_azar) > 0.65
    # Con el corregido: uniformes (KS a 0,01)
    assert ks(ahora_azar) > 0.01 and abs(np.mean(ahora_azar) - 0.5) < 0.12
    # La diaria (el control de beta de significacion, que no se toca) tiene su propio desvío en
    # estos datos: la regla le gana en media. Con las dos, `p_referencia` (el mayor) no es liberal.
    p_max = np.maximum(ahora_azar, ahora_diaria)
    assert (p_max < 0.05).mean() <= 0.1 and np.mean(p_max) >= np.mean(ahora_azar)


def _universo(semilla: int, registros: list[Registro], tmp: Path) -> tuple[list[Any], list[Any]]:
    """Una cadena entera sobre datos sintéticos con señales barajadas: tres componentes (dos
    lados, dos familias) medidos en un «descubrimiento» y una «confirmación» de la misma serie.
    Devuelve el universo con la referencia de antes y con la corregida (el descubrimiento, que no
    lleva referencia, es el mismo)."""
    ctx = contexto(tmp, registros, dias=DIAS, semilla=200 + semilla, ficha=costoso())
    ts = ctx.tabla.column("ts").to_numpy()
    corte = int(ts[len(ts) * 2 // 3])
    grafos = [CANAL, MOMENTO, montar(_entrada("canal N55"), "corto", "stop_objetivo", "EURUSD")]
    antes, ahora = [], []
    for i, g in enumerate(grafos):
        s = 7000 + 10 * semilla + i
        kw = KW | {"sorteos": 30}
        d = medir_combinacion(
            ctx, g, int(ts[0]), corte, semilla=s, barajar=s, con_referencias=False, **kw
        )
        for con, destino in ((False, antes), (True, ahora)):
            c = medir_combinacion(
                ctx, g, corte, ctx.corte_ns, semilla=s + 1, barajar=s + 1,
                referencia_con_costes=con, **kw,
            )  # fmt: skip
            destino.append(a_componente(d, c, "azar"))
    return antes, ahora


def test_la_calibracion_de_la_cadena_sale_uniforme_con_costes_y_no_sin_ellos() -> None:
    p: dict[bool, list[float]] = {False: [], True: []}
    with tempfile.TemporaryDirectory() as tmp:
        registros: list[Registro] = []
        try:
            for s in range(40):
                (Path(tmp) / str(s)).mkdir()
                universos = _universo(s, registros, Path(tmp) / str(s))
                for con, u in zip((False, True), universos, strict=True):
                    r = cadena(u, vol_objetivo=0.015, remuestreos=199, semilla=s + 1_000_003)
                    if r.contraste is not None:
                        p[con].append(r.p)
        finally:
            for r_ in registros:
                r_.cerrar()
    assert len(p[False]) >= 35 and len(p[True]) >= 35
    assert stats.kstest(p[False], "uniform").pvalue < 0.01 and np.mean(p[False]) > 0.65
    assert stats.kstest(p[True], "uniform").pvalue > 0.01
