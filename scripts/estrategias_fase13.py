"""Genera los grafos de las cinco estrategias registradas de la fase 13
(`docs/fondeo/estrategias/*.json`) a partir de sus fichas. Reproducible: correrlo otra vez da los
mismos ficheros.

Uso: uv run python -m scripts.estrategias_fase13
"""

import json
from pathlib import Path
from typing import Any

from core.graph.migrar import cargar

DESTINO = Path(__file__).resolve().parents[1] / "docs" / "fondeo" / "estrategias"
RIESGO_PCT = 0.5


def v(valor: Any, **opt: Any) -> dict[str, Any]:
    d: dict[str, Any] = {"valor": valor}
    if opt:
        d |= opt | {"optimizable": True}
    return d


def n(id_: str, tipo: str, entradas: dict[str, str] | None = None, **params: Any) -> dict[str, Any]:
    nodo: dict[str, Any] = {
        "id": id_,
        "tipo": tipo,
        "params": {k: (p if isinstance(p, dict) else {"valor": p}) for k, p in params.items()},
    }
    if entradas:
        nodo["entradas"] = entradas
    return nodo


def grafo(id_: str, nombre: str, tf: str, nodos: list[dict[str, Any]]) -> dict[str, Any]:
    return {"schema_version": "1.1", "id": id_, "nombre": nombre, "timeframe": tf, "nodos": nodos}


def orb(id_: str, nombre: str, desde: tuple[int, int], hasta_h: int, hasta_m: dict[str, Any],
        ventana: tuple[int, int, int, int]) -> dict[str, Any]:  # fmt: skip
    dh, dm = desde
    vh, vm, fh, fm = ventana
    return grafo(id_, nombre, "M5", [
        n("rango", "nivel.rango_sesion", desde_hora=dh, desde_minuto=dm, hasta_hora=hasta_h,
          hasta_minuto=hasta_m),
        n("ventana", "filtro.horario", desde_hora=vh, desde_minuto=vm, hasta_hora=fh,
          hasta_minuto=fm, reloj="broker"),
        # Un intento al día (plan de la fase 13): las órdenes se ponen una sola vez, la primera
        # barra de la ventana con el rango ya formado, y viven hasta que salta una o acaba el día.
        n("cero", "matematica.constante", valor=0.0),
        n("listo", "logica.comparar", {"a": "rango.rango", "b": "cero.valor"}, operador=">"),
        n("puede", "logica.y", {"a": "ventana", "b": "listo"}),
        n("una_vez", "logica.primera_vez_dia", {"senal": "puede"}),
        n("orden", "orden.stop", {"senal": "una_vez", "nivel_largo": "rango.maximo",
                                  "nivel_corto": "rango.minimo"},
          direccion="ambos", max_posiciones=1, cancelar="fin_dia", expiracion_barras=1,
          oco_ambiguo="descartar", colocacion="senal"),
        n("riesgo", "riesgo.porcentaje", {"orden": "orden"}, riesgo_pct=RIESGO_PCT),
        n("stop", "salida.stop_atr", {"orden": "orden"},
          multiplo=v(2.0, min=1.5, max=3.0, paso=0.5), periodo_atr=14),
        n("fin", "salida.tiempo", {"orden": "orden"}, modo="fin_dia", barras=1),
    ])  # fmt: skip


def rsi2() -> dict[str, Any]:
    return grafo("fase13-rsi2-indices", "RSI(2) en índices (fase 13)", "D1", [
        n("media200", "indicador.sma", {"serie": "precio.close"}, periodo=200),
        n("media5", "indicador.sma", {"serie": "precio.close"}, periodo=5),
        n("rsi", "indicador.rsi", {"serie": "precio.close"}, periodo=2),
        n("umbral", "matematica.constante", valor=v(10.0, min=5.0, max=15.0, paso=5.0)),
        n("tendencia", "logica.comparar", {"a": "precio.close", "b": "media200.valor"},
          operador=">"),
        n("sobreventa", "logica.comparar", {"a": "rsi.valor", "b": "umbral.valor"}, operador="<"),
        n("senal", "logica.y", {"a": "tendencia", "b": "sobreventa"}),
        n("recupera", "logica.comparar", {"a": "precio.close", "b": "media5.valor"},
          operador=">"),
        n("orden", "orden.mercado", {"senal": "senal"}, direccion="largo"),
        n("riesgo", "riesgo.porcentaje", {"orden": "orden"}, riesgo_pct=RIESGO_PCT),
        n("stop", "salida.stop_atr", {"orden": "orden"}, multiplo=3.0, periodo_atr=14),
        n("salida", "salida.senal_contraria", {"orden": "orden", "senal": "recupera"}),
        n("diez_dias", "salida.tiempo", {"orden": "orden"}, modo="barras", barras=10),
    ])  # fmt: skip


def oro() -> dict[str, Any]:
    return grafo("fase13-rango-asiatico-oro", "Rango asiático en el oro (fase 13)", "M15", [
        n("rango", "nivel.rango_sesion", desde_hora=2, desde_minuto=0,
          hasta_hora=v(9, min=8, max=10, paso=1), hasta_minuto=0),
        n("ventana", "filtro.horario", desde_hora=9, desde_minuto=0, hasta_hora=13,
          hasta_minuto=0, reloj="broker"),
        n("orden", "orden.stop", {"senal": "ventana", "nivel_largo": "rango.maximo",
                                  "nivel_corto": "rango.minimo"},
          direccion="ambos", max_posiciones=1, cancelar="fin_dia", expiracion_barras=1,
          oco_ambiguo="descartar", colocacion="senal"),
        n("riesgo", "riesgo.porcentaje", {"orden": "orden"}, riesgo_pct=RIESGO_PCT),
        n("stop", "salida.stop_atr", {"orden": "orden"},
          multiplo=v(1.5, min=1.0, max=2.0, paso=0.25), periodo_atr=14),
        n("fin", "salida.tiempo", {"orden": "orden"}, modo="fin_dia", barras=1),
    ])  # fmt: skip


def deriva() -> dict[str, Any]:
    dias = {d: "operar" for d in ("lunes", "martes", "miercoles", "jueves", "sabado", "domingo")}
    return grafo("fase13-deriva-nocturna", "Deriva nocturna (fase 13)", "M15", [
        n("cierre_contado", "filtro.horario", desde_hora=22, desde_minuto=45, hasta_hora=23,
          hasta_minuto=0, reloj="broker"),
        n("dias", "filtro.dia_semana", viernes="excluir", **dias),
        n("senal", "logica.y", {"a": "cierre_contado", "b": "dias"}),
        n("apertura", "filtro.horario", desde_hora=16, desde_minuto=15, hasta_hora=16,
          hasta_minuto=30, reloj="broker"),
        n("orden", "orden.mercado", {"senal": "senal"}, direccion="largo"),
        n("riesgo", "riesgo.porcentaje", {"orden": "orden"}, riesgo_pct=RIESGO_PCT),
        n("stop", "salida.stop_atr", {"orden": "orden"}, multiplo=3.0, periodo_atr=14),
        n("salida", "salida.senal_contraria", {"orden": "orden", "senal": "apertura"}),
    ])  # fmt: skip


def cambio_mes() -> dict[str, Any]:
    return grafo("fase13-cambio-de-mes", "Cambio de mes (fase 13)", "D1", [
        n("penultimo", "filtro.calendario", campo="habil_mes", desde=-2, hasta=-2, barra="esta"),
        n("fin_ventana", "filtro.calendario", campo="habil_mes",
          desde=v(3, min=2, max=4, paso=1), hasta=5, barra="esta"),
        n("orden", "orden.mercado", {"senal": "penultimo"}, direccion="largo"),
        n("riesgo", "riesgo.porcentaje", {"orden": "orden"}, riesgo_pct=RIESGO_PCT),
        n("stop", "salida.stop_atr", {"orden": "orden"}, multiplo=3.0, periodo_atr=14),
        n("salida", "salida.senal_contraria", {"orden": "orden", "senal": "fin_ventana"}),
    ])  # fmt: skip


ESTRATEGIAS = {
    "orb-indices-eeuu": orb("fase13-orb-eeuu", "ORB en índices de EE. UU. (fase 13)", (16, 30), 17,
                            v(0, min=0, max=30, paso=15), (17, 0, 23, 0)),
    "orb-indices-europa": orb("fase13-orb-europa", "ORB en índices europeos (fase 13)", (10, 0),
                              10, v(30, min=15, max=45, paso=15), (10, 15, 18, 30)),
    "rsi2-indices": rsi2(),
    "rango-asiatico-oro": oro(),
    "deriva-nocturna": deriva(),
    "cambio-de-mes": cambio_mes(),
}  # fmt: skip


def main() -> None:
    for nombre, g in ESTRATEGIAS.items():
        texto = json.dumps(g, ensure_ascii=False, indent=2) + "\n"
        cargar(texto)  # valida (reglas G01-G10) antes de escribir
        (DESTINO / f"{nombre}.json").write_text(texto, encoding="utf-8")
        print(f"{nombre}: {len(g['nodos'])} nodos")


if __name__ == "__main__":
    main()
