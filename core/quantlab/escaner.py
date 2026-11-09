"""Escáner (§10, ADR-0019): las 8 familias de estrategia sobre las últimas barras de un activo, para
ver qué tipo de estrategia le va ahora y cuál conviene evitar.

Familias: tendencia, reversión, momentum, ruptura de volatilidad, sesgo de sesión, divergencia,
rango y confirmación fractal. Cada una es un grafo fijo y sencillo, con costes, que corre en el
motor sobre las últimas N barras anteriores al corte del holdout. Se miden 14 métricas y se marca
«best» (la mejor con ventaja) y «avoid» (las que pierden con claridad). Avisa si el régimen de la
última barra no es el que dominó la ventana: lo que fue bien puede dejar de ir.

Es investigación: cada familia escaneada cuenta en el registro.
"""

from typing import Any

from core.graph.esquema import Grafo
from core.graph.migrar import cargar

FAMILIAS = (
    "tendencia",
    "reversion",
    "momentum",
    "ruptura_volatilidad",
    "sesgo_sesion",
    "divergencia",
    "rango",
    "confirmacion_fractal",
)
NOMBRE = {
    "tendencia": "Tendencia (cruce EMA 20/50)",
    "reversion": "Reversión (RSI 30/70)",
    "momentum": "Momentum (ROC 10 cruza 0)",
    "ruptura_volatilidad": "Ruptura de volatilidad (fin del TTM Squeeze)",
    "sesgo_sesion": "Sesgo de sesión (apertura de Londres)",
    "divergencia": "Divergencia (WaveTrend en extremos)",
    "rango": "Rango (Bollinger en rango tranquilo)",
    "confirmacion_fractal": "Confirmación fractal (ruptura del último fractal)",
}
METRICAS = (
    ("beneficio_neto", "rentabilidad"),
    ("retorno_total_pct", "rentabilidad"),
    ("max_dd_pct", "riesgo"),
    ("ulcer_index", "riesgo"),
    ("sharpe", "ratios"),
    ("sortino", "ratios"),
    ("calmar", "ratios"),
    ("profit_factor", "ratios"),
    ("numero", "operaciones"),
    ("acierto_pct", "operaciones"),
    ("ratio_ganancia_perdida", "operaciones"),
    ("expectativa_r", "operaciones"),
    ("racha_perdedora_max", "operaciones"),
    ("exposicion_pct", "operaciones"),
)
MIN_OPERACIONES = 10


def _v(x: float | int | str) -> dict[str, Any]:
    return {"valor": x}


def _orden(lado: str, senal: str, salidas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    oid = f"orden_{lado}"
    nodos = [
        {
            "id": oid,
            "tipo": "orden.mercado",
            "entradas": {"senal": senal},
            "params": {"direccion": _v(lado)},
        },
        {
            "id": f"riesgo_{lado}",
            "tipo": "riesgo.porcentaje",
            "entradas": {"orden": oid},
            "params": {"riesgo_pct": _v(1.0)},
        },
    ]
    for s in salidas:
        nodos.append({**s, "id": f"{s['id']}_{lado}", "entradas": {"orden": oid}})
    return nodos


def _salidas(objetivo_r: float = 2.0, stop_atr: float = 2.0) -> list[dict[str, Any]]:
    return [
        {
            "id": "stop",
            "tipo": "salida.stop_atr",
            "params": {"multiplo": _v(stop_atr), "periodo_atr": _v(14)},
        },
        {"id": "objetivo", "tipo": "salida.objetivo_r", "params": {"multiplo": _v(objetivo_r)}},
    ]


def _cmp(id_: str, a: str, op: str, b: str) -> dict[str, Any]:
    return {
        "id": id_,
        "tipo": "logica.comparar",
        "entradas": {"a": a, "b": b},
        "params": {"operador": _v(op)},
    }


def _cte(id_: str, valor: float) -> dict[str, Any]:
    return {"id": id_, "tipo": "matematica.constante", "params": {"valor": _v(valor)}}


def grafo_familia(familia: str, timeframe: str = "H1") -> Grafo:
    """El grafo de una familia del escáner, con los dos lados."""
    close = "precio.close"
    if familia == "tendencia":
        nodos = [
            {
                "id": "r",
                "tipo": "indicador.ema",
                "entradas": {"serie": close},
                "params": {"periodo": _v(20)},
            },
            {
                "id": "l",
                "tipo": "indicador.ema",
                "entradas": {"serie": close},
                "params": {"periodo": _v(50)},
            },
            {"id": "al", "tipo": "logica.cruza_arriba", "entradas": {"a": "r", "b": "l"}},
            {"id": "ba", "tipo": "logica.cruza_abajo", "entradas": {"a": "r", "b": "l"}},
        ]
    elif familia == "reversion":
        nodos = [
            {
                "id": "rsi",
                "tipo": "indicador.rsi",
                "entradas": {"serie": close},
                "params": {"periodo": _v(14)},
            },
            _cte("t30", 30.0),
            _cte("t70", 70.0),
            {"id": "al", "tipo": "logica.cruza_arriba", "entradas": {"a": "rsi", "b": "t30"}},
            {"id": "ba", "tipo": "logica.cruza_abajo", "entradas": {"a": "rsi", "b": "t70"}},
        ]
    elif familia == "momentum":
        nodos = [
            {
                "id": "roc",
                "tipo": "indicador.roc",
                "entradas": {"serie": close},
                "params": {"periodo": _v(10)},
            },
            _cte("cero", 0.0),
            {"id": "al", "tipo": "logica.cruza_arriba", "entradas": {"a": "roc", "b": "cero"}},
            {"id": "ba", "tipo": "logica.cruza_abajo", "entradas": {"a": "roc", "b": "cero"}},
        ]
    elif familia == "ruptura_volatilidad":
        nodos = [
            {"id": "ttm", "tipo": "indicador.ttm_squeeze", "params": {"periodo": _v(20)}},
            {
                "id": "suelta",
                "tipo": "logica.retener",
                "entradas": {"senal": "ttm.squeeze"},
                "params": {"barras": _v(2)},
            },
            {"id": "sin", "tipo": "logica.no", "entradas": {"a": "ttm.squeeze"}},
            {"id": "fin", "tipo": "logica.y", "entradas": {"a": "sin", "b": "suelta"}},
            _cte("cero", 0.0),
            _cmp("mal", "ttm.momento", ">", "cero"),
            _cmp("mba", "ttm.momento", "<", "cero"),
            {"id": "al", "tipo": "logica.y", "entradas": {"a": "fin", "b": "mal"}},
            {"id": "ba", "tipo": "logica.y", "entradas": {"a": "fin", "b": "mba"}},
        ]
    elif familia == "sesgo_sesion":
        nodos = [
            {
                "id": "hora",
                "tipo": "filtro.horario",
                "params": {"desde_hora": _v(8), "hasta_hora": _v(9)},
            },
            {
                "id": "ema",
                "tipo": "indicador.ema",
                "entradas": {"serie": close},
                "params": {"periodo": _v(50)},
            },
            _cmp("sobre", close, ">", "ema"),
            _cmp("bajo", close, "<", "ema"),
            {"id": "al", "tipo": "logica.y", "entradas": {"a": "hora", "b": "sobre"}},
            {"id": "ba", "tipo": "logica.y", "entradas": {"a": "hora", "b": "bajo"}},
        ]
    elif familia == "divergencia":
        nodos = [
            {
                "id": "wt",
                "tipo": "indicador.wavetrend",
                "params": {"canal": _v(10), "media": _v(21)},
            },
            _cte("menos", -53.0),
            _cte("mas", 53.0),
            {"id": "xa", "tipo": "logica.cruza_arriba", "entradas": {"a": "wt.wt1", "b": "wt.wt2"}},
            {"id": "xb", "tipo": "logica.cruza_abajo", "entradas": {"a": "wt.wt1", "b": "wt.wt2"}},
            _cmp("bajo", "wt.wt2", "<", "menos"),
            _cmp("alto", "wt.wt2", ">", "mas"),
            {"id": "al", "tipo": "logica.y", "entradas": {"a": "xa", "b": "bajo"}},
            {"id": "ba", "tipo": "logica.y", "entradas": {"a": "xb", "b": "alto"}},
        ]
    elif familia == "rango":
        excluir = {
            e: _v("excluir")
            for e in ("tendencia_alcista", "tendencia_bajista", "choque", "rango_volatil")
        }
        nodos = [
            {"id": "reg", "tipo": "filtro.regimen", "params": excluir},
            {
                "id": "bb",
                "tipo": "indicador.bollinger",
                "entradas": {"serie": close},
                "params": {"periodo": _v(20)},
            },
            {
                "id": "xa",
                "tipo": "logica.cruza_arriba",
                "entradas": {"a": close, "b": "bb.inferior"},
            },
            {
                "id": "xb",
                "tipo": "logica.cruza_abajo",
                "entradas": {"a": close, "b": "bb.superior"},
            },
            {"id": "al", "tipo": "logica.y", "entradas": {"a": "xa", "b": "reg.senal"}},
            {"id": "ba", "tipo": "logica.y", "entradas": {"a": "xb", "b": "reg.senal"}},
        ]
    elif familia == "confirmacion_fractal":
        nodos = [
            {"id": "fr", "tipo": "estructura.fractales", "params": {"ventana": _v(50)}},
            {
                "id": "al",
                "tipo": "logica.cruza_arriba",
                "entradas": {"a": close, "b": "fr.nivel_arriba"},
            },
            {
                "id": "ba",
                "tipo": "logica.cruza_abajo",
                "entradas": {"a": close, "b": "fr.nivel_abajo"},
            },
        ]
    else:
        raise ValueError(f"familia desconocida: {familia}")
    objetivo = 1.5 if familia in ("reversion", "rango") else 2.0
    nodos += _orden("largo", "al", _salidas(objetivo)) + _orden("corto", "ba", _salidas(objetivo))
    return cargar(
        {
            "schema_version": "1.1",
            "id": f"escaner-{familia}",
            "nombre": NOMBRE[familia],
            "timeframe": timeframe,
            "nodos": nodos,
        }
    )


def metricas_14(m: dict[str, Any]) -> dict[str, Any]:
    return {k: m.get(grupo, {}).get(k) for k, grupo in METRICAS}


def clasificar(filas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """«best»: la de mejor Sharpe con profit factor > 1 y operaciones suficientes. «avoid»: las de
    profit factor < 0,8 o Sharpe negativo con operaciones suficientes."""
    candidatas = [
        f
        for f in filas
        if (f["metricas"]["numero"] or 0) >= MIN_OPERACIONES
        and (f["metricas"]["profit_factor"] or 0) > 1
    ]
    mejor = max(candidatas, key=lambda f: f["metricas"]["sharpe"] or -1e9, default=None)
    for f in filas:
        mt = f["metricas"]
        suficientes = (mt["numero"] or 0) >= MIN_OPERACIONES
        f["marca"] = (
            "best"
            if f is mejor
            else "avoid"
            if suficientes and ((mt["profit_factor"] or 0) < 0.8 or (mt["sharpe"] or 0) < 0)
            else ""
        )
    return filas
