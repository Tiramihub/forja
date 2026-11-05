"""Calibración de la suite con estrategias de verdad conocida (§14, plan de la Fase 2 §1).

Se escribieron antes que la suite, en rojo; pasan desde el paso 6 del plan. Sin compilar
(`NUMBA_DISABLE_JIT=1`, la pasada de cobertura de la CI) no se lanzan: tardarían horas y no
miden la cobertura, sino la estadística.

Dos tamaños (pregunta 8):
- en CI, la versión reducida: 100 estrategias al azar sobre series sintéticas y un caso de
  cada una de las otras pruebas;
- en local, con `FORJA_CALIBRACION=completa`: 500 estrategias al azar sobre los 7 mercados
  del almacén y la curva completa de la ventaja plantada. El resultado y cualquier ajuste
  de umbrales se anotan en `docs/calibracion.md`.
"""

import os
from pathlib import Path
from typing import Any

import pytest

from core.engine.motor import Config
from core.trials.registro import Registro
from core.validate.sinteticas import Ventaja, serie_sintetica
from tests.calibration import estrategias as e

COMPLETA = os.environ.get("FORJA_CALIBRACION") == "completa"
pytestmark = pytest.mark.skipif(
    os.environ.get("NUMBA_DISABLE_JIT") == "1", reason="sin compilar, la calibración tarda horas"
)

DIAS = 6 * 260  # seis años de H1
SPREAD = 0.02  # en una serie a 100: un 0,02 %
# El coste de ida y vuelta de una operación, en fracción del precio: el spread y el slippage por
# defecto, un cuarto del spread, al entrar y al salir (ADR-0033 y ADR-0034): 0,02 + 2 · 0,005.
assert Config().slippage == "spread"
COSTE = SPREAD * (1 + 2 * Config().slippage_valor) / 100.0


def validar(grafo: Any, tabla: Any, registro: Registro, semilla: int, **config: Any) -> Any:
    from core.validate.suite import ConfigValidacion, validar

    cfg = ConfigValidacion() if COMPLETA else ConfigValidacion.rapida()
    return validar(
        grafo,
        tabla,
        simbolo="SINT",
        ficha=e.ficha_sintetica(),
        tf_base="H1",
        tf="H1",
        registro=registro,
        config=cfg.model_copy(update=config),
        semilla=semilla,
    )


@pytest.fixture
def registro(tmp_path: Path) -> Any:
    with Registro(tmp_path / "forja.sqlite") as r:
        yield r


def test_entradas_al_azar_rechazadas(registro: Registro) -> None:
    """Al menos el 95 % de las estrategias con entradas al azar sale Rechazada."""
    n_series, por_serie = (25, 20) if COMPLETA else (5, 20)
    rechazadas = total = 0
    for s in range(n_series):
        tabla = serie_sintetica(dias=DIAS, semilla=1000 + s, spread=SPREAD)
        for k in range(por_serie):
            lado = ("ambos", "largo", "corto")[k % 3]
            inf = validar(e.azar(s * 100 + k, lado), tabla, registro, semilla=k)
            total += 1
            rechazadas += inf.veredicto == "rechazado"
    assert rechazadas / total >= 0.95, f"{rechazadas} de {total} rechazadas"


def test_significacion_sobre_entradas_al_azar(tmp_path: Path) -> None:
    """La capa 8 sola, sin el embudo delante: con entradas al azar, el azar estratificado y el
    Deflated Sharpe (N = 1, el PSR contra 0) aprueban cerca del 5 % de las veces y nunca
    mucho más. Si una de las dos aprobara siempre, el resto de la calibración no lo vería:
    el embudo ya rechaza las estrategias al azar."""
    from core.validate.config import ConfigValidacion
    from core.validate.contexto import Contexto
    from core.validate.significacion import azar, deflated_sharpe

    sig = ConfigValidacion.rapida().significacion
    n_series, por_serie = (10, 30) if COMPLETA else (3, 20)
    pasa_azar = pasa_dsr = total = 0
    for s in range(n_series):
        tabla = serie_sintetica(dias=DIAS, semilla=2000 + s, spread=SPREAD)
        ts = tabla.column("ts").to_numpy()
        for k in range(por_serie):
            with Registro(tmp_path / f"{s}-{k}.sqlite") as reg:
                ctx = Contexto(
                    grafo=e.azar(s * 100 + k, ("ambos", "largo", "corto")[k % 3]),
                    tabla=tabla,
                    simbolo="SINT",
                    ficha=e.ficha_sintetica(),
                    tf_base="H1",
                    tf="H1",
                    registro=reg,
                    raiz=tmp_path,
                    corte_ns=int(ts[-1]) + 3600 * 10**9,
                )
                idx = ctx.espacio.actual
                pasa_azar += azar(ctx, idx, sig, n_efectiva=1, semilla=k).pasa
                pasa_dsr += deflated_sharpe(ctx, idx, sig).pasa
                total += 1
    # Con n = 60 y p = 0,05, pasar 8 o más tiene una probabilidad del 1,5 %.
    limite = 0.05 + 3 * (0.05 * 0.95 / total) ** 0.5
    assert pasa_azar / total <= limite, f"azar: {pasa_azar} de {total}"
    assert pasa_dsr / total <= limite, f"Deflated Sharpe: {pasa_dsr} de {total}"


@pytest.mark.parametrize(
    ("multiplo", "detectada"),
    [(0.0, False), (0.5, False), (1.0, False), (4.0, True)]
    if COMPLETA
    else [(0.0, False), (4.0, True)],
)
def test_ventaja_plantada(registro: Registro, multiplo: float, detectada: bool) -> None:
    """Una ventaja que no pasa del coste se rechaza; desde 4 veces el coste, la suite la
    detecta (Moderado o mejor). Entre 2 y 3 veces es zona gris: con 2 años de prueba, la
    ventaja neta es del tamaño del coste y el ruido de muestreo decide (docs/calibracion.md)."""
    v = Ventaja(hora=10, barras=4, delta=multiplo * COSTE)
    tabla = serie_sintetica(dias=10 * 260, semilla=7, vol_diaria=0.005, spread=SPREAD, ventaja=v)
    inf = validar(e.ventaja(), tabla, registro, semilla=0)
    assert (inf.veredicto in ("moderado", "robusto")) == detectada, inf.explicacion


def test_deriva_plantada_rechazada_por_el_control_de_beta(registro: Registro) -> None:
    """Solo compras sin ventaja en una serie alcista: gana, pero solo por la deriva."""
    tabla = serie_sintetica(dias=10 * 260, semilla=11, deriva_anual=0.25, spread=SPREAD)
    inf = validar(e.solo_compras_cruce_ema(), tabla, registro, semilla=0)
    assert inf.veredicto == "rechazado"
    assert "deriva_del_activo" in inf.motivos


def test_sobreajuste_forzado(registro: Registro) -> None:
    """Diez parámetros optimizados a fondo (genética) sobre un paseo aleatorio."""
    tabla = serie_sintetica(dias=DIAS, semilla=13, spread=SPREAD)
    from core.optimize.optimizador import ConfigOptimizacion

    a_fondo = ConfigOptimizacion(metodo="genetica", presupuesto=5000 if COMPLETA else 500)
    inf = validar(e.muchos_parametros(), tabla, registro, semilla=0, optimizacion=a_fondo)
    assert inf.veredicto in ("fragil", "rechazado")
    # Y el PBO lo ve por su cuenta, aunque el embudo ya la haya parado: la mejor dentro de
    # muestra no es mejor que la media fuera.
    from core.validate.config import ConfigSignificacion
    from core.validate.significacion import pbo_de

    assert inf.optimizacion is not None
    p = pbo_de(inf.optimizacion.carpeta / "retornos.parquet", ConfigSignificacion())
    assert p.aplica and p.pbo is not None and not p.pasa, p


@pytest.mark.skipif(not COMPLETA, reason="solo en local, con FORJA_CALIBRACION=completa")
def test_entradas_al_azar_en_mercados_reales(tmp_path: Path) -> None:
    """500 estrategias al azar sobre los 7 mercados reales del almacén, en H1."""
    from cli.config import raiz_almacen
    from core.data.almacen import Almacen
    from core.flujos.validar import validar_en_almacen

    almacen = Almacen(raiz_almacen())
    simbolos = ("EURUSD", "GBPUSD", "USDJPY", "XAUUSD", "GDAXI", "ES", "NQ")
    rechazadas = total = 0
    for i in range(500):
        simbolo = simbolos[i % len(simbolos)]
        lado = ("ambos", "largo", "corto")[i % 3]
        inf = validar_en_almacen(
            e.azar(i, lado), simbolo, "H1", almacen=almacen, registro_ruta=tmp_path / "r.sqlite"
        )
        total += 1
        rechazadas += inf.veredicto == "rechazado"
    assert rechazadas / total >= 0.95, f"{rechazadas} de {total} rechazadas"
