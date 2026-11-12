"""Evaluadores de los nodos del catálogo de la fase 5 (`core/graph/nodos_catalogo.py`). Solo el
pasado: el valor en t sale de las barras hasta t."""

from typing import Any

import numpy as np

from core.engine.mercado import Mercado
from core.engine.series import (
    Salidas,
    _dias_base,
    _ultima_base,
    desde_validos,
    evaluador,
    ohlc,
)
from core.indicators import catalogo as ind
from core.indicators import estructura as es
from core.indicators import medias, osciladores, volatilidad


def _distancia(s: np.ndarray, tope: int) -> np.ndarray:
    """Barras desde la última vez que `s` fue cierta, sin pasar de `tope`."""
    idx = np.arange(len(s))
    ultima = np.maximum.accumulate(np.where(s, idx, -1))
    d = np.where(ultima >= 0, idx - ultima, tope)
    return np.minimum(d, tope)


@evaluador("matematica.absoluto")
def _absoluto(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    return {"valor": np.abs(e["serie"])}


@evaluador("matematica.min_max")
def _min_max(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    f = np.minimum if p["operacion"] == "min" else np.maximum
    return {"valor": f(e["a"], e["b"])}  # NaN si falta uno: np.minimum lo propaga


@evaluador("matematica.pendiente")
def _pendiente(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    n = int(p["barras"])
    x = np.asarray(e["serie"], np.float64)
    out = np.full(len(x), np.nan)
    if n < len(x):
        out[n:] = (x[n:] - x[:-n]) / n
    return {"valor": out}


@evaluador("logica.dentro_rango")
def _dentro_rango(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    x, bajo, alto = e["serie"], e["bajo"], e["alto"]
    ok = np.isfinite(x) & np.isfinite(bajo) & np.isfinite(alto)
    with np.errstate(invalid="ignore"):
        return {"senal": ok & (bajo <= x) & (x <= alto)}


@evaluador("logica.barras_desde")
def _barras_desde(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    tope = int(p["maximo"])
    return {"valor": _distancia(e["senal"].astype(bool), tope).astype(np.float64)}


@evaluador("logica.retener")
def _retener(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    n = int(p["barras"])
    return {"senal": _distancia(e["senal"].astype(bool), n) < n}


@evaluador("indicador.kama")
def _kama(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    n, r, lenta = int(p["periodo"]), int(p["rapida"]), int(p["lenta"])
    return {"valor": desde_validos(lambda x: ind.kama(x, n, r, lenta), e["serie"])}


@evaluador("indicador.williams_r")
def _williams_r(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, h, lo, c = ohlc(m, p["precio"])
    return {"valor": ind.williams_r(h, lo, c, int(p["periodo"]))}


@evaluador("indicador.mfi")
def _mfi(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, h, lo, c = ohlc(m, p["precio"])
    vol = np.asarray(m.barra.volumen, np.float64)
    return {"valor": ind.mfi(h, lo, c, vol, int(p["periodo"]))}


@evaluador("indicador.momentum")
def _momentum(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    return {"valor": desde_validos(lambda x: ind.momentum(x, int(p["periodo"])), e["serie"])}


@evaluador("indicador.ichimoku")
def _ichimoku(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, h, lo, _c = ohlc(m, p["precio"])
    t, k, a, b = ind.ichimoku(h, lo, int(p["tenkan"]), int(p["kijun"]), int(p["senkou"]))
    return {"tenkan": t, "kijun": k, "nube_a": a, "nube_b": b}


@evaluador("indicador.roc")
def _roc(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    return {"valor": ind.roc(e["serie"], int(p["periodo"]))}


@evaluador("indicador.aroon")
def _aroon(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, h, lo, _c = ohlc(m, p["precio"])
    arriba, abajo = ind.aroon(h, lo, int(p["periodo"]))
    return {"arriba": arriba, "abajo": abajo}


@evaluador("indicador.obv")
def _obv(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, _h, _lo, c = ohlc(m, p["precio"])
    return {"valor": ind.obv_n(c, m.barra.volumen, int(p["barras"]))}


@evaluador("estructura.fractales")
def _fractales(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, h, lo, _c = ohlc(m, p["precio"])
    ev_a, ev_b, nv_a, nv_b = ind.fractales(h, lo, int(p["ventana"]))
    return {"arriba": ev_a, "abajo": ev_b, "nivel_arriba": nv_a, "nivel_abajo": nv_b}


@evaluador("indicador.hma")
def _hma(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    n = int(p["periodo"])
    x = np.asarray(e["serie"], np.float64)
    w1 = desde_validos(lambda v: medias.lwma(v, n // 2), x)
    w2 = desde_validos(lambda v: medias.lwma(v, n), x)
    raiz = int(np.sqrt(n))
    return {"valor": desde_validos(lambda v: medias.lwma(v, raiz), 2.0 * w1 - w2)}


@evaluador("indicador.stoch_rsi")
def _stoch_rsi(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    r = desde_validos(lambda v: osciladores.rsi(v, int(p["rsi"])), e["serie"])
    st = ind.estocastico_de(r, int(p["estocastico"]))
    k = ind.media_ventana(st, int(p["k"]))
    d = ind.media_ventana(k, int(p["d"]))
    return {"k": k, "d": d}


@evaluador("indicador.keltner")
def _keltner(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, h, lo, c = ohlc(m, p["precio"])
    media = medias.ema(c, int(p["periodo"]))
    a = volatilidad.atr(h, lo, c, int(p["periodo_atr"]))
    mult = float(p["multiplo"])
    return {"superior": media + mult * a, "media": media, "inferior": media - mult * a}


@evaluador("indicador.donchian")
def _donchian(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, h, lo, _c = ohlc(m, p["precio"])
    alto, bajo = ind.donchian(h, lo, int(p["periodo"]))
    return {"superior": alto, "media": (alto + bajo) / 2.0, "inferior": bajo}


@evaluador("indicador.percentil_atr")
def _percentil_atr(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, h, lo, c = ohlc(m, p["precio"])
    a = volatilidad.atr(h, lo, c, int(p["periodo_atr"]))
    return {"valor": ind.percentil(a, int(p["ventana"]))}


@evaluador("indicador.vwap_sesion")
def _vwap_sesion(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, h, lo, c = ohlc(m, p["precio"])
    dia = m.base.dia[_ultima_base(m)]
    vol = np.asarray(m.barra.volumen, np.float64)
    return {"valor": ind.vwap_dia((h + lo + c) / 3.0, vol, dia)}


@evaluador("nivel.pivotes")
def _pivotes(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    num, inicio, dh, dl = _dias_base(m, p["precio"])
    b = m.base
    cb = b.mc() if p["precio"] == "medio" else b.c
    fin = np.r_[inicio[1:], len(cb)]
    dc = cb[fin - 1]
    k = num[_ultima_base(m)]
    ok = k >= 1
    previo = np.maximum(k - 1, 0)
    alto = np.where(ok, dh[previo], np.nan)
    bajo = np.where(ok, dl[previo], np.nan)
    cierre = np.where(ok, dc[previo], np.nan)
    return ind.pivotes(alto, bajo, cierre, str(p["tipo"]))


@evaluador("indicador.heikin_ashi")
def _heikin_ashi(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    o, h, lo, c = ohlc(m, p["precio"])
    ha_o, ha_h, ha_l, ha_c = ind.heikin_ashi(o, h, lo, c, ind.HA_MEMORIA)
    return {"apertura": ha_o, "maximo": ha_h, "minimo": ha_l, "cierre": ha_c}


def _sw(p: dict[str, Any]) -> tuple[int, int, int]:
    return int(p["izquierda"]), int(p["derecha"]), int(p["ventana"])


@evaluador("estructura.swings")
def _swings(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, h, lo, _c = ohlc(m, p["precio"])
    ea, eb, na, nb, tend = es.swings(h, lo, *_sw(p))
    return {"alto": ea, "bajo": eb, "nivel_alto": na, "nivel_bajo": nb, "tendencia": tend}


@evaluador("estructura.rupturas")
def _rupturas(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, h, lo, c = ohlc(m, p["precio"])
    ba, bb, ca, cb = es.rupturas(h, lo, c, *_sw(p))
    return {"bos_alcista": ba, "bos_bajista": bb, "choch_alcista": ca, "choch_bajista": cb}


@evaluador("estructura.fvg")
def _fvg(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, h, lo, _c = ohlc(m, p["precio"])
    ea, eb, a_s, a_i, b_s, b_i = es.fvg(h, lo, int(p["ventana"]))
    return {
        "alcista": ea,
        "bajista": eb,
        "alcista_superior": a_s,
        "alcista_inferior": a_i,
        "bajista_superior": b_s,
        "bajista_inferior": b_i,
    }


@evaluador("estructura.order_blocks")
def _order_blocks(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    o, h, lo, c = ohlc(m, p["precio"])
    a_s, a_i, a_e, b_s, b_i, b_e = es.order_blocks(o, h, lo, c, *_sw(p))
    return {
        "alcista_superior": a_s,
        "alcista_inferior": a_i,
        "alcista_estado": a_e,
        "bajista_superior": b_s,
        "bajista_inferior": b_i,
        "bajista_estado": b_e,
    }


@evaluador("estructura.liquidez")
def _liquidez(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, h, lo, c = ohlc(m, p["precio"])
    za, zb, ba, bb = es.liquidez(h, lo, c, *_sw(p), float(p["tolerancia_pct"]))
    return {"nivel_alto": za, "nivel_bajo": zb, "barrida_alta": ba, "barrida_baja": bb}


@evaluador("indicador.wavetrend")
def _wavetrend(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, h, lo, c = ohlc(m, p["precio"])
    canal, media = int(p["canal"]), int(p["media"])
    wt1, wt2 = ind.wavetrend(h, lo, c, canal, media, ind.ventana_wavetrend(canal, media))
    return {"wt1": wt1, "wt2": wt2}


@evaluador("indicador.tdi")
def _tdi(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    r = desde_validos(lambda v: osciladores.rsi(v, int(p["rsi"])), e["serie"])
    base = ind.media_ventana(r, int(p["base"]))
    banda = float(p["desviaciones"]) * ind.desviacion_ventana(r, int(p["base"]))
    return {
        "linea": ind.media_ventana(r, int(p["linea"])),
        "senal": ind.media_ventana(r, int(p["senal"])),
        "base": base,
        "superior": base + banda,
        "inferior": base - banda,
    }


@evaluador("indicador.ttm_squeeze")
def _ttm_squeeze(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, h, lo, c = ohlc(m, p["precio"])
    n = int(p["periodo"])
    a = volatilidad.atr(h, lo, c, n)
    sq, mom = ind.ttm_squeeze(h, lo, c, a, n, float(p["desviaciones"]), float(p["multiplo"]))
    return {"squeeze": sq, "momento": mom}


def _ia(tipo: str):  # type: ignore[no-untyped-def]
    def evaluar(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
        from core import ia

        x = np.column_stack(
            [np.asarray(e[k], np.float64) for k in ("x1", "x2", "x3", "x4") if k in e]
        )
        c = m.barra.c
        if "modelo" in p:
            prob = ia.mezclar(
                ia.predecir(p["modelo"], x),
                ia.dentro_de_muestra(m.barra.ts, p),
                lambda k: ia.walk_forward(tipo, x[:k], c[:k], p),
            )
        else:
            prob = ia.walk_forward(tipo, x, c, p)
        senal = np.nan_to_num(prob, nan=0.0) > float(p["umbral"])
        return {"senal": senal, "probabilidad": prob}

    return evaluar


EVALUADORES_IA = {t: _ia(t) for t in ("ia.perceptron", "ia.bosque")}
for _t, _f in EVALUADORES_IA.items():
    evaluador(_t)(_f)


@evaluador("ia.enjambre")
def _enjambre(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    """El enjambre (ADR-0045): los votos de subida de sus modelos y la probabilidad media."""
    from core import ia

    x = np.column_stack([np.asarray(e[k], np.float64) for k in ("x1", "x2", "x3", "x4") if k in e])
    c = m.barra.c

    def votos_wf(k: int) -> np.ndarray:
        return ia.walk_forward_modelos(
            "ia.enjambre", x[:k], c[:k], p, lambda md, xs: ia.votos_enjambre(md, xs)[0]
        )

    if "modelo" in p:
        dentro = ia.dentro_de_muestra(m.barra.ts, p)
        votos, prob = ia.votos_enjambre(p["modelo"], x)
        votos = ia.mezclar(votos, dentro, votos_wf)
        prob = ia.mezclar(prob, dentro, lambda k: ia.walk_forward("ia.enjambre", x[:k], c[:k], p))
    else:
        votos = votos_wf(len(c))
        prob = ia.walk_forward("ia.enjambre", x, c, p)
    senal = np.nan_to_num(votos, nan=0.0) >= float(p["votos"])
    return {"senal": senal, "votos": votos, "probabilidad": prob}


@evaluador("ia.lstm")
def _lstm(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    """El LSTM (ADR-0047): la probabilidad de subida con las últimas «secuencia» barras."""
    from core import ia
    from core.ia import lstm

    x = np.column_stack([np.asarray(e[k], np.float64) for k in ("x1", "x2", "x3", "x4") if k in e])
    c = m.barra.c
    if "modelo" in p:
        prob = ia.mezclar(
            lstm.predecir(p["modelo"], x),
            ia.dentro_de_muestra(m.barra.ts, p),
            lambda k: lstm.walk_forward(x[:k], c[:k], p),
        )
    else:
        prob = lstm.walk_forward(x, c, p)
    return {"senal": np.nan_to_num(prob, nan=0.0) > float(p["umbral"]), "probabilidad": prob}


@evaluador("ia.qlearning")
def _qlearning(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    """El agente de Q-learning (ADR-0046): su posición con memoria finita y sus señales."""
    from core import ia
    from core.ia import qlearning

    x = np.column_stack([np.asarray(e[k], np.float64) for k in ("x1", "x2", "x3") if k in e])
    c = m.barra.c
    if "modelo" in p:
        pos = ia.mezclar(
            qlearning.politica(p["modelo"], x, int(p["memoria"])),
            ia.dentro_de_muestra(m.barra.ts, p),
            lambda k: qlearning.walk_forward(x[:k], c[:k], p),
        )
    else:
        pos = qlearning.walk_forward(x, c, p)
    return qlearning.salidas(pos)


@evaluador("ia.puerta_confianza")
def _puerta_confianza(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    """Deja pasar la señal solo con la confianza del modelo: la probabilidad de subida para un
    largo, y la de bajada (1 − p) para un corto (ADR-0045)."""
    prob = np.asarray(e["probabilidad"], np.float64)
    conf = prob if p["lado"] == "largo" else 1.0 - prob
    ok = np.nan_to_num(conf, nan=0.0) >= float(p["umbral"])
    return {"senal": np.asarray(e["senal"], bool) & ok}


@evaluador("ia.pattern_scalp")
def _pattern_scalp(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    """Pattern Scalp (plan de la fase 8, §4): vecinos por Pearson solo con desenlace conocido,
    bayes y Markov (`core/indicators/patrones.py`). En caché por mercado: es caro."""
    import json

    from core.indicators.patrones import pattern_scalp

    x = np.asarray(e["serie"], np.float64)
    claves = ("patron", "vecinos", "horizonte", "memoria", "peso_markov")
    clave = "pattern:" + json.dumps([float(p[k]) for k in claves] + [hash(x.tobytes())])
    if clave not in m.memo:
        prob, sim, _ = pattern_scalp(x, int(p["patron"]), int(p["vecinos"]), int(p["horizonte"]),
                                     int(p["memoria"]), float(p["peso_markov"]))  # fmt: skip
        m.memo[clave] = (prob, sim)
    prob, sim = m.memo[clave]
    u = float(p["umbral"])
    limpio = np.nan_to_num(prob, nan=0.5)
    return {"probabilidad": prob, "similitud": sim, "senal_largo": limpio >= u,
            "senal_corto": limpio <= 1.0 - u}  # fmt: skip


@evaluador("ia.smart_router")
def _smart_router(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    """La señal de la sub-estrategia del régimen de cada barra (ADR-0045): el clasificador de 7
    estados, el mismo de filtro.regimen. Sin entrada para ese estado, o en el calentamiento,
    nada."""
    from core.engine.motor import regimen_de_barras
    from core.regime.clasificador import ESTADOS

    estado = regimen_de_barras(m)
    senal = np.zeros(m.barra.n, bool)
    for k, nombre in enumerate(ESTADOS):
        s = e.get(f"s_{nombre}")
        if s is not None:
            senal |= (estado == k) & np.asarray(s, bool)
    return {"senal": senal, "estado": np.where(estado >= 0, estado, np.nan).astype(np.float64)}
