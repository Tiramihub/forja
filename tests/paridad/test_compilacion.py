"""Compilación de verdad con MetaEditor (marca `mt5`): necesita el terminal del PC y no corre
en la CI (ADR-0009). Se lanza con `uv run pytest -m mt5`."""

from pathlib import Path

import pytest

from core.graph.migrar import cargar_fichero
from core.mql.generador import generar
from core.mql.terminal import ErrorCompilacionMql, compilar, hay_terminal

pytestmark = [
    pytest.mark.mt5,
    pytest.mark.skipif(not hay_terminal(), reason="no hay MetaEditor en este PC"),
]

ESTRATEGIAS = Path(__file__).parent / "estrategias"
# Falta la 08: indicador.sar no pasa el golden.
CUBIERTAS = [
    "01_cruce_ema",
    "02_sma_objetivo_r",
    "03_rsi_media",
    "04_macd_trailing",
    "05_bollinger_breakeven",
    "06_estocastico_parcial",
    "07_adx_tendencia",
    "08_sar_contraria",
    "09_cci_tiempo",
    "10_medias",
    "11_ruptura_dia_oco",
    "12_limite_minimo_n",
    "13_primera_barra",
    "14_rango_dias",
    "15_filtros",
    "16_otro_timeframe",
    "17_viernes_y_dia",
    "18_stop_pct_dinero",
    "19_varias_posiciones",
    "20_dos_lados_atr",
    "21_regimen",
    "22_guardian",
    "23_guardian_regimen_spread",
    "24_logica_catalogo",
    "25_catalogo_nativos",
    "26_catalogo_calculados",
    "27_estructura",
    "28_triple_supertrend",
    "29_dashboard_multitemporal",
    "30_aproximacion_market_cipher",
    "31_tdi_squeeze",
    "32_guardian_anomalias",
    "33_modo_recuperacion",
    "34_ia",
    "35_kelly",
    "36_self_healer",
    "37_coma_en_papel",
    "38_enjambre_router",
    "39_qlearning",
    "40_lstm",
    "41_prop_firm",
    "42_kill_switch",
    "43_regimen_hmm",
    "44_pausa_noticias",
    "45_pattern_scalp",
    "46_filtro_calendario",
    "48_crt_niveles_a",
    "49_crt_niveles_b",
    "50_salidas_freqtrade",
]


@pytest.mark.parametrize("nombre", CUBIERTAS)
def test_compila_sin_errores_ni_advertencias(nombre: str, tmp_path: Path) -> None:
    g = cargar_fichero(ESTRATEGIAS / f"{nombre}.json")
    c = compilar(generar(g), f"prueba-{g.id}", tmp_path)
    assert c.ex5.stat().st_size > 0 and c.mq5.exists()
    assert "0 errors, 0 warnings" in c.registro


def test_un_error_bloquea_la_entrega(tmp_path: Path) -> None:
    with pytest.raises(ErrorCompilacionMql, match="errores"):
        compilar("void OnTick() { esto_no_existe(); }\n", "prueba-error", tmp_path)
    assert not (tmp_path / "prueba-error.ex5").exists()
