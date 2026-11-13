"""Reconstruye en grafos de Forja las reglas de los EA de la MQL5 Code Base que se pueden expresar
con los nodos que hay (`docs/fondeo/codebase/*.json`). El código de los EA no se copia ni se
ejecuta: se leyó y se volvió a escribir la regla. Lo que no se puede reproducir tal cual está en
`docs/fondeo/codebase/README.md`.

Uso: uv run python -m scripts.estrategias_codebase
"""

import json
from pathlib import Path
from typing import Any

from core.graph.migrar import cargar
from scripts.estrategias_fase13 import RIESGO_PCT, grafo, n

DESTINO = Path(__file__).resolve().parents[1] / "docs" / "fondeo" / "codebase"


def lunes_ibs(riesgo_pct: float = RIESGO_PCT) -> dict[str, Any]:
    """78343 Monday Dip Weekly Exit: lunes bajista con IBS <= 0,25, compra a la apertura del martes,
    sale al cierre del miércoles (o de cualquier barra posterior), stop del 10 %."""
    dias = ("martes", "miercoles", "jueves", "viernes", "sabado", "domingo")
    otros = {d: "excluir" for d in dias}
    sufijo = "" if riesgo_pct == RIESGO_PCT else f"-riesgo{riesgo_pct:g}"
    return grafo(f"codebase-78343-lunes-ibs{sufijo}", "Lunes bajista con IBS (Code Base 78343)",
                 "D1", [
        n("lunes", "filtro.dia_semana", lunes="operar", **otros),
        n("ayer", "logica.hace_n", {"serie": "precio.close"}, barras=1),
        n("baja", "logica.comparar", {"a": "precio.close", "b": "ayer.valor"}, operador="<"),
        n("arriba", "matematica.operacion", {"a": "precio.close", "b": "precio.low"},
          operacion="resta"),
        n("ancho", "matematica.operacion", {"a": "precio.high", "b": "precio.low"},
          operacion="resta"),
        n("ibs", "matematica.operacion", {"a": "arriba.valor", "b": "ancho.valor"},
          operacion="division"),
        n("tope", "matematica.constante", valor=0.25),
        n("ibs_bajo", "logica.comparar", {"a": "ibs.valor", "b": "tope.valor"}, operador="<="),
        n("caida", "logica.y", {"a": "baja", "b": "ibs_bajo"}),
        n("senal", "logica.y", {"a": "lunes", "b": "caida"}),
        n("desde_miercoles", "filtro.dia_semana", lunes="excluir", martes="excluir",
          miercoles="operar", jueves="operar", viernes="operar", sabado="excluir",
          domingo="excluir"),
        n("orden", "orden.mercado", {"senal": "senal"}, direccion="largo"),
        n("riesgo", "riesgo.porcentaje", {"orden": "orden"}, riesgo_pct=riesgo_pct),
        n("stop", "salida.stop_pct", {"orden": "orden"}, pct=10.0),
        n("salida", "salida.senal_contraria", {"orden": "orden", "senal": "desde_miercoles"}),
    ])  # fmt: skip


def ruptura_londres() -> dict[str, Any]:
    """78293 London Breakout: rango de 0:00 a 7:00 del servidor, órdenes stop en sus bordes de
    7:00 a 11:00, una entrada al día, objetivo 1,5 R y cierre a las 20:00. El EA pone las órdenes 10
    puntos fuera del rango: en Forja un nivel calculado no puede alimentar una orden, y 0,10 $ en el
    oro es menos que el diferencial. El stop del EA está al otro lado del rango; Forja no tiene stop
    a un nivel, así que va a 2 ATR (como la fase 13)."""
    return grafo("codebase-78293-ruptura-londres", "Ruptura de Londres (Code Base 78293)", "M15", [
        n("rango", "nivel.rango_sesion", desde_hora=0, desde_minuto=0, hasta_hora=7,
          hasta_minuto=0),
        n("ventana", "filtro.horario", desde_hora=7, desde_minuto=0, hasta_hora=11,
          hasta_minuto=0, reloj="broker"),
        n("cero", "matematica.constante", valor=0.0),
        n("listo", "logica.comparar", {"a": "rango.rango", "b": "cero.valor"}, operador=">"),
        n("puede", "logica.y", {"a": "ventana", "b": "listo"}),
        n("una_vez", "logica.primera_vez_dia", {"senal": "puede"}),
        n("cierre", "filtro.horario", desde_hora=20, desde_minuto=0, hasta_hora=24,
          hasta_minuto=0, reloj="broker"),
        n("orden", "orden.stop", {"senal": "una_vez", "nivel_largo": "rango.maximo",
                                  "nivel_corto": "rango.minimo"},
          direccion="ambos", max_posiciones=1, cancelar="barras", expiracion_barras=16,
          oco_ambiguo="descartar", colocacion="senal"),
        n("riesgo", "riesgo.porcentaje", {"orden": "orden"}, riesgo_pct=RIESGO_PCT),
        n("stop", "salida.stop_atr", {"orden": "orden"}, multiplo=2.0, periodo_atr=14),
        n("objetivo", "salida.objetivo_r", {"orden": "orden"}, multiplo=1.5),
        n("salida", "salida.senal_contraria", {"orden": "orden", "senal": "cierre"}),
        n("fin", "salida.tiempo", {"orden": "orden"}, modo="fin_dia", barras=1),
    ])  # fmt: skip


def falsa_ruptura() -> dict[str, Any]:
    """68082 DataTrader H4 Breakout: rango de las 4 primeras horas del día de Nueva York (7:00 a
    11:00 del servidor) y entrada cuando una barra de M5 cierra de vuelta dentro del rango (falsa
    ruptura). El stop del EA es el extremo de la salida; aquí, 2 ATR. Objetivo 2 R."""
    return grafo("codebase-68082-falsa-ruptura", "Falsa ruptura del rango de 4 h (Code Base 68082)",
                 "M5", [
        n("rango", "nivel.rango_sesion", desde_hora=7, desde_minuto=0, hasta_hora=11,
          hasta_minuto=0),
        n("despues", "filtro.horario", desde_hora=11, desde_minuto=0, hasta_hora=24,
          hasta_minuto=0, reloj="broker"),
        n("vuelve_arriba", "logica.cruza_arriba", {"a": "precio.close", "b": "rango.minimo"}),
        n("vuelve_abajo", "logica.cruza_abajo", {"a": "precio.close", "b": "rango.maximo"}),
        n("compra", "logica.y", {"a": "despues", "b": "vuelve_arriba"}),
        n("vende", "logica.y", {"a": "despues", "b": "vuelve_abajo"}),
        n("largo", "orden.mercado", {"senal": "compra"}, direccion="largo"),
        n("riesgo_l", "riesgo.porcentaje", {"orden": "largo"}, riesgo_pct=RIESGO_PCT),
        n("stop_l", "salida.stop_atr", {"orden": "largo"}, multiplo=2.0, periodo_atr=14),
        n("objetivo_l", "salida.objetivo_r", {"orden": "largo"}, multiplo=2.0),
        n("corto", "orden.mercado", {"senal": "vende"}, direccion="corto"),
        n("riesgo_c", "riesgo.porcentaje", {"orden": "corto"}, riesgo_pct=RIESGO_PCT),
        n("stop_c", "salida.stop_atr", {"orden": "corto"}, multiplo=2.0, periodo_atr=14),
        n("objetivo_c", "salida.objetivo_r", {"orden": "corto"}, multiplo=2.0),
    ])  # fmt: skip


def cruce_ema() -> dict[str, Any]:
    """74135 EMA Cross EA: cruce de las EMA de 9 y 21 al cierre, stop de 300 puntos y objetivo de
    600 (en el EURUSD, 30 y 60 pips)."""
    return grafo("codebase-74135-cruce-ema", "Cruce de EMA 9/21 (Code Base 74135)", "H1", [
        n("rapida", "indicador.ema", {"serie": "precio.close"}, periodo=9),
        n("lenta", "indicador.ema", {"serie": "precio.close"}, periodo=21),
        n("sube", "logica.cruza_arriba", {"a": "rapida.valor", "b": "lenta.valor"}),
        n("baja", "logica.cruza_abajo", {"a": "rapida.valor", "b": "lenta.valor"}),
        n("largo", "orden.mercado", {"senal": "sube"}, direccion="largo"),
        n("riesgo_l", "riesgo.porcentaje", {"orden": "largo"}, riesgo_pct=RIESGO_PCT),
        n("stop_l", "salida.stop_fijo", {"orden": "largo"}, distancia=300, unidad="puntos"),
        n("objetivo_l", "salida.objetivo_fijo", {"orden": "largo"}, distancia=600,
          unidad="puntos"),
        n("corto", "orden.mercado", {"senal": "baja"}, direccion="corto"),
        n("riesgo_c", "riesgo.porcentaje", {"orden": "corto"}, riesgo_pct=RIESGO_PCT),
        n("stop_c", "salida.stop_fijo", {"orden": "corto"}, distancia=300, unidad="puntos"),
        n("objetivo_c", "salida.objetivo_fijo", {"orden": "corto"}, distancia=600,
          unidad="puntos"),
    ])  # fmt: skip


ESTRATEGIAS = {
    "78343-lunes-ibs": lunes_ibs(),
    # En el GBR.IDX, con el 0,5 % de 10 000 y un stop del 10 % del FTSE, el lote sale por debajo
    # del mínimo (0,1) y no hay ni una operación: la misma regla al 1 %.
    "78343-lunes-ibs-riesgo1": lunes_ibs(1.0),
    "78293-ruptura-londres": ruptura_londres(),
    "68082-falsa-ruptura": falsa_ruptura(),
    "74135-cruce-ema": cruce_ema(),
}


def main() -> None:
    DESTINO.mkdir(parents=True, exist_ok=True)
    for nombre, g in ESTRATEGIAS.items():
        texto = json.dumps(g, ensure_ascii=False, indent=2) + "\n"
        cargar(texto)  # valida (reglas G01-G10) antes de escribir
        (DESTINO / f"{nombre}.json").write_text(texto, encoding="utf-8")
        print(f"{nombre}: {len(g['nodos'])} nodos")


if __name__ == "__main__":
    main()
