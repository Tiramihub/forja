"""Escribe los dos grafos de la CRT del oro en D1 (fase 22, ADR-0070): A (stop en el extremo de la
vela 1, la regla que dicta) y B (stop en el extremo del barrido, la vela 2, sus ejemplos). El resto
es igual y exacto (`docs/plan-fase-22.md`, §2). La barra de la señal es la vela 2.

Uso: uv run python docs/fase22/grafos_crt.py
"""

from __future__ import annotations

import json
from pathlib import Path

DIR = Path(__file__).resolve().parents[2] / "docs" / "redes21" / "grafos"


def v(x: object) -> dict[str, object]:
    return {"valor": x}


def nodo(
    id_: str, tipo: str, entradas: dict[str, str] | None = None, **params: object
) -> dict[str, object]:
    return {
        "id": id_,
        "tipo": tipo,
        "entradas": entradas or {},
        "params": {k: v(x) for k, x in params.items()},
    }


def comparar(id_: str, a: str, op: str, b: str) -> dict[str, object]:
    return nodo(id_, "logica.comparar", {"a": a, "b": b}, operador=op)


def y(id_: str, a: str, b: str) -> dict[str, object]:
    return nodo(id_, "logica.y", {"a": a, "b": b})


def grafo(lectura: str) -> dict[str, object]:
    n = [
        # la vela 1 (el día anterior a la señal) y la vela 2 (la de la señal)
        nodo("v1", "nivel.dia", cual="anterior", precio="bid"),
        nodo("v1_apertura", "logica.hace_n", {"serie": "precio.open"}, barras=1),
        nodo("v1_cierre", "logica.hace_n", {"serie": "precio.close"}, barras=1),
        # doji: |cierre − apertura| ≤ 0,4 × rango
        nodo(
            "cuerpo_signo",
            "matematica.operacion",
            {"a": "v1_cierre.valor", "b": "v1_apertura.valor"},
            operacion="resta",
        ),
        nodo("cuerpo", "matematica.absoluto", {"serie": "cuerpo_signo.valor"}),
        nodo("cuarenta", "matematica.constante", valor=0.4),
        nodo(
            "tope_cuerpo",
            "matematica.operacion",
            {"a": "v1.rango", "b": "cuarenta.valor"},
            operacion="producto",
        ),
        comparar("doji", "cuerpo.valor", "<=", "tope_cuerpo.valor"),
        # cierre de la vela 2 estrictamente dentro de la vela 1
        comparar("cierra_sobre_minimo", "precio.close", ">", "v1.minimo"),
        comparar("cierra_bajo_maximo", "precio.close", "<", "v1.maximo"),
        y("cierra_dentro", "cierra_sobre_minimo.senal", "cierra_bajo_maximo.senal"),
        # barrido del mínimo sin tocar el máximo (igualar es tocar) → largo
        comparar("rompe_minimo", "precio.low", "<", "v1.minimo"),
        comparar("no_toca_maximo", "precio.high", "<", "v1.maximo"),
        y("barre_minimo", "rompe_minimo.senal", "no_toca_maximo.senal"),
        y("largo_a", "doji.senal", "barre_minimo.senal"),
        y("senal_largo", "largo_a.senal", "cierra_dentro.senal"),
        # barrido del máximo sin tocar el mínimo → corto
        comparar("rompe_maximo", "precio.high", ">", "v1.maximo"),
        comparar("no_toca_minimo", "precio.low", ">", "v1.minimo"),
        y("barre_maximo", "rompe_maximo.senal", "no_toca_minimo.senal"),
        y("corto_a", "doji.senal", "barre_maximo.senal"),
        y("senal_corto", "corto_a.senal", "cierra_dentro.senal"),
    ]
    stop_largo = "v1.minimo" if lectura == "a" else "precio.low"
    stop_corto = "v1.maximo" if lectura == "a" else "precio.high"
    for lado, senal, stop in (
        ("largo", "senal_largo", stop_largo),
        ("corto", "senal_corto", stop_corto),
    ):
        nivel = "nivel_largo" if lado == "largo" else "nivel_corto"
        n += [
            nodo(f"orden_{lado}", "orden.mercado", {"senal": f"{senal}.senal"}, direccion=lado),
            nodo(
                f"stop_{lado}", "salida.stop_nivel", {"orden": f"orden_{lado}.orden", nivel: stop}
            ),
            nodo(
                f"objetivo_{lado}",
                "salida.objetivo_nivel",
                {"orden": f"orden_{lado}.orden", nivel: "v1.medio"},
            ),
            nodo(f"rr_{lado}", "guardian.rr_minimo", {"orden": f"orden_{lado}.orden"}, minimo=0.5),
            nodo(
                f"tiempo_{lado}",
                "salida.tiempo",
                {"orden": f"orden_{lado}.orden"},
                modo="barras",
                barras=3,
            ),
            nodo(
                f"riesgo_{lado}",
                "riesgo.porcentaje",
                {"orden": f"orden_{lado}.orden"},
                riesgo_pct=1.0,
            ),
        ]
    nombre = {
        "a": "stop en el extremo de la vela 1 (la regla que dicta)",
        "b": "stop en el extremo del barrido (sus ejemplos en vivo)",
    }[lectura]
    return {
        "schema_version": "1.1",
        "id": f"crt-oro-d1-{lectura}",
        "nombre": f"CRT en oro D1 (Jack's Backtesting), lectura {lectura.upper()}: {nombre}",
        "simbolo_por_defecto": "XAUUSD",
        "timeframe": "D1",
        "nodos": n,
    }


if __name__ == "__main__":
    for lectura in ("a", "b"):
        (DIR / f"crt-oro-d1-{lectura}.json").write_text(
            json.dumps(grafo(lectura), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    print("escritos")
