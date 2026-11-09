"""Congelar los nodos de IA de un grafo (ADR-0017, ADR-0043): cada uno se entrena con todas las
barras anteriores al corte del holdout cuya etiqueta se conoce, y el modelo queda en el grafo. Ese
grafo es el que se exporta: el motor y el EA evalúan el mismo modelo."""

from typing import Any

import numpy as np

from core import ia
from core.data.almacen import Almacen
from core.engine.compilar import _params, evaluar_series
from core.flujos.quantlab import mercado_hasta_corte
from core.graph.catalogo import CATALOGO
from core.graph.esquema import Grafo
from core.trials.registro import Registro


def congelar_grafo(
    grafo: Grafo, simbolo: str, *, almacen: Almacen, registro: Registro, tf: str | None = None
) -> tuple[Grafo, dict[str, Any]]:
    """El grafo con el modelo de cada nodo de IA congelado, y un resumen por nodo."""
    ias = [n for n in grafo.nodos if CATALOGO.obtener(n.tipo).categoria == "ia"]
    if not ias:
        raise ValueError("el grafo no tiene nodos de IA que congelar")
    m, _ficha, dataset_id, corte, _avisos = mercado_hasta_corte(
        simbolo, tf or grafo.timeframe, almacen, registro
    )
    sin_modelo = grafo.model_copy(
        update={"nodos": [n.model_copy(update={"modelo": None}) for n in grafo.nodos]}
    )
    ev = evaluar_series(sin_modelo, m)
    resumen: dict[str, Any] = {"simbolo": simbolo, "dataset_id": dataset_id, "corte": corte}
    nuevos = {}
    for n in ias:
        cols = [
            np.asarray(ev.resolver(n.entradas[k]), np.float64)
            for k in ("x1", "x2", "x3", "x4")
            if k in n.entradas
        ]
        modelo = ia.congelar(n.tipo, np.column_stack(cols), m.barra.c, _params(n))
        modelo["hasta"] = corte
        nuevos[n.id] = modelo
        resumen[n.id] = {"tipo": modelo["tipo"], "muestras": modelo["muestras"]}
    nodos = [
        n.model_copy(update={"modelo": nuevos[n.id]}) if n.id in nuevos else n for n in grafo.nodos
    ]
    return grafo.model_copy(update={"nodos": nodos}), resumen
