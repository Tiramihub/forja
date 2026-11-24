"""Calibración sintética de la referencia de signo al azar (fase 18, plan §3 y §6, ADR-0065).

Un universo sintético de D1 con **tendencia y costes** (deriva, diferencial, comisión y swap de la
ficha) y la hipótesis H2 (momento de 63 días, dos lados) medida con `medir_combinacion(d1=True)`:

- **Sin información** (el nulo): la misma regla con el signo de cada revisión mensual sorteado al
  50 % (una señal que no sabe nada del precio). El p del contraste contra la referencia de signo al
  azar sale uniforme: rechaza como mucho el 1 % a p < 0,01 y el 5 % a p < 0,05 (criterio de la fase
  17), y se informa la prueba KS (la de la fase 17 exige KS p > 0,01).
- **Con un efecto direccional plantado:** el precio sigue regímenes de deriva que duran un año y
  cambian de signo al azar: la regla acierta la dirección con retraso. La referencia de signo al
  azar lo detecta; **la referencia de ADR-0005 sin signo al azar no lo ve** (los gemelos conservan
  la dirección y cobran casi lo mismo que la regla): por eso ADR-0065 cambia la referencia.

Nada de datos reales: series sintéticas y un registro en un directorio temporal.
"""

from collections.abc import Iterator
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np
import pyarrow as pa
import pytest
from scipy import stats

from core.banco import generador_d1 as gd
from core.banco import medida_spot as ms
from core.banco.medida_spot import MedidaSpot, config_spot, medir_combinacion
from core.data.ficha import fichas_ejemplo
from core.engine.motor import Resultado
from core.trials.registro import Registro
from core.validate.contexto import Contexto
from tests.unit.test_banco_generador_d1 import dias_habiles, ts_de

DIA_NS = 86_400 * 10**9
DIAS = 2600  # diez años de lunes a viernes
VOL = 0.006  # diaria, como un par mayor
DERIVA_ANUAL = 0.06  # una tendencia (el 6 % anual) en el universo sin información
SEMILLAS_NULO = 200
SEMILLAS_EFECTO = 40
SORTEOS = 50
REMUESTREOS = 499
FICHA = fichas_ejemplo()["EURUSD"].model_copy(update={"swap_largo": -4.0, "swap_corto": 1.5})
H2 = gd.montar("H2", "EURUSD")


def tabla(logret: np.ndarray, semilla: int) -> pa.Table:
    """Barras D1 con diferencial de 1 pip: abre en el cierre anterior y las mechas son del 30 % de
    la volatilidad."""
    n = len(logret)
    rng = np.random.default_rng([semilla, 9])
    c = np.exp(np.log(1.1) + np.cumsum(logret))
    o = np.r_[1.1, c[:-1]]
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, VOL * 0.3, n)))
    lo = np.minimum(o, c) * (1 - np.abs(rng.normal(0, VOL * 0.3, n)))
    sp = 0.0001
    return pa.table(
        {
            "ts": [ts_de(d) for d in dias_habiles(n, date(2005, 1, 3))],
            "open": o, "high": h, "low": lo, "close": c,
            "ask_open": o + sp, "ask_high": h + sp, "ask_low": lo + sp, "ask_close": c + sp,
            "tick_volume": np.ones(n),
        }
    )  # fmt: skip


def serie_con_tendencia(semilla: int) -> np.ndarray:
    rng = np.random.default_rng([semilla, 1])
    out: np.ndarray = rng.normal(DERIVA_ANUAL / 260, VOL, DIAS)
    return out


def serie_con_regimenes(semilla: int, sharpe: float = 3.0, largo: int = 250) -> np.ndarray:
    """La deriva cambia de signo al azar cada `largo` días (la del buy and hold de cada régimen
    tiene ese Sharpe anual): el efecto direccional que persiste meses."""
    rng = np.random.default_rng([semilla, 2])
    deriva = sharpe * VOL / np.sqrt(260)
    signos = rng.choice([-1.0, 1.0], size=DIAS // largo + 1)
    out: np.ndarray = rng.normal(0, VOL, DIAS) + np.repeat(signos, largo)[:DIAS] * deriva
    return out


@pytest.fixture(scope="module")
def registro(tmp_path_factory: pytest.TempPathFactory) -> Iterator[tuple[Registro, Path]]:
    tmp = tmp_path_factory.mktemp("signo")
    reg = Registro(tmp / "forja.sqlite")
    yield reg, tmp
    reg.cerrar()


def contexto(reg: tuple[Registro, Path], t: pa.Table) -> Contexto:
    ts = t.column("ts").to_numpy()
    return Contexto(
        grafo=H2.grafo, tabla=t, simbolo="EURUSD", ficha=FICHA, tf_base="D1", tf="D1",
        registro=reg[0], raiz=reg[1], corte_ns=int(ts[-1]) + DIA_NS, motor=config_spot(),
    )  # fmt: skip


def medir(ctx: Contexto, semilla: int, d1: bool, barajar: int | None = None) -> MedidaSpot:
    ts = ctx.tabla.column("ts").to_numpy()
    return medir_combinacion(
        ctx, H2, int(ts[0]), ctx.corte_ns, tramo="simulado", seleccion=False, semilla=semilla,
        sorteos=SORTEOS, remuestreos=REMUESTREOS, con_spread_x15=False, con_sin_costes=False,
        barajar=barajar, referencia_con_costes=True, d1=d1,
    )  # fmt: skip


def con_signo_al_azar(m: object, r: Resultado, semilla: int) -> Resultado:
    """El nulo sin información: las mismas fechas de decisión (el primer día hábil de cada mes) con
    el signo de cada revisión sorteado al 50 %. El largo entra si sale cara y sale si sale cruz; el
    corto, al revés."""
    plan = r.plan
    ids = list(plan.ordenes)
    il, ic = ids.index("orden_largo"), ids.index("orden_corto")
    revision = plan.senal[il] | plan.co_senal[il]
    cara = np.random.default_rng(semilla).random(len(revision)) < 0.5
    senal, co = plan.senal.copy(), plan.co_senal.copy()
    senal[il], co[il] = revision & cara, revision & ~cara
    senal[ic], co[ic] = revision & ~cara, revision & cara
    return replace(r, plan=replace(plan, senal=senal, co_senal=co))


def _tasas(p: list[float]) -> tuple[float, float, float]:
    x = np.asarray(p)
    return (
        float((x < 0.01).mean()),
        float((x < 0.05).mean()),
        float(stats.kstest(x, "uniform").pvalue),
    )


# --- sin información: el p es uniforme ----------------------------------------------------------


def test_sin_informacion_en_un_universo_con_tendencia_y_costes_el_p_es_uniforme(
    registro: tuple[Registro, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ms, "plan_barajado", con_signo_al_azar)
    p_signo: list[float] = []
    p_azar: list[float] = []
    for s in range(SEMILLAS_NULO):
        ctx = contexto(registro, tabla(serie_con_tendencia(s), s))
        p_signo.append(medir(ctx, s, True, barajar=s + 1).referencias["signo"].p)
        p_azar.append(medir(ctx, s, False, barajar=s + 1).referencias["azar"].p)
    r01, r05, ks = _tasas(p_signo)
    print(f"\nsigno al azar, sin información: p<0,01 {r01:.1%}, p<0,05 {r05:.1%}, KS p = {ks:.3f}")
    assert r01 <= 0.01 + 1e-9, f"rechaza el {r01:.1%} a p < 0,01"
    assert r05 <= 0.05 + 1e-9, f"rechaza el {r05:.1%} a p < 0,05"
    assert ks > 0.01, f"KS p = {ks:.4f}: el p no es uniforme"
    # la referencia vieja, con la misma regla sin información, tampoco rechaza de más
    a01, a05, kv = _tasas(p_azar)
    print(f"ADR-0005, sin información: p<0,01 {a01:.1%}, p<0,05 {a05:.1%}, KS {kv:.3f}")
    assert a01 <= 0.01 + 1e-9 and a05 <= 0.05 + 1e-9


# --- con un efecto direccional plantado: el signo al azar lo ve y ADR-0005 no ------------------


def test_un_efecto_direccional_plantado_lo_detecta_el_signo_al_azar_y_no_adr0005(
    registro: tuple[Registro, Path],
) -> None:
    p_signo: list[float] = []
    p_azar: list[float] = []
    for s in range(SEMILLAS_EFECTO):
        ctx = contexto(registro, tabla(serie_con_regimenes(s), s))
        con = medir(ctx, s, True)
        assert set(con.referencias) == {"signo"}
        p_signo.append(con.referencias["signo"].p)
        # la referencia de ADR-0005 (sin `d1`): los gemelos conservan la dirección de la regla
        p_azar.append(medir(ctx, s, False).referencias["azar"].p)
    s01, s05, _ = _tasas(p_signo)
    a01, a05, _ = _tasas(p_azar)
    mediana = float(np.median(p_azar))
    print(
        f"\nefecto plantado: signo al azar p<0,01 {s01:.0%}, p<0,05 {s05:.0%}; "
        f"ADR-0005 p<0,01 {a01:.0%}, p<0,05 {a05:.0%}, mediana {mediana:.2f}"
    )
    assert s05 >= 0.9 and s01 >= 0.5  # el signo al azar lo detecta
    assert a05 <= 0.1 and mediana > 0.3  # la referencia vieja no ve nada


# --- las referencias alternativas: permutación y rotación (plan §3b) ----------------------------


def _medir_modo(ctx: Contexto, semilla: int, modo: str, barajar: int | None = None) -> MedidaSpot:
    ts = ctx.tabla.column("ts").to_numpy()
    return medir_combinacion(
        ctx, H2, int(ts[0]), ctx.corte_ns, tramo="simulado", seleccion=False, semilla=semilla,
        sorteos=SORTEOS, remuestreos=REMUESTREOS, con_spread_x15=False, con_sin_costes=False,
        barajar=barajar, referencia_con_costes=True, d1=True, signo=modo,
    )  # fmt: skip


@pytest.mark.parametrize("modo", ["permutacion", "rotacion"])
def test_alternativas_sin_informacion_siguen_pasando(
    registro: tuple[Registro, Path], monkeypatch: pytest.MonkeyPatch, modo: str
) -> None:
    monkeypatch.setattr(ms, "plan_barajado", con_signo_al_azar)
    p = [
        _medir_modo(contexto(registro, tabla(serie_con_tendencia(s), s)), s, modo, s + 1)
        .referencias["signo"].p
        for s in range(SEMILLAS_NULO)
    ]  # fmt: skip
    r01, r05, ks = _tasas(p)
    print(f"\n{modo}, sin información: p<0,01 {r01:.1%}, p<0,05 {r05:.1%}, KS p = {ks:.3f}")
    assert r01 <= 0.01 + 1e-9 and r05 <= 0.05 + 1e-9 and ks > 0.01


@pytest.mark.parametrize(("modo", "minimo05"), [("permutacion", 0.85), ("rotacion", 0.9)])
def test_alternativas_detectan_el_efecto_plantado_y_adr0005_no(
    registro: tuple[Registro, Path], modo: str, minimo05: float
) -> None:
    p_alt, p_azar = [], []
    for s in range(SEMILLAS_EFECTO):
        ctx = contexto(registro, tabla(serie_con_regimenes(s), s))
        p_alt.append(_medir_modo(ctx, s, modo).referencias["signo"].p)
        p_azar.append(medir(ctx, s, False).referencias["azar"].p)
    s01, s05, _ = _tasas(p_alt)
    a01, a05, _ = _tasas(p_azar)
    print(f"\nefecto plantado: {modo} p<0,01 {s01:.0%}, p<0,05 {s05:.0%}; ADR-0005 "
          f"{a01:.0%} y {a05:.0%}")  # fmt: skip
    assert s05 >= minimo05 and s01 >= 0.4
    assert a05 <= 0.1


_FALLO = "Conocido (plan §3b): conserva la proporción de posiciones, no la exposición en días."


@pytest.mark.parametrize("deriva", [0.0, DERIVA_ANUAL])
@pytest.mark.parametrize(
    "modo",
    [
        pytest.param("moneda", marks=pytest.mark.xfail(strict=False, reason=_FALLO)),
        pytest.param("permutacion", marks=pytest.mark.xfail(strict=False, reason=_FALLO)),
        "rotacion",
    ],
)
def test_el_nulo_barajado_conservando_conteos_pasa_el_criterio(
    registro: tuple[Registro, Path], deriva: float, modo: str
) -> None:
    """Las señales barajadas conservan los conteos de la regla real, y con ellos su exposición neta
    en días (con deriva, más días largos que cortos). La referencia que solo sortea o reparte
    signos no la conserva y el contraste rechaza de más; la rotación sí (plan §3b)."""
    p = []
    for s in range(SEMILLAS_NULO):
        rng = np.random.default_rng([s, 1])
        ctx = contexto(registro, tabla(rng.normal(deriva / 260, VOL, DIAS), s))
        if modo == "moneda":
            m = medir(ctx, s, True, barajar=s + 1)
        else:
            m = _medir_modo(ctx, s, modo, s + 1)
        p.append(m.referencias["signo"].p)
    r01, r05, ks = _tasas(p)
    print(f"\nbarajado deriva={deriva} {modo}: {r01:.1%} {r05:.1%} KS {ks:.4f}")
    assert r01 <= 0.01 + 1e-9 and r05 <= 0.05 + 1e-9 and ks > 0.01
