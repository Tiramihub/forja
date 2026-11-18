"""El nulo de la calibración spot (fase 17, paso 9): `plan_barajado` y `medir_combinacion`.
La señal del grafo real se cambia de sitio conservando cuántos encendidos hay por hora de entrada;
todo lo demás del plan es el del grafo. Series sintéticas."""

# ruff: noqa: F811
from pathlib import Path
from typing import Any

import numpy as np

from core.banco.generador_spot import montar
from core.banco.medida_spot import medir_combinacion, plan_barajado
from core.binarias import encendidos, hora_de_entrada
from core.trials.registro import Registro
from tests.unit.test_medida_spot import (  # noqa: F401  (el fixture cierra los registros)
    _entrada,
    contexto,
    registros,
)

GRAFO = montar(_entrada("canal N20"), "largo", "stop_objetivo", "EURUSD")


def test_la_senal_barajada_conserva_los_encendidos_por_hora(
    tmp_path: Path, registros: list[Registro]
) -> None:
    ctx = contexto(tmp_path, registros, dias=2 * 260)
    desde = int(ctx.tabla.column("ts")[0].as_py())
    m, r = ctx.ejecutar_motor(GRAFO.grafo, desde, ctx.corte_ns)
    real = r.plan.senal[0].copy()
    b1 = plan_barajado(m, r, 1)
    b2 = plan_barajado(m, r, 2)
    nueva = b1.plan.senal[0]
    hora = hora_de_entrada(m)
    enc_real = encendidos(real)
    for h in range(24):  # los mismos encendidos por hora de entrada, en otro sitio
        assert int((enc_real & (hora == h)).sum()) == int((nueva & (hora == h)).sum())
    assert enc_real.sum() > 50 and (nueva != real).any()  # en otro sitio
    assert (nueva == b1.plan.senal[0]).all() and (b2.plan.senal[0] != nueva).any()
    # solo cambia la señal: el resto del plan es el del grafo real
    assert b1.plan.senal.shape == r.plan.senal.shape
    assert b1.plan.s_val is r.plan.s_val and b1.plan.t_val is r.plan.t_val
    assert (r.plan.senal[0] == real).all()  # el original, intacto


def test_medir_barajado_lo_anota_como_simulado_y_sin_seleccion(
    tmp_path: Path, registros: list[Registro]
) -> None:
    ctx = contexto(tmp_path, registros, dias=2 * 260)
    ts = ctx.tabla.column("ts").to_numpy()
    args: dict[str, Any] = {"tramo": "simulado", "seleccion": False, "semilla": 5, "sorteos": 5,
                            "remuestreos": 49, "con_spread_x15": False}  # fmt: skip
    real = medir_combinacion(ctx, GRAFO, int(ts[0]), ctx.corte_ns, **args)
    bar = medir_combinacion(ctx, GRAFO, int(ts[0]), ctx.corte_ns, barajar=7, **args)
    bar2 = medir_combinacion(ctx, GRAFO, int(ts[0]), ctx.corte_ns, barajar=7, **args)
    assert bar.n_operaciones > 20 and (bar.rend != real.rend).any()
    np.testing.assert_array_equal(bar.rend, bar2.rend)  # determinista
    assert bar.referencias.keys() == real.referencias.keys() == {"azar", "diaria"}
    filas = ctx.registro._con.execute("SELECT params_json, cuenta_seleccion, tramo FROM prueba")
    todas = [dict(f) for f in filas.fetchall()]
    barajadas = [f for f in todas if "calibracion.barajada" in f["params_json"]]
    assert barajadas and all(
        f["cuenta_seleccion"] == 0 and f["tramo"] == "simulado" for f in barajadas
    )
    assert any("calibracion.barajada" not in f["params_json"] for f in todas)  # la real, sin marca


def test_sin_costes_en_falso_se_salta_esa_variante(
    tmp_path: Path, registros: list[Registro]
) -> None:
    ctx = contexto(tmp_path, registros, dias=2 * 260)
    ts = ctx.tabla.column("ts").to_numpy()
    me = medir_combinacion(
        ctx, GRAFO, int(ts[0]), ctx.corte_ns, tramo="simulado", seleccion=False, semilla=5,
        sorteos=5, remuestreos=49, con_spread_x15=False, con_referencias=False,
        con_sin_costes=False,
    )  # fmt: skip
    assert me.coste_pct_bruta == float("inf") and me.referencias == {}
    assert me.positivo_spread_x15 is None
    n = ctx.registro._con.execute("SELECT count(*) FROM prueba").fetchone()[0]
    assert n == 1  # solo la medida de la regla
