"""Evaluación de los nodos de series: cada nodo es una función pura de arrays sobre las
barras de la estrategia. Ninguna usa datos posteriores a la barra que calcula (las pruebas
de `tests/lookahead/` lo comprueban cortando los datos)."""

from collections.abc import Callable
from typing import Any

import numpy as np

from core.data.remuestreo import TF_NS, remuestrear
from core.data.tiempo import DIA_NS, DIAS_SEMANA, Calendario
from core.engine.mercado import ErrorMercado, Mercado
from core.indicators import medias, osciladores, tendencia, volatilidad

Salidas = dict[str, np.ndarray]
Evaluador = Callable[[Mercado, dict[str, np.ndarray], dict[str, Any]], Salidas]
EVALUADORES: dict[str, Evaluador] = {}


def evaluador(tipo: str) -> Callable[[Evaluador], Evaluador]:
    def registrar(f: Evaluador) -> Evaluador:
        EVALUADORES[tipo] = f
        return f

    return registrar


def _tramos_validos(x: np.ndarray) -> list[tuple[int, int]]:
    """Los tramos seguidos de valores finitos de x."""
    bien = np.isfinite(x)
    cambios = np.flatnonzero(np.diff(np.r_[False, bien, False].astype(np.int8)))
    return [(int(a), int(b)) for a, b in zip(cambios[::2], cambios[1::2], strict=True)]


def desde_validos(f: Callable[[np.ndarray], np.ndarray], x: np.ndarray) -> np.ndarray:
    """Aplica f a cada tramo de valores finitos de x. Por delante, como el `begin` de MT5: una
    EMA de un RSI no arrastra los NaN del calentamiento del RSI. En medio (una división entre 0
    en una barra plana), el indicador vuelve a calentar: un NaN no lo apaga para siempre."""
    out = np.full(len(x), np.nan)
    for a, b in _tramos_validos(x):
        out[a:b] = f(x[a:b])
    return out


def ohlc(m: Mercado, precio: str) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    b = m.barra
    if precio == "medio":
        return b.mo(), b.mh(), b.ml(), b.mc()
    return b.o, b.h, b.lo, b.c


def _ohlc_base(m: Mercado, precio: str) -> tuple[np.ndarray, np.ndarray]:
    b = m.base
    return (b.mh(), b.ml()) if precio == "medio" else (b.h, b.lo)


def _salidas_precio(o: np.ndarray, h: np.ndarray, lo: np.ndarray, c: np.ndarray) -> Salidas:
    return {
        "close": c,
        "open": o,
        "high": h,
        "low": lo,
        "tipico": (h + lo + c) / 3,
        "mediano": (h + lo) / 2,
    }


# --- fuentes ---------------------------------------------------------------------------


@evaluador("fuente.precio")
def _precio(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    return _salidas_precio(*ohlc(m, "bid"))


@evaluador("fuente.precio_medio")
def _precio_medio(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    return _salidas_precio(*ohlc(m, "medio"))


@evaluador("fuente.tiempo")
def _tiempo(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    b = m.barra
    return {"hora": (b.hora_broker // 60).astype(np.float64), "dia_semana": b.dia_semana * 1.0}


@evaluador("fuente.mercado")
def _mercado(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    b = m.barra
    return {"spread": (b.ac - b.c) / m.ficha.punto, "volumen_ticks": b.volumen}


@evaluador("datos.otro_timeframe")
def _otro_tf(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    tf = p["timeframe"]
    if TF_NS[tf] < TF_NS[m.tf]:
        raise ErrorMercado(f"datos.otro_timeframe: {tf} es menor que el de la estrategia ({m.tf})")
    sup = remuestrear(m.agregado.base, m.tf_base, tf, m.calendario)
    t = sup.tabla
    if p["precio"] == "medio":
        cols = {
            k: (t.column(k).to_numpy() + t.column(f"ask_{k}").to_numpy(zero_copy_only=False)) / 2
            for k in ("open", "high", "low", "close")
        }
    else:
        cols = {k: t.column(k).to_numpy() for k in ("open", "high", "low", "close")}
    # Una barra superior está cerrada al final de la barra j si su tramo del reloj del bróker
    # ya terminó: por calendario, no por datos (con los datos cortados, la última barra
    # superior está a medio formar y no debe usarse).
    paso = TF_NS[tf]
    clave_sup = np.floor_divide(m.calendario.broker(t.column("ts").to_numpy()), paso)
    clave_fin = np.floor_divide(m.calendario.broker(m.barra.ts + m.paso_ns), paso)
    k = np.searchsorted(clave_sup, clave_fin, side="left") - 1
    ok = k >= 0
    return {nombre: np.where(ok, v[np.maximum(k, 0)], np.nan) for nombre, v in cols.items()}


# --- indicadores ----------------------------------------------------------------------


def _media(f: Callable[[np.ndarray, int], np.ndarray]) -> Evaluador:
    def evaluar(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
        return {"valor": desde_validos(lambda x: f(x, int(p["periodo"])), e["serie"])}

    return evaluar


for _tipo, _f in (
    ("indicador.sma", medias.sma),
    ("indicador.ema", medias.ema),
    ("indicador.smma", medias.smma),
    ("indicador.lwma", medias.lwma),
    ("indicador.dema", medias.dema),
    ("indicador.tema", medias.tema),
    ("indicador.rsi", osciladores.rsi),
    ("indicador.desviacion", volatilidad.desviacion),
):
    EVALUADORES[_tipo] = _media(_f)


def desde_validos_varias(
    f: Callable[[np.ndarray], tuple[np.ndarray, ...]], x: np.ndarray
) -> tuple[np.ndarray, ...]:
    """Como `desde_validos`, para un indicador con varias salidas."""
    salida = tuple(np.full(len(x), np.nan) for _ in f(np.full(1, np.nan)))
    for a, b in _tramos_validos(x):
        for v, parte in zip(salida, f(x[a:b]), strict=True):
            v[a:b] = parte
    return salida


@evaluador("indicador.macd")
def _macd(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    rapida, lenta, senal = int(p["rapida"]), int(p["lenta"]), int(p["senal"])
    partes = desde_validos_varias(lambda v: osciladores.macd(v, rapida, lenta, senal), e["serie"])
    return dict(zip(("linea", "senal", "histograma"), partes, strict=True))


@evaluador("indicador.bollinger")
def _bollinger(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    periodo, k = int(p["periodo"]), float(p["desviaciones"])
    partes = desde_validos_varias(lambda v: volatilidad.bollinger(v, periodo, k), e["serie"])
    return dict(zip(("superior", "media", "inferior"), partes, strict=True))


@evaluador("indicador.estocastico")
def _estocastico(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, h, lo, c = ohlc(m, p["precio"])
    k, d = osciladores.estocastico(h, lo, c, int(p["k"]), int(p["d"]), int(p["lento"]))
    return {"k": k, "d": d}


@evaluador("indicador.cci")
def _cci(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, h, lo, c = ohlc(m, p["precio"])
    return {"valor": osciladores.cci(h, lo, c, int(p["periodo"]))}


@evaluador("indicador.atr")
def _atr(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, h, lo, c = ohlc(m, p["precio"])
    return {"valor": volatilidad.atr(h, lo, c, int(p["periodo"]))}


@evaluador("indicador.adx")
def _adx(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, h, lo, c = ohlc(m, p["precio"])
    pdi, ndi, a = tendencia.adx(h, lo, c, int(p["periodo"]))
    return {"adx": a, "mas_di": pdi, "menos_di": ndi}


@evaluador("indicador.sar")
def _sar(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, h, lo, _c = ohlc(m, p["precio"])
    return {"valor": tendencia.sar(h, lo, float(p["paso"]), float(p["maximo"]))}


@evaluador("indicador.supertrend")
def _supertrend(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    _, h, lo, c = ohlc(m, p["precio"])
    linea, alcista = tendencia.supertrend(h, lo, c, int(p["periodo"]), float(p["multiplicador"]))
    return {"linea": linea, "alcista": alcista}


# --- niveles ----------------------------------------------------------------------------


def _dias_base(m: Mercado, precio: str) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Por día del bróker con datos: índice del día de cada barra base, y máximo y mínimo."""
    h, lo = _ohlc_base(m, precio)
    dia = m.base.dia
    inicio = np.flatnonzero(np.r_[True, dia[1:] != dia[:-1]])
    num = np.cumsum(np.r_[True, dia[1:] != dia[:-1]]) - 1
    return num, inicio, np.maximum.reduceat(h, inicio), np.minimum.reduceat(lo, inicio)


def _ultima_base(m: Mercado) -> np.ndarray:
    """Índice de la última barra base dentro de cada barra de la estrategia."""
    ultima: np.ndarray = m.i1 - 1
    return ultima


@evaluador("nivel.dia")
def _nivel_dia(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    num, inicio, dh, dl = _dias_base(m, p["precio"])
    u = _ultima_base(m)
    k = num[u]
    if p["cual"] == "anterior":
        ok = k >= 1
        alto = np.where(ok, dh[np.maximum(k - 1, 0)], np.nan)
        bajo = np.where(ok, dl[np.maximum(k - 1, 0)], np.nan)
    else:
        h, lo = _ohlc_base(m, p["precio"])
        # Máximo y mínimo acumulados dentro de cada día, hasta cada barra base.
        acum_h = np.empty_like(h)
        acum_l = np.empty_like(lo)
        fin = np.r_[inicio[1:], len(h)]
        for a, b in zip(inicio, fin, strict=True):
            acum_h[a:b] = np.maximum.accumulate(h[a:b])
            acum_l[a:b] = np.minimum.accumulate(lo[a:b])
        alto, bajo = acum_h[u], acum_l[u]
    return {"maximo": alto, "minimo": bajo, "rango": alto - bajo, "medio": (alto + bajo) / 2.0}


@evaluador("nivel.rango_sesion")
def _rango_sesion(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    """Las barras de la estrategia que abren en [desde, hasta) de su día del bróker; el valor de
    una barra existe si cierra en o después de «hasta» en ese mismo día (la franja ya cerró)."""
    _, h, lo, _ = ohlc(m, p["precio"])
    local = m.calendario.broker(m.barra.ts)
    abre = (local % DIA_NS) // (60 * 10**9)
    cierra = abre + m.paso_ns // (60 * 10**9)
    desde = int(p["desde_hora"]) * 60 + int(p["desde_minuto"])
    hasta = int(p["hasta_hora"]) * 60 + int(p["hasta_minuto"])
    n = len(h)
    alto = np.full(n, np.nan)
    bajo = np.full(n, np.nan)
    if desde >= hasta or n == 0:
        return {"maximo": alto, "minimo": bajo, "rango": alto - bajo}
    dentro = (abre >= desde) & (abre < hasta)
    dia = m.barra.dia
    inicio = np.flatnonzero(np.r_[True, dia[1:] != dia[:-1]])
    fin = np.r_[inicio[1:], n]
    hm = np.where(dentro, h, -np.inf)
    lm = np.where(dentro, lo, np.inf)
    for a, b in zip(inicio, fin, strict=True):
        alto[a:b] = np.maximum.accumulate(hm[a:b])
        bajo[a:b] = np.minimum.accumulate(lm[a:b])
    listo = (cierra >= hasta) & np.isfinite(alto) & np.isfinite(bajo)
    alto = np.where(listo, alto, np.nan)
    bajo = np.where(listo, bajo, np.nan)
    return {"maximo": alto, "minimo": bajo, "rango": alto - bajo}


@evaluador("nivel.rango_dias")
def _rango_dias(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    hoy = _nivel_dia(m, e, {"cual": "en_curso", "precio": p["precio"]})["rango"]
    num, _inicio, dh, dl = _dias_base(m, p["precio"])
    rango = dh - dl
    n = int(p["dias"])
    # media[k] = media de los rangos de los n días anteriores al día k.
    acum = np.cumsum(np.r_[0.0, rango])
    media_dia = np.full(len(rango), np.nan)
    if len(rango) > n:
        idx = np.arange(n, len(rango))
        media_dia[idx] = (acum[idx] - acum[idx - n]) / n
    return {"rango_hoy": hoy, "media": media_dia[num[_ultima_base(m)]]}


def _extremo_n(f: Callable[..., np.ndarray], fuente: int) -> Evaluador:
    def evaluar(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
        x = ohlc(m, p["precio"])[fuente]
        n = int(p["barras"])
        incluir = p["incluir_actual"] == "si"
        out = np.full(len(x), np.nan)
        if n <= len(x):
            extremos = f(np.lib.stride_tricks.sliding_window_view(x, n), axis=1)
            if incluir:
                out[n - 1 :] = extremos
            else:
                out[n:] = extremos[:-1]
        return {"valor": out}

    return evaluar


EVALUADORES["nivel.maximo_n"] = _extremo_n(np.max, 1)
EVALUADORES["nivel.minimo_n"] = _extremo_n(np.min, 2)


# --- lógica y matemática ----------------------------------------------------------------


def _cruce(m: Mercado, e: dict[str, np.ndarray], arriba: bool) -> Salidas:
    a, b = e["a"], e["b"]
    d = a - b if arriba else b - a
    ev = np.zeros(len(a), bool)
    ev[1:] = (d[:-1] <= 0) & (d[1:] > 0)
    return {"evento": ev}


EVALUADORES["logica.cruza_arriba"] = lambda m, e, p: _cruce(m, e, True)
EVALUADORES["logica.cruza_abajo"] = lambda m, e, p: _cruce(m, e, False)

_OPERADORES: dict[str, Callable[[np.ndarray, np.ndarray], np.ndarray]] = {
    ">": np.greater,
    "<": np.less,
    ">=": np.greater_equal,
    "<=": np.less_equal,
    "==": np.equal,
    "!=": np.not_equal,
}


@evaluador("logica.comparar")
def _comparar(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    a, b = e["a"], e["b"]
    ok = np.isfinite(a) & np.isfinite(b)
    with np.errstate(invalid="ignore"):
        return {"senal": ok & _OPERADORES[p["operador"]](a, b)}


EVALUADORES["logica.y"] = lambda m, e, p: {"senal": e["a"].astype(bool) & e["b"].astype(bool)}
EVALUADORES["logica.o"] = lambda m, e, p: {"senal": e["a"].astype(bool) | e["b"].astype(bool)}
EVALUADORES["logica.no"] = lambda m, e, p: {"senal": ~e["a"].astype(bool)}


@evaluador("logica.hace_n")
def _hace_n(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    n = int(p["barras"])
    x = e["serie"]
    out = np.full(len(x), np.nan)
    out[n:] = x[:-n] if n < len(x) else out[n:]
    return {"valor": out}


def _dia_barra(m: Mercado) -> np.ndarray:
    """Día del bróker de cada barra de la estrategia (el de su última barra base)."""
    dia: np.ndarray = m.base.dia[_ultima_base(m)]
    return dia


@evaluador("logica.primera_vez_dia")
def _primera_vez_dia(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    s = e["senal"].astype(bool)
    dia = _dia_barra(m)
    ev = np.zeros(len(s), bool)
    visto = -1
    for j in range(len(s)):
        if s[j] and dia[j] != visto:
            ev[j] = True
            visto = dia[j]
    return {"evento": ev}


@evaluador("logica.primera_barra_dia")
def _primera_barra(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    dia = _dia_barra(m)
    return {"evento": np.r_[True, dia[1:] != dia[:-1]]}


@evaluador("logica.ultima_barra_dia")
def _ultima_barra(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    """Por calendario, no por datos: la barra cierra el día si su fin cae en otro día."""
    ts = m.barra.ts
    fin = m.calendario.dia(ts + m.paso_ns)
    return {"evento": fin != m.calendario.dia(ts)}


_RELOJES = {"nueva_york": "America/New_York", "londres": "Europe/London", "madrid": "Europe/Madrid"}


@evaluador("filtro.horario")
def _horario(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    ts = m.barra.ts
    reloj = p["reloj"]
    if reloj == "broker":
        local = m.calendario.broker(ts)
    elif reloj == "utc":
        local = ts
    else:
        local = Calendario(_RELOJES[reloj], "00:00").local(ts)
    minuto = (local % DIA_NS) // (60 * 10**9)
    desde = int(p["desde_hora"]) * 60 + int(p["desde_minuto"])
    hasta = int(p["hasta_hora"]) * 60 + int(p["hasta_minuto"])
    if desde <= hasta:
        return {"senal": (minuto >= desde) & (minuto < hasta)}
    return {"senal": (minuto >= desde) | (minuto < hasta)}


@evaluador("filtro.calendario")
def _calendario(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    """Campos del reloj del bróker. «siguiente»: la apertura más el periodo en ese reloj, la misma
    cuenta que hace el EA con la hora del servidor (no se convierte otra vez desde UTC)."""
    local = m.calendario.broker(m.barra.ts)
    if p["barra"] == "siguiente":
        local = local + m.paso_ns
    campo = p["campo"]
    desde, hasta = int(p["desde"]), int(p["hasta"])
    if campo == "habil_mes":
        return {"senal": _en_habil_mes(local, desde, hasta)}
    if campo == "hora":
        v = (local % DIA_NS) // (3600 * 10**9)
    elif campo == "dia_semana":
        v = (local // DIA_NS + 3) % 7  # 1970-01-01 fue jueves
    else:
        fecha = local.astype("datetime64[ns]")
        if campo == "mes":
            v = fecha.astype("datetime64[M]").astype(np.int64) % 12 + 1
        else:
            v = (fecha.astype("datetime64[D]") - fecha.astype("datetime64[M]")).astype(np.int64) + 1
    if desde <= hasta:
        return {"senal": (v >= desde) & (v <= hasta)}
    return {"senal": (v >= desde) | (v <= hasta)}


def _en_habil_mes(local: np.ndarray, desde: int, hasta: int) -> np.ndarray:
    """Si el día (del reloj del bróker) es un día de lunes a viernes cuyo número en el mes, desde
    el principio (1, 2...) o desde el final (-1, -2...), cae en [desde, hasta]. Por calendario:
    los festivos cuentan, así que no hace falta saber si mañana hay barras."""
    dias = local.astype("datetime64[ns]").astype("datetime64[D]")
    mes = dias.astype("datetime64[M]")
    habil = np.is_busday(dias)
    un_dia, un_mes = np.timedelta64(1, "D"), np.timedelta64(1, "M")
    pos = np.busday_count(mes.astype("datetime64[D]"), dias + un_dia)
    neg = -np.busday_count(dias, (mes + un_mes).astype("datetime64[D]"))

    def en(lado: str, a: int, b: int) -> np.ndarray:
        v = pos if lado == "pos" else neg
        out: np.ndarray = (v >= a) & (v <= b)
        return out

    if desde > 0 and hasta > 0:
        dentro = en("pos", desde, hasta) if desde <= hasta else (pos >= desde) | (pos <= hasta)
    elif desde < 0 and hasta < 0:
        dentro = en("neg", desde, hasta) if desde <= hasta else (neg >= desde) | (neg <= hasta)
    elif desde < 0 < hasta:  # cruza el cambio de mes: del desde-ésimo por el final al hasta-ésimo
        dentro = (neg >= desde) | (pos <= hasta)
    elif hasta < 0 < desde:  # el centro del mes: del desde-ésimo al hasta-ésimo por el final
        dentro = (pos >= desde) & (neg <= hasta)
    else:
        dentro = np.zeros(len(local), bool)  # el 0 no es un día hábil
    out: np.ndarray = habil & dentro
    return out


@evaluador("filtro.dia_semana")
def _dia_semana(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    """El día del bróker de la barra se sabe en su apertura: no mira el futuro."""
    excluidos = [k for k, dia in enumerate(DIAS_SEMANA) if p[dia] == "excluir"]
    return {"senal": ~np.isin(m.barra.dia_semana, excluidos)}


@evaluador("filtro.regimen_hmm")
def _regimen_hmm(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    """El HMM (plan de la fase 7, §2): con el modelo congelado, su filtrado (y walk-forward donde
    el modelo ya vio los datos, ADR-0043); sin él, en ventana creciente. El estado y su
    probabilidad se calculan una vez por mercado y parámetros."""
    import json

    from core import ia
    from core.regime import hmm

    k, ventana, memoria = int(p["estados"]), int(p["ventana"]), int(p["memoria"])
    minimo, cada = int(p["minimo"]), int(p["reentreno"])
    modelo = p.get("modelo")
    clave = "hmm:" + json.dumps(
        [k, ventana, memoria, minimo, cada, bool(p.get("congelado_siempre")), modelo],
        sort_keys=True,
    )
    if clave not in m.memo:
        x = hmm.rasgos(m.barra.c, ventana)

        def walk(n: int) -> tuple[np.ndarray, np.ndarray]:
            return hmm.walk_forward(x[:n], k, memoria, minimo, cada)

        if modelo:
            estado, prob = hmm.filtrar(x, modelo, memoria)
            dentro = ia.dentro_de_muestra(m.barra.ts, p)
            estado = ia.mezclar(estado, dentro, lambda n: walk(n)[0])
            prob = ia.mezclar(prob, dentro, lambda n: walk(n)[1])
        else:
            estado, prob = walk(len(x))
        m.memo[clave] = (np.asarray(estado), np.asarray(prob))
    estado, prob = m.memo[clave]
    permitidos = [i for i in range(k) if p[f"e{i + 1}"] == "operar"]
    return {
        "senal": np.isin(estado, permitidos),
        "estado": np.where(estado >= 0, estado + 1, np.nan).astype(np.float64),
        "probabilidad": prob,
    }


@evaluador("filtro.regimen")
def _regimen(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    """El clasificador de 7 estados sobre las barras de la estrategia (bid): solo el pasado."""
    from core.regime.clasificador import ESTADOS, clasificar

    if "regimen:estado" not in m.memo:  # una vez por mercado: los 7 estados salen de la misma serie
        b = m.barra
        m.memo["regimen:estado"] = clasificar(b.h, b.lo, b.c).estado
    estado = m.memo["regimen:estado"]
    permitidos = [k for k, nombre in enumerate(ESTADOS) if p[nombre] == "operar"]
    return {
        "senal": np.isin(estado, permitidos),
        "estado": np.where(estado >= 0, estado, np.nan).astype(np.float64),
    }


@evaluador("filtro.azar")
def _azar(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    """El azar de cada barra sale de su fecha y de la semilla (splitmix64), no de su posición:
    la misma barra da lo mismo en cualquier ventana de datos, y cortar en t no cambia nada
    antes de t."""
    with np.errstate(over="ignore"):
        semilla = np.uint64(int(p["semilla"])) * np.uint64(0x9E3779B97F4A7C15)
        z = m.barra.ts.astype(np.uint64) ^ semilla
        z = z + np.uint64(0x9E3779B97F4A7C15)
        z = (z ^ (z >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
        z = (z ^ (z >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
        z = z ^ (z >> np.uint64(31))
    u = (z >> np.uint64(11)).astype(np.float64) / float(2**53)
    return {"senal": u < float(p["probabilidad"])}


@evaluador("matematica.operacion")
def _operacion(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    a, b = e["a"], e["b"]
    op = p["operacion"]
    with np.errstate(divide="ignore", invalid="ignore"):
        if op == "suma":
            v = a + b
        elif op == "resta":
            v = a - b
        elif op == "producto":
            v = a * b
        else:
            v = np.where(b != 0, a / np.where(b != 0, b, 1.0), np.nan)
    return {"valor": v}


@evaluador("nivel.fijo")
def _nivel_fijo(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    return {"valor": np.full(m.barra.n, float(p["valor"]))}


@evaluador("matematica.constante")
def _constante(m: Mercado, e: dict[str, np.ndarray], p: dict[str, Any]) -> Salidas:
    return {"valor": np.full(m.barra.n, float(p["valor"]))}


# Los del catálogo de la fase 5 se registran al importar su módulo.
from core.engine import series_catalogo  # noqa: E402, F401
