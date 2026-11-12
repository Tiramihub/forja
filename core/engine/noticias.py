"""La pausa por noticias del Guardian en el motor (plan de la fase 8, §2; ADR-0053).

La decisión del cierre de la barra *j* se ejecuta en la apertura de *j + 1*: esa es la hora que se
mira. No abre si la apertura cae en la ventana de algún evento de las monedas del símbolo con la
importancia pedida, `[evento − antes, evento + después)`; con «cerrar», sale ahí mismo.

Los eventos son los del calendario (`core/data/calendario.py`), solo con su hora programada, que se
publica con antelación: mirar un evento de dentro de 30 minutos no es mirar el futuro. El EA hace
lo mismo con el mismo CSV en el tester.
"""

from typing import Any

import numpy as np

from core.data import calendario as cal
from core.engine.mercado import Mercado

IMPORTANCIA_MIN = {"baja": 1, "media": 2, "alta": 3}
MINUTO_NS = 60 * 10**9


class SinCalendario(ValueError):
    pass


def calendario_de(m: Mercado) -> Any:
    """El calendario del mercado (si se le puso en `memo`) o el del almacén del proceso."""
    tabla = m.memo.get("calendario")
    if tabla is None:
        tabla, _ = cal.activo()
    if tabla is None or tabla.num_rows == 0:
        raise SinCalendario(
            "la pausa por noticias necesita el calendario: forja datos calendario (o --csv)"
        )
    return tabla


def eventos(m: Mercado, q: dict[str, Any]) -> np.ndarray:
    """Las horas (ns UTC, ordenadas) de los eventos que cuentan para este nodo."""
    t = calendario_de(m)
    imp = t.column("importancia").to_numpy()
    sel = imp >= IMPORTANCIA_MIN[q["importancia"]]
    if q["monedas"] == "del_simbolo":
        monedas = set(cal.monedas_de(m.ficha))
        mon = np.asarray(t.column("moneda").to_pylist(), dtype=object)
        sel &= np.isin(mon, list(monedas))
    ts: np.ndarray = np.sort(t.column("ts").to_numpy()[sel])
    return ts


def ventana(m: Mercado, q: dict[str, Any]) -> np.ndarray:
    """Por barra *j* de la estrategia: si la apertura de *j + 1* cae en la ventana de un evento."""
    tabla = calendario_de(m)
    # Con la identidad del calendario: uno importado después no reutiliza ventanas viejas.
    clave = (f"noticias:{id(tabla)}:{tabla.num_rows}:{q['importancia']}:{q['monedas']}:"
             f"{int(q['minutos_antes'])}:{int(q['minutos_despues'])}")  # fmt: skip
    hecho: np.ndarray | None = m.memo.get(clave)
    if hecho is not None:
        return hecho
    ev = eventos(m, q)
    ts = m.barra.ts
    paso = int(ts[1] - ts[0]) if len(ts) > 1 else 0
    siguiente = np.r_[ts[1:], ts[-1] + paso] if len(ts) else ts
    antes = int(q["minutos_antes"]) * MINUTO_NS
    despues = int(q["minutos_despues"]) * MINUTO_NS
    # t en [ev − antes, ev + después)  ⇔  ev en (t − después, t + antes]
    n = np.searchsorted(ev, siguiente + antes, side="right") - np.searchsorted(
        ev, siguiente - despues, side="right"
    )
    out: np.ndarray = n > 0
    m.memo[clave] = out
    return out


def aviso_cobertura(grafo: Any, desde_ns: int) -> str | None:
    """Si el grafo usa la pausa por noticias y los datos empiezan antes que el calendario: el
    aviso para el informe (backtest, validación). Antes de esa fecha la pausa no actúa."""
    if not any(n.tipo == "guardian.pausa_noticias" for n in grafo.nodos):
        return None
    tabla, _ = cal.activo()
    if tabla is None or tabla.num_rows == 0:
        return None
    inicio = int(tabla.column("ts").to_numpy().min())
    if desde_ns >= inicio:
        return None
    from core.data.formato import ts_a_iso

    return (f"El calendario de noticias empieza el {ts_a_iso(inicio)[:10]} y los datos el "
            f"{ts_a_iso(desde_ns)[:10]}: antes, la pausa por noticias no tiene eventos y no "
            "actúa.")  # fmt: skip
