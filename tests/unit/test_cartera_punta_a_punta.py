"""La cadena entera de la cartera spot, pequeña y rápida (fase 17, pasos 6 y 9): tres combinaciones
sintéticas → medida con el motor (descubrimiento y confirmación) → candidatas → cartera mecánica →
riesgo igualado → contraste por bloques → una sola cuenta con el flotante → `forja fondeo`
(simulación prop y criterio). Determinista con semilla. Series sintéticas: ni datos reales ni
holdout."""

# ruff: noqa: F811
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from core.banco import cartera_spot as cs
from core.banco.contraste_cartera import ComponenteSintetico, ResultadoCadena, cadena
from core.banco.cuenta_cartera import ResultadoCuenta, simular_cuenta
from core.banco.generador_spot import GrafoSpot, montar
from core.banco.medida_spot import (
    MedidaSpot,
    a_componente,
    con_factor,
    medir_combinacion,
    parametros_cuenta,
)
from core.flujos.fondeo import criterio
from core.propfirm import Fase, PerfilProp, simular
from core.trials.registro import Registro
from tests.unit.test_medida_spot import (  # noqa: F401  (el fixture cierra los registros)
    _entrada,
    contexto,
    registros,
)

VOL_OBJETIVO = 0.01
SORTEOS = 10
REMUESTREOS = 199
PERFIL = PerfilProp(
    nombre="prueba",
    capital=100_000.0,
    fases=[Fase(objetivo_pct=8.0)],
    perdida_diaria_pct=5.0,
    perdida_total_pct=10.0,
)
COMBINACIONES: list[tuple[str, str, str, str, int]] = [
    # activo, entrada, lado, salida, semilla de los datos
    ("EURUSD", "canal N20", "largo", "stop_objetivo", 11),
    ("USDJPY", "canal N20", "corto", "stop_objetivo", 12),
    ("GBPUSD", "momento N24", "largo", "tiempo", 13),
]


def _universo(
    tmp: Path, registros: list[Registro]
) -> tuple[list[ComponenteSintetico], dict[str, MedidaSpot], dict[str, Any]]:
    comps: list[ComponenteSintetico] = []
    confirmaciones: dict[str, MedidaSpot] = {}
    ctx_de: dict[str, Any] = {}
    for activo, entrada, lado, salida, semilla in COMBINACIONES:
        (tmp / activo).mkdir()
        ctx = contexto(tmp / activo, registros, simbolo=activo, dias=3 * 260, semilla=semilla)
        ts = ctx.tabla.column("ts").to_numpy()
        medio = int(ts[len(ts) * 2 // 3])
        g: GrafoSpot = montar(_entrada(entrada), lado, salida, activo)  # type: ignore[arg-type]
        comun: dict[str, Any] = {"semilla": 5, "sorteos": SORTEOS, "remuestreos": REMUESTREOS}
        desc = medir_combinacion(ctx, g, int(ts[0]), medio, tramo="is", seleccion=True, **comun)
        conf = medir_combinacion(ctx, g, medio, ctx.corte_ns, tramo="oos", seleccion=False, **comun)
        comps.append(a_componente(desc, conf, "azar", hasta_dia=int(desc.dias[-1])))
        confirmaciones[g.clave] = conf
        ctx_de[activo] = ctx
    return comps, confirmaciones, ctx_de


def _cuenta(
    cad: ResultadoCadena, confirmaciones: dict[str, MedidaSpot], ctx_de: dict[str, Any]
) -> ResultadoCuenta:
    ops = []
    barras = {}
    for c, f in zip(cad.elegidas, cad.factores, strict=True):
        conf = confirmaciones[c.id]
        ops += con_factor(conf.operaciones, float(f))
        barras[conf.grafo.simbolo] = conf.barras
    ctx = ctx_de[cad.elegidas[0].simbolo]
    m, _ = ctx.ejecutar_motor(
        confirmaciones[cad.elegidas[0].id].grafo.grafo,
        confirmaciones[cad.elegidas[0].id].desde,
        confirmaciones[cad.elegidas[0].id].hasta,
    )
    p = parametros_cuenta(ctx.ficha, PERFIL.capital, m.calendario)
    return simular_cuenta(ops, p, barras)


def _correr(tmp: Path, registros: list[Registro]) -> tuple[ResultadoCadena, ResultadoCuenta, Any]:
    comps, confirmaciones, ctx_de = _universo(tmp, registros)
    cad = cadena(comps, vol_objetivo=VOL_OBJETIVO, remuestreos=REMUESTREOS, semilla=77)
    assert cad.elegidas, "la selección mecánica no eligió nada"
    cuenta = _cuenta(cad, confirmaciones, ctx_de)
    sim = simular(cuenta.a_dias(), PERFIL, simulaciones=200, semilla=3)
    return cad, cuenta, sim


def test_cadena_entera_de_extremo_a_extremo(tmp_path: Path, registros: list[Registro]) -> None:
    comps, confirmaciones, ctx_de = _universo(tmp_path, registros)
    assert len(comps) == 3 and all(len(c.candidata.dias) > 200 for c in comps)
    # las candidatas son solo del descubrimiento: terminan antes de que empiece la confirmación
    assert all(c.candidata.dias[-1] < c.dias_conf[0] for c in comps)

    cad = cadena(comps, vol_objetivo=VOL_OBJETIVO, remuestreos=REMUESTREOS, semilla=77)
    assert {c.id for c in cad.elegidas} <= {c.candidata.id for c in comps}
    assert len(cad.elegidas) >= 2  # series independientes: pasan el filtro de correlación
    assert (cad.factores > 0).all() and cad.contraste is not None
    assert 0 < cad.p <= 1 and cad.ya_miradas == []
    # la cartera mecánica del plan §4 sobre las mismas candidatas elige lo mismo
    assert [c.id for c in cs.seleccionar([c.candidata for c in comps])] == [
        c.id for c in cad.elegidas
    ]

    cuenta = _cuenta(cad, confirmaciones, ctx_de)
    assert len(cuenta.aceptadas) > 20 and cuenta.flotante is not None
    assert cuenta.rechazadas.get("sin_capital", 0) == 0
    assert {a.componente for a in cuenta.aceptadas} <= {c.id for c in cad.elegidas}
    # una sola cuenta: sin largo y corto a la vez en el mismo activo, y el capital cuadra
    pnl = sum(a.pnl for a in cuenta.aceptadas)
    assert cuenta.equity_final == pytest.approx(PERFIL.capital + pnl)
    d = cuenta.a_dias()
    assert d.n >= 20 and (d.minimo <= np.minimum(d.cierre, 0) + 1e-12).all()
    assert np.isfinite(d.cierre).all()

    # forja fondeo: la simulación prop y el criterio, con lo peor de cada día dentro del día
    sim = simular(d, PERFIL, simulaciones=200, semilla=3)
    assert 0 <= sim.p_pasar <= 1 and set(sim.p_violar) == {"diaria", "total", "tiempo"}
    crit = criterio(
        "robusto", False,
        {"p_pasar": sim.p_pasar, "p_violar": sim.p_violar, "pago_medio": sim.pago_medio,
         "coste_por_pase": sim.coste_por_pase},
        0, None, PERFIL,
    )  # fmt: skip
    assert isinstance(crit["apta"], bool) and set(crit["minimos"]) == {"p_pasar", "p_romper"}


def test_la_cadena_es_determinista_con_la_misma_semilla(
    tmp_path: Path,
    registros: list[Registro],
) -> None:
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    c1, cuenta1, s1 = _correr(tmp_path / "a", registros)
    c2, cuenta2, s2 = _correr(tmp_path / "b", registros)
    assert [c.id for c in c1.elegidas] == [c.id for c in c2.elegidas]
    np.testing.assert_array_equal(c1.factores, c2.factores)
    assert c1.p == c2.p and c1.sharpe_conf == c2.sharpe_conf
    assert cuenta1.equity_final == cuenta2.equity_final
    assert [a.lotes for a in cuenta1.aceptadas] == [a.lotes for a in cuenta2.aceptadas]
    assert (s1.p_pasar, s1.p_violar) == (s2.p_pasar, s2.p_violar)
