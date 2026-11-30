"""Generador MQL (§11, plan de la fase 3 §1, §2 y §10). Se escribieron antes que el
generador. Lo que aún no cubre va con `xfail(strict=True)`: la CI sigue en verde y, en cuanto
una pase, obliga a quitar la marca.

- **Determinismo.** El mismo grafo da el mismo código, byte a byte: dos veces, en otro
  proceso y con los nodos del JSON en otro orden.
- **Exportabilidad.** Un nodo no exportable para la exportación, con su lista.
- **Cabecera.** Lleva los hashes y el grafo, para la vuelta completa (`.mq5` → grafo →
  `.mq5`).
- **Instantáneas.** El código de las 20 estrategias de referencia queda en
  `tests/paridad/mq5/`. Con `FORJA_ACTUALIZAR_INSTANTANEAS=1` se reescriben: el cambio se ve
  en el diff y se revisa.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from core.graph.catalogo import CATALOGO
from core.graph.hash import hash_completo, hash_logica
from core.graph.migrar import cargar, cargar_fichero
from tests.calibration import estrategias as e

RAIZ = Path(__file__).resolve().parents[2]
ESTRATEGIAS = sorted((RAIZ / "tests" / "paridad" / "estrategias").glob("*.json"))
INSTANTANEAS = RAIZ / "tests" / "paridad" / "mq5"
ACTUALIZAR = os.environ.get("FORJA_ACTUALIZAR_INSTANTANEAS") == "1"
# Las estrategias cuyos nodos ya tienen plantilla.
CUBIERTAS = {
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
    "47_rango_sesion",
    "48_crt_niveles_a",
    "49_crt_niveles_b",
    "50_salidas_freqtrade",
}
# Lo que solo se exporta a MQL5, de momento (MQL4 lo rechaza con un error claro).
SOLO_MQL5 = {"36_self_healer", "37_coma_en_papel", "40_lstm", "50_salidas_freqtrade"}
SIN_PLANTILLA = pytest.mark.xfail(reason="sus nodos llegan en los pasos 4 y 5", strict=True)


def generar(grafo: Any, lenguaje: str = "mql5") -> str:
    from core.mql.generador import generar as gen

    texto: str = gen(grafo, lenguaje=lenguaje)
    return texto


@pytest.mark.parametrize("lenguaje", ["mql5", "mql4"])
def test_determinista(lenguaje: str) -> None:
    g = cargar_fichero(ESTRATEGIAS[0])
    a = generar(g, lenguaje)
    assert a == generar(g, lenguaje)
    # En otro proceso, los mismos bytes.
    codigo = (
        "import sys; from pathlib import Path; from core.graph.migrar import cargar_fichero; "
        "from core.mql.generador import generar; "
        f"sys.stdout.buffer.write(generar(cargar_fichero(Path(r'{ESTRATEGIAS[0]}')), "
        f"lenguaje='{lenguaje}').encode('utf-8'))"
    )
    otro = subprocess.run(
        [sys.executable, "-c", codigo], capture_output=True, check=True, cwd=RAIZ
    ).stdout
    assert otro == a.encode("utf-8")


def test_el_orden_del_json_no_cambia_el_codigo() -> None:
    datos = json.loads(ESTRATEGIAS[0].read_text(encoding="utf-8"))
    al_reves = datos | {"nodos": list(reversed(datos["nodos"]))}
    assert generar(cargar(datos)) == generar(cargar(al_reves))


def test_un_nodo_no_exportable_para_la_exportacion() -> None:
    from core.mql.generador import ErrorExportacion

    with pytest.raises(ErrorExportacion, match=r"filtro\.azar"):
        generar(e.azar(0, "largo"))


def test_cabecera_y_vuelta_completa() -> None:
    from core.mql.generador import grafo_de_mq

    g = cargar_fichero(ESTRATEGIAS[0])
    texto = generar(g)
    assert texto.isascii()  # MetaEditor y los diffs no dependen de ninguna codificación
    assert hash_logica(g) in texto and hash_completo(g) in texto
    assert "Generado por Forja" in texto
    vuelta = grafo_de_mq(texto)
    assert hash_completo(vuelta) == hash_completo(g)
    assert generar(vuelta) == texto


def test_un_input_por_parametro() -> None:
    g = cargar_fichero(ESTRATEGIAS[0])
    entradas = re.findall(r"^input \w+ (\w+) =", generar(g), re.MULTILINE)
    assert {f"{n.id}_{p}" for n in g.nodos for p in n.params} <= set(entradas)


def test_un_fichero_que_no_es_de_forja_no_tiene_grafo() -> None:
    from core.mql.generador import ErrorExportacion, grafo_de_mq

    with pytest.raises(ErrorExportacion, match="no lo gener"):
        grafo_de_mq("void OnTick() {}\n")


def test_exportable_es_tener_plantilla() -> None:
    from core.mql.generador import plantillas_de_nodos

    exportables = {t for t in CATALOGO.tipos() if CATALOGO.obtener(t).exportable}
    assert exportables == set(plantillas_de_nodos())


def test_la_senal_se_lee_de_barras_cerradas() -> None:
    """Sin lookahead: decide con la barra 1 (la última cerrada) y nunca copia la 0."""
    texto = generar(cargar_fichero(ESTRATEGIAS[0]))
    assert "CopyBuffer(h_rapida, 0, 1, FORJA_PROFUNDIDAD" in texto
    assert not re.search(r"Copy\w+\([^,]+, [^,]+, 0,", texto)
    assert "FORJA_PROFUNDIDAD = 2;" in texto  # la cruz necesita dos barras


def test_el_diagnostico_vuelca_cada_nodo() -> None:
    texto = generar(cargar_fichero(ESTRATEGIAS[0]))
    assert "tiempo_servidor,baja.evento,lenta.valor,rapida.valor,sube.evento" in texto
    assert "ValorDiagnostico(s_rapida_valor[0])" in texto


def test_compilar_lee_el_registro() -> None:
    from core.mql.terminal import leer_registro

    assert leer_registro("Result: 0 errors, 0 warnings, 900 msec elapsed")[:2] == (0, 0)
    e, a, lineas = leer_registro(
        "ea.mq5(10,3) : error 256: undeclared identifier\n"
        "ea.mq5(12,1) : warning 43: possible loss of data\n"
        "Result: 1 errors, 1 warnings, 900 msec elapsed"
    )
    assert (e, a) == (1, 1) and len(lineas) == 2
    assert leer_registro("")[0] == 1  # un registro vacío nunca es una compilación limpia


def test_exportar_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from cli.main import main

    assert main(["exportar", str(ESTRATEGIAS[0]), "--salida", str(tmp_path)]) == 0
    salida = capsys.readouterr().out
    assert "paridad" in salida
    assert (tmp_path / "ref-01-cruce-ema.mq5").read_text(encoding="ascii") == generar(
        cargar_fichero(ESTRATEGIAS[0])
    )
    # filtro.azar no es exportable nunca: sirve de ejemplo estable.
    azar = tmp_path / "azar.json"
    azar.write_text(e.azar(0, "largo").model_dump_json(), encoding="utf-8")
    assert main(["exportar", str(azar), "--salida", str(tmp_path)]) == 1
    assert "sin plantilla" in capsys.readouterr().err


CASOS = [
    pytest.param(
        f,
        lenguaje,
        id=f"{lenguaje}-{f.stem}",
        marks=() if f.stem in CUBIERTAS else SIN_PLANTILLA,
    )
    for f in ESTRATEGIAS
    for lenguaje in ("mql5", "mql4")
    if lenguaje == "mql5" or f.stem not in SOLO_MQL5
]


@pytest.mark.parametrize(("estrategia", "lenguaje"), CASOS)
def test_instantaneas(estrategia: Path, lenguaje: str) -> None:
    texto = generar(cargar_fichero(estrategia), lenguaje)
    ruta = INSTANTANEAS / f"{estrategia.stem}.{'mq5' if lenguaje == 'mql5' else 'mq4'}"
    if ACTUALIZAR:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto, encoding="utf-8", newline="\n")
    assert ruta.read_text(encoding="utf-8") == texto


@pytest.mark.parametrize("fichero", ESTRATEGIAS, ids=lambda f: f.stem)
def test_mql4_no_usa_nada_de_mql5(fichero: Path) -> None:
    """Sin compilador de MQL4 en este PC: al menos, ni handles ni la librería de MT5."""
    if fichero.stem in SOLO_MQL5:
        from core.mql.generador import ErrorExportacion

        with pytest.raises(ErrorExportacion, match="solo se exporta a MQL5"):
            generar(cargar_fichero(fichero), "mql4")
        return
    texto = generar(cargar_fichero(fichero), "mql4")
    assert texto.isascii() and "#property strict" in texto
    for de_mql5 in ("CopyBuffer", "CTrade", "Trade.mqh", "comercio.", "PositionSelect"):
        assert de_mql5 not in texto, de_mql5
    assert not re.search(r"\bh_\w+", texto), "un handle en MQL4"


def test_mql4_rechaza_lo_que_no_puede_calcular() -> None:
    from core.mql.generador import ErrorExportacion

    g = cargar_fichero(ESTRATEGIAS[0])
    datos = json.loads(g.model_dump_json())
    for n in datos["nodos"]:
        if n["id"] == "rapida":
            n["tipo"] = "indicador.dema"
            n["entradas"]["serie"] = "precio.open"
    with pytest.raises(ErrorExportacion, match="sobre el cierre"):
        generar(cargar(datos), "mql4")


def test_mql4_no_se_compila_con_metaeditor_5(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from cli.main import main

    args = ["exportar", str(ESTRATEGIAS[0]), "--mql4", "--compilar", "--salida", str(tmp_path)]
    assert main(args) == 1
    assert "MetaEditor de MT4" in capsys.readouterr().err


@pytest.mark.parametrize("lenguaje", ["mql5", "mql4"])
def test_al_reiniciar_recupera_su_estado_y_no_repite_la_barra(lenguaje: str) -> None:
    texto = generar(cargar_fichero(ESTRATEGIAS[0]), lenguaje)
    assert "Recuperar();" in texto
    assert "if(!arrancado && !Arrancar(barra))" in texto and "ultima_barra = actual;" in texto


def test_tras_un_fallo_de_conexion_no_reenvia_la_orden() -> None:
    texto = generar(cargar_fichero(ESTRATEGIAS[0]))
    assert "TRADE_RETCODE_TIMEOUT" not in texto and "TRADE_RETCODE_CONNECTION" not in texto
