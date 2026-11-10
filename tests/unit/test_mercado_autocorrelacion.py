"""Revisión del cierre de la 5b: la autocorrelación del análisis de mercado salía siempre +1
(se correlacionaba la serie consigo misma)."""

import json
import re

from core.quantlab.mercado import analizar
from tests.lookahead.test_lookahead_nodos import _mercado

PATRON = r"Autocorrelación de un retorno con el siguiente: ([+-][0-9]+\.[0-9]+)"


def test_la_autocorrelacion_de_un_paseo_aleatorio_es_pequena() -> None:
    texto = json.dumps(analizar(_mercado("M15")), ensure_ascii=False)
    encontrado = re.search(PATRON, texto)
    assert encontrado is not None
    valor = float(encontrado.group(1))
    assert abs(valor) < 0.2, valor
