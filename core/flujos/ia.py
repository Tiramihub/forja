"""Congelar los nodos de IA de un grafo (ADR-0017, ADR-0043): cada uno se entrena con todas las
barras anteriores al corte del holdout cuya etiqueta se conoce, y el modelo queda en el grafo. Ese
grafo es el que se exporta: el motor y el EA evalúan el mismo modelo."""

from typing import Any

import numpy as np

from core import ia
from core.data.almacen import Almacen
from core.engine.compilar import _params, evaluar_series, orden_topologico
from core.flujos.quantlab import mercado_hasta_corte
from core.graph.esquema import Grafo
from core.trials.registro import Registro


def congelar_grafo(
    grafo: Grafo, simbolo: str, *, almacen: Almacen, registro: Registro, tf: str | None = None
) -> tuple[Grafo, dict[str, Any]]:
    """El grafo con el modelo de cada nodo de IA congelado, y un resumen por nodo."""
    ias = [n for n in grafo.nodos if n.tipo in ia.ENTRENADOS]
    if not ias:
        raise ValueError("el grafo no tiene nodos de IA que congelar")
    if tf is not None and tf != grafo.timeframe:
        raise ValueError(
            f"el grafo opera en {grafo.timeframe}: sus modelos se congelan en ese timeframe"
        )
    m, _ficha, dataset_id, corte, _avisos = mercado_hasta_corte(
        simbolo, tf or grafo.timeframe, almacen, registro
    )
    resumen: dict[str, Any] = {"simbolo": simbolo, "dataset_id": dataset_id, "corte": corte}
    nuevos: dict[str, dict[str, Any]] = {}
    # En orden: un nodo de IA que lee otro aprende con lo que dará el de arriba ya congelado, que
    # es lo que leerá en el EA (revisión del cierre de la 5b).
    ias = [n for n in orden_topologico(grafo) if n.tipo in ia.ENTRENADOS]
    for n in ias:
        actual = grafo.model_copy(
            update={
                "nodos": [x.model_copy(update={"modelo": nuevos.get(x.id)}) for x in grafo.nodos]
            }
        )
        ev = evaluar_series(actual, m, congelado_siempre=True)
        cols = [
            np.asarray(ev.resolver(n.entradas[k]), np.float64)
            for k in ("x1", "x2", "x3", "x4")
            if k in n.entradas
        ]
        x = np.column_stack(cols) if cols else np.empty((len(m.barra.c), 0))  # el HMM: ninguna
        modelo = ia.congelar(n.tipo, x, m.barra.c, _params(n))
        modelo["hasta"] = corte
        modelo["simbolo"] = simbolo
        nuevos[n.id] = modelo
        resumen[n.id] = {"tipo": modelo["tipo"], "muestras": modelo["muestras"]}
    nodos = [
        n.model_copy(update={"modelo": nuevos[n.id]}) if n.id in nuevos else n for n in grafo.nodos
    ]
    return grafo.model_copy(update={"nodos": nodos}), resumen
