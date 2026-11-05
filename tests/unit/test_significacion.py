"""Capas 7 y 8 de la suite (§9): régimen, azar estratificado, control de beta, Deflated
Sharpe y PBO."""

from math import comb
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from scipy.stats import norm

from core.engine.mercado import construir
from core.engine.motor import slippage
from core.validate.config import ConfigRegimen, ConfigSignificacion
from core.validate.regimen import clasificar, concentracion, regimen
from core.validate.significacion import (
    Familia,
    alfa_sidak,
    azar,
    control_beta,
    deflated_sharpe,
    dsr_de,
    gemelos,
    grupos,
    pbo,
    pbo_de,
    posiciones,
    psr,
    simulaciones_azar,
    sr_umbral,
)
from core.validate.sinteticas import serie_sintetica
from tests.calibration import estrategias as e
from tests.unit.test_robustez import (  # noqa: F401  (el fixture cierra los registros)
    CFG,
    _cerrar_registros,
    contexto,
    tabla_ventaja,
)

SIG = CFG.significacion


# --- régimen ----------------------------------------------------------------------


def test_clasificar_regimen() -> None:
    t = serie_sintetica(dias=400, semilla=3)
    m = construir(t, "H1", "H1", e.ficha_sintetica())
    r = clasificar(m, ConfigRegimen())
    assert r.tendencia.shape == r.vol_alta.shape == r.valido.shape == (m.barra.n,)
    # Sin historia suficiente no hay régimen: ni ADX ni mediana del ATR.
    assert not r.valido[:20].any() and r.valido[-100:].all()
    # Por construcción del umbral, en un paseo aleatorio hay de los dos.
    v = r.valido
    assert 0.05 < r.vol_alta[v].mean() < 0.95 and 0.0 < r.tendencia[v].mean() < 1.0


def test_concentracion_por_regimen() -> None:
    assert concentracion({"tendencia": 100.0, "rango": 30.0}, 80.0) is None  # 77 %
    assert concentracion({"tendencia": 100.0, "rango": -10.0}, 80.0) == "tendencia"
    assert concentracion({"tendencia": 10.0, "rango": 90.0}, 80.0) == "rango"
    assert concentracion({"tendencia": -50.0, "rango": 10.0}, 80.0) is None  # pierde: no aplica


def test_regimen_de_la_estrategia(tmp_path: Path) -> None:
    ctx = contexto(tmp_path, tabla_ventaja(), e.ventaja())
    r = regimen(ctx, ctx.espacio.actual, ConfigRegimen())
    c = r.celdas
    n = ctx.tramos(ctx.ejecutar(ctx.espacio.actual, ctx.desde, ctx.fin))[2].operaciones
    # Cada operación cae en un régimen de cada eje (o sin dato, en el calentamiento).
    assert c["tendencia"].operaciones + c["rango"].operaciones + c["sin_dato"].operaciones == n
    assert c["vol_alta"].operaciones + c["vol_baja"].operaciones + c["sin_dato"].operaciones == n
    # La ventaja plantada es por hora, no por régimen: los dos lados de cada eje ganan.
    assert c["tendencia"].neto > 0 and c["rango"].neto > 0
    assert r.avisos == []


# --- azar estratificado -----------------------------------------------------------


def test_sidak_y_numero_de_simulaciones() -> None:
    assert alfa_sidak(0.95, 1) == pytest.approx(0.05)
    assert alfa_sidak(0.95, 10) == pytest.approx(1 - 0.95**0.1)
    cfg = ConfigSignificacion()
    assert simulaciones_azar(cfg, 1) == 1000  # 20 / 0,05 = 400, por debajo del mínimo
    assert simulaciones_azar(cfg, 10) == int(np.ceil(20 / (1 - 0.95**0.1)))
    assert simulaciones_azar(cfg, 10_000) == 20_000  # el tope


def test_posiciones_del_motor(tmp_path: Path) -> None:
    ctx = contexto(tmp_path, tabla_ventaja(), e.ventaja())
    m, r = ctx.ejecutar_motor(ctx.grafo, ctx.desde, ctx.fin)
    p = posiciones(m, r)
    ops = r.operaciones
    assert len(p.k) == ops.num_rows  # sin parciales, una fila por posición
    assert np.allclose(p.dist_stop, 3.0) and np.isinf(p.dist_obj).all()
    # El resultado va en R: el movimiento del precio entre la distancia del stop.
    mov = ops.column("direccion").to_numpy() * (
        ops.column("precio_salida").to_numpy() - ops.column("precio_entrada").to_numpy()
    )
    assert np.allclose(p.resultado, mov / 3.0)


def test_el_gemelo_en_la_misma_barra_da_el_resultado_real(tmp_path: Path) -> None:
    """Con el slippage activo: si el gemelo no lo pagara al salir, la estrategia real competiría
    con un coste que su referencia no tiene (ADR-0033)."""
    ctx = contexto(tmp_path, tabla_ventaja(), e.ventaja())
    m, r = ctx.ejecutar_motor(ctx.grafo, ctx.desde, ctx.fin)
    assert slippage(m, ctx.motor).max() > 0
    p = posiciones(m, r)
    res = gemelos(m, r, ctx.motor, p.k, p.d, p.dist_stop, p.dist_obj, p.orden, p.duracion)
    np.testing.assert_allclose(res, p.resultado)


def test_azar_separa_la_ventaja_del_ruido(tmp_path: Path) -> None:
    ctx = contexto(tmp_path, tabla_ventaja(), e.ventaja())
    r = azar(ctx, ctx.espacio.actual, SIG, n_efectiva=1, semilla=0)
    assert r.pasa and r.percentil >= 95 and r.p <= r.alfa
    assert r.simulaciones == simulaciones_azar(SIG, 1)
    # Determinista con la semilla.
    r2 = azar(ctx, ctx.espacio.actual, SIG, n_efectiva=1, semilla=0)
    assert r2.medias.tolist() == r.medias.tolist()
    filas = ctx.registro._con.execute(
        "SELECT count(*), sum(cuenta_seleccion) FROM prueba WHERE tipo = 'azar'"
    ).fetchone()
    assert filas[0] >= 1 and filas[1] == 0  # robustez: no suma a la N

    ruido = contexto(tmp_path / "b", serie_sintetica(dias=6 * 260, semilla=8), e.azar(3, "ambos"))
    r3 = azar(ruido, ruido.espacio.actual, SIG, n_efectiva=1, semilla=0)
    assert not r3.pasa and 5 < r3.percentil < 95


def test_mas_pruebas_exigen_mas(tmp_path: Path) -> None:
    ctx = contexto(tmp_path, tabla_ventaja(), e.ventaja())
    r = azar(ctx, ctx.espacio.actual, SIG, n_efectiva=50, semilla=0)
    assert r.alfa == pytest.approx(1 - 0.95 ** (1 / 50))
    assert r.simulaciones == simulaciones_azar(SIG, 50)


# --- control de beta --------------------------------------------------------------


def test_control_de_beta_caza_la_deriva(tmp_path: Path) -> None:
    tabla = serie_sintetica(dias=6 * 260, semilla=11, deriva_anual=0.25)
    ctx = contexto(tmp_path, tabla, e.solo_compras_cruce_ema())
    b = control_beta(ctx, ctx.espacio.actual, SIG)
    assert b.aplica and not b.pasa and b.motivo == "deriva_del_activo"
    assert b.media_real > 0  # gana, pero lo mismo que entrar cada día a esa hora
    assert abs(b.t) < SIG.beta_t_min
    assert set(b.reparto) == {"largo"}
    assert b.espejo is not None and b.espejo.operaciones > 0
    filas = [
        tuple(f)
        for f in ctx.registro._con.execute("SELECT tipo, cuenta_seleccion FROM prueba").fetchall()
    ]
    assert ("azar", 0) in filas and ("backtest", 0) in filas  # referencia y espejo


def test_control_de_beta_con_ventaja_de_un_lado(tmp_path: Path) -> None:
    ctx = contexto(tmp_path, tabla_ventaja(), e.ventaja(lados=("largo",)))
    b = control_beta(ctx, ctx.espacio.actual, SIG)
    assert b.aplica and b.pasa and b.motivo is None
    assert b.t >= SIG.beta_t_min and b.diferencia_oos > 0


def test_control_de_beta_no_aplica_a_dos_lados(tmp_path: Path) -> None:
    ctx = contexto(tmp_path, tabla_ventaja(), e.ventaja())
    b = control_beta(ctx, ctx.espacio.actual, SIG)
    assert not b.aplica and b.pasa
    assert set(b.reparto) == {"largo", "corto"}
    assert all(v.operaciones > 0 for v in b.reparto.values())
    assert b.espejo is not None and b.espejo.neto < 0  # el espejo de una ventaja pierde


# --- Deflated Sharpe --------------------------------------------------------------


def test_psr_propiedades() -> None:
    # Contra su propio Sharpe, el PSR es 0,5; con retornos normales, la fórmula cerrada.
    assert psr(0.1, 1000, 0.0, 3.0, 0.1) == pytest.approx(0.5)
    esperado = norm.cdf(0.1 * np.sqrt(999) / np.sqrt(1 + 0.1**2 / 2))
    assert psr(0.1, 1000, 0.0, 3.0) == pytest.approx(esperado)
    # La asimetría negativa y las colas gruesas lo bajan.
    assert psr(0.1, 1000, -1.0, 6.0) < psr(0.1, 1000, 0.0, 3.0)


def test_deflated_sharpe_ejemplo_publicado() -> None:
    """Bailey y López de Prado (2014), «The Deflated Sharpe Ratio», ejemplo numérico: 100
    pruebas, varianza anual de sus Sharpe de 0,5, el mejor con Sharpe anual de 2,5 sobre 5
    años de datos diarios (1.250), asimetría −3 y curtosis 10. SR₀ = 0,1132 diario y
    DSR = 0,9004."""
    sr0 = sr_umbral(0.5 / 250, 100)
    assert sr0 == pytest.approx(0.1132, abs=1e-4)
    assert psr(2.5 / np.sqrt(250), 1250, -3.0, 10.0, sr0) == pytest.approx(0.9004, abs=1e-3)
    assert sr_umbral(0.5 / 250, 1) == 0.0  # con una sola prueba, PSR contra 0


def test_la_n_cuenta_aunque_no_haya_retornos() -> None:
    """40 pruebas a mano sin matriz de retornos deben exigir más que una sola."""
    rng = np.random.Generator(np.random.PCG64(3))
    rd = rng.normal(0.0004, 0.01, 1500)
    una = dsr_de(rd, Familia(1, 1, 0.0), 0.95)
    cuarenta = dsr_de(rd, Familia(40, 40, 0.0), 0.95)
    assert cuarenta.sr_umbral > 0 and cuarenta.dsr < una.dsr


def test_grupos_por_correlacion() -> None:
    rng = np.random.Generator(np.random.PCG64(0))
    a, b = rng.normal(size=500), rng.normal(size=500)
    cols = [a, a + rng.normal(0, 0.1, 500), b, b * 2, rng.normal(size=500), np.zeros(500)]
    etiquetas = grupos(np.column_stack(cols), 0.7)
    assert etiquetas[0] == etiquetas[1] and etiquetas[2] == etiquetas[3]
    assert len(set(etiquetas.tolist())) == 4  # {a, a'}, {b, 2b}, la independiente, la plana


def test_deflated_sharpe_con_el_registro(tmp_path: Path) -> None:
    ctx = contexto(tmp_path, tabla_ventaja(), e.ventaja())
    sin = deflated_sharpe(ctx, ctx.espacio.actual, SIG)
    assert sin.n_pruebas == 0 and sin.n_efectiva == 1 and sin.sr_umbral == 0.0
    assert sin.dsr == pytest.approx(psr(sin.sr, sin.t, sin.asimetria, sin.curtosis))
    p = ctx.particion
    ctx.optimizar(p.desde, p.corte_is, "is", CFG.optimizacion)
    con = deflated_sharpe(ctx, ctx.espacio.actual, SIG)
    assert con.n_pruebas == ctx.registro.contar(ctx.familia)
    assert 1 <= con.n_efectiva <= con.n_pruebas
    assert con.dsr <= sin.dsr  # más pruebas, más exigente
    # Las aperturas del holdout suman (las pasa el examen, capa 9).
    assert deflated_sharpe(ctx, ctx.espacio.actual, SIG, extra=3).n_efectiva == con.n_efectiva + 3


# --- PBO --------------------------------------------------------------------------


def test_pbo_ruido_y_ventaja() -> None:
    rng = np.random.Generator(np.random.PCG64(1))
    ruido = rng.normal(0, 0.01, (1600, 40))
    valor, logits = pbo(ruido, 16)
    assert len(logits) == comb(16, 8)
    # Sin ventaja, la mejor dentro de muestra cae fuera donde sea: PBO cerca de 0,5.
    assert 0.3 < valor < 0.7
    ventaja = ruido.copy()
    ventaja[:, 7] += 0.004  # una variante con ventaja real
    assert pbo(ventaja, 16)[0] < 0.05


def test_pbo_de_la_matriz_del_registro(tmp_path: Path) -> None:
    cfg = ConfigSignificacion()
    rng = np.random.Generator(np.random.PCG64(2))
    ruta = tmp_path / "retornos.parquet"
    cols: dict[str, Any] = {"dia": pa.array(np.arange(800), pa.int64())}
    cols |= {f"v{i}": rng.normal(0, 0.01, 800) for i in range(10)}
    cols["copia"] = cols["v0"]  # las columnas repetidas no cuentan como variantes
    pq.write_table(pa.table(cols), ruta)
    r = pbo_de(ruta, cfg)
    assert not r.aplica and r.variantes == 10 and r.pasa  # < 16: el peso lo lleva el DSR
    cols |= {f"w{i}": rng.normal(0, 0.01, 800) for i in range(10)}
    pq.write_table(pa.table(cols), ruta)
    r = pbo_de(ruta, cfg)
    assert r.aplica and r.variantes == 20 and r.pbo is not None and r.pasa == (r.pbo < 0.2)
