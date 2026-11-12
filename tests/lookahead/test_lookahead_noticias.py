"""Prueba de lookahead de la pausa por noticias (plan de la fase 8, §6): con los datos cortados,
lo que el motor hizo antes del corte no cambia. El calendario es una entrada fija (las horas
programadas, que se publican antes): lo que no puede pasar es que una barra posterior cambie lo de
antes."""

import numpy as np
import pyarrow as pa

from core.data.calendario import ESQUEMA
from core.data.ficha import fichas_ejemplo
from core.engine.mercado import construir
from core.engine.motor import Config, ejecutar
from core.validate.sinteticas import serie_sintetica
from tests.unit.test_noticias import _grafo

HORA = 3600 * 10**9


def test_lookahead_pausa_noticias() -> None:
    tabla = serie_sintetica(dias=60, semilla=7)
    ficha = fichas_ejemplo()["EURUSD"]
    ts = tabla.column("ts").to_numpy()
    eventos = ts[30::37] + HORA // 3  # un evento cada 37 horas, a mitad de barra
    cal = pa.table({
        "ts": pa.array(eventos, pa.int64()), "moneda": pa.array(["USD"] * len(eventos)),
        "importancia": pa.array([3] * len(eventos), pa.int8()),
        "evento_id": pa.array(range(len(eventos)), pa.int64()),
        "nombre": pa.array(["e"] * len(eventos)),
    }, schema=ESQUEMA)  # fmt: skip
    for cerrar in ("no", "si"):
        g = _grafo(cerrar)
        completo_m = construir(tabla, "H1", "H1", ficha)
        completo_m.memo["calendario"] = cal
        completo = ejecutar(g, completo_m, Config()).operaciones
        assert completo.num_rows > 5
        for corte in (len(ts) // 3, len(ts) // 2, 2 * len(ts) // 3):
            m = construir(tabla.slice(0, corte), "H1", "H1", ficha)
            m.memo["calendario"] = cal
            cortado = ejecutar(g, m, Config()).operaciones
            fin = cortado.column("k_salida").to_numpy() < corte - 1
            a = cortado.filter(pa.array(fin))
            b = completo.filter(pa.array(completo.column("k_salida").to_numpy() < corte - 1))
            # Columna a columna, con NaN igual a NaN (sin stop, r y dist_stop son NaN).
            assert a.column_names == b.column_names and a.num_rows == b.num_rows
            for col in a.column_names:
                x, y = a.column(col).to_numpy(), b.column(col).to_numpy()
                if x.dtype.kind == "f":
                    np.testing.assert_array_equal(x, y, err_msg=f"{cerrar} {corte} {col}")
                else:
                    assert list(x) == list(y), (cerrar, corte, col)
