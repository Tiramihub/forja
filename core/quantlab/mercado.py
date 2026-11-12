"""Análisis cuantitativo de mercado (§10, ADR-0019): la «radiografía» de un activo en 14 secciones,
para encontrar dónde hay ineficiencias que explotar.

Cada patrón compara el retorno de un grupo de barras con el del resto del activo: el de la propia
barra si el grupo se sabe al abrirla (día, hora, mes, sesión), o el de la barra siguiente si se sabe
al cerrar (tras un gap, una racha, un tipo de vela, una divergencia). Se mide con el t de Welch, se
corrige por todos los patrones mirados con **Benjamini-Hochberg** y se exige **estabilidad en
tercios**: el mismo signo de la ventaja en cada tercio del histórico. Solo los datos anteriores al
corte del holdout (ADR-0037).

Las 14 secciones: resumen ejecutivo, distribución, día de la semana, calendario, hora de entrada,
sesiones, gaps, rachas, momentum frente a reversión, volatilidad, rangos, estructura de velas,
señales técnicas y divergencias RSI, y regímenes con el cruce de estadísticas.
"""

from dataclasses import dataclass, field
from typing import Any

import numpy as np
from scipy import stats

from core.engine.mercado import Mercado
from core.indicators.osciladores import rsi
from core.indicators.volatilidad import atr

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
ALFA = 0.05
MIN_N = 30  # un grupo con menos barras no se mide


@dataclass
class Patron:
    seccion: str
    nombre: str
    n: int
    media: float  # retorno medio del grupo, como fracción
    base: float  # el del resto
    ventaja: float
    acierto: float  # fracción de retornos > 0 en el grupo
    p: float
    q: float = 1.0  # tras Benjamini-Hochberg
    estable: bool = False  # mismo signo de la ventaja en los tres tercios
    significativo: bool = False


@dataclass
class Seccion:
    id: str
    titulo: str
    resumen: str
    filas: list[dict[str, Any]] = field(default_factory=list)


def _p_welch(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) < MIN_N or len(b) < MIN_N or a.std() == 0 or b.std() == 0:
        return 1.0
    return float(stats.ttest_ind(a, b, equal_var=False).pvalue)


def _patron(
    seccion: str, nombre: str, r: np.ndarray, grupo: np.ndarray, tercio: np.ndarray
) -> Patron | None:
    ok = np.isfinite(r)
    g = grupo & ok
    resto = ~grupo & ok
    if g.sum() < MIN_N or resto.sum() < MIN_N:
        return None
    a, b = r[g], r[resto]
    pat = Patron(
        seccion,
        nombre,
        int(g.sum()),
        float(a.mean()),
        float(b.mean()),
        float(a.mean() - b.mean()),
        float((a > 0).mean()),
        _p_welch(a, b),
    )
    signos = []
    for k in range(3):
        ga, gb = r[g & (tercio == k)], r[resto & (tercio == k)]
        signos.append(np.sign(ga.mean() - gb.mean()) if len(ga) and len(gb) else 0.0)
    pat.estable = bool(all(s == signos[0] != 0 for s in signos))
    return pat


def benjamini_hochberg(ps: np.ndarray) -> np.ndarray:
    """Valores q de Benjamini-Hochberg (monótonos y acotados a 1)."""
    n = len(ps)
    if n == 0:
        return ps
    orden = np.argsort(ps)
    q = ps[orden] * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(n)
    out[orden] = np.minimum(q, 1.0)
    return out


def _fila(p: Patron) -> dict[str, Any]:
    return {
        "patron": p.nombre,
        "n": p.n,
        "media": p.media,
        "base": p.base,
        "ventaja": p.ventaja,
        "acierto": p.acierto,
        "p": p.p,
        "q": p.q,
        "estable": p.estable,
        "significativo": p.significativo,
    }


def analizar(m: Mercado, regimen: np.ndarray | None = None) -> dict[str, Any]:
    """Las 14 secciones y el ranking de patrones (los significativos tras BH y estables primero)."""
    b = m.barra
    n = b.n
    o, h, lo, c = b.o, b.h, b.lo, b.c
    # El retorno de la barra, de apertura a cierre, sobre el precio medio (ADR-0056): con el bid,
    # el spread que se dispara en el rollover parecía un movimiento del precio.
    mo, mc = b.mo(), b.mc()
    propia = (mc - mo) / mo
    siguiente = np.r_[propia[1:], np.nan]  # el de la barra siguiente
    tercio = np.minimum((np.arange(n) * 3) // max(n, 1), 2)
    hora = (np.asarray(b.hora_broker) // 60).astype(int)
    dia = np.asarray(b.dia_semana).astype(int)
    fechas = b.ts.astype("datetime64[ns]")
    mes = fechas.astype("datetime64[M]").astype(int) % 12
    dia_mes = (fechas.astype("datetime64[D]") - fechas.astype("datetime64[M]")).astype(int) + 1
    rango = h - lo
    a14 = atr(h, lo, c, 14)
    patrones: list[Patron] = []

    def mirar(seccion: str, nombre: str, r: np.ndarray, grupo: np.ndarray) -> Patron | None:
        p = _patron(seccion, nombre, r, grupo, tercio)
        if p is not None:
            patrones.append(p)
        return p

    secciones: dict[str, list[Patron]] = {}

    def grupo_de(sec: str, pares: list[tuple[str, np.ndarray]], r: np.ndarray) -> None:
        secciones[sec] = [x for x in (mirar(sec, nom, r, g) for nom, g in pares) if x is not None]

    grupo_de("dia_semana", [(DIAS[d], dia == d) for d in range(7)], propia)
    grupo_de(
        "calendario",
        [(MESES[k], mes == k) for k in range(12)]
        + [("primeros 5 días del mes", dia_mes <= 5), ("últimos 5 días del mes", dia_mes >= 26)],
        propia,
    )
    grupo_de("hora", [(f"{x:02d}:00", hora == x) for x in range(24)], propia)
    sesiones = [
        ("Asia (00-08)", (hora >= 0) & (hora < 8)),
        ("Londres (08-13)", (hora >= 8) & (hora < 13)),
        ("Solape y Nueva York (13-21)", (hora >= 13) & (hora < 21)),
        ("Cierre (21-24)", hora >= 21),
    ]
    grupo_de("sesiones", sesiones, propia)
    salto = np.r_[np.nan, (o[1:] - c[:-1]) / np.maximum(a14[:-1], 1e-12)]
    grupo_de(
        "gaps",
        [("gap al alza > 0,5 ATR", salto > 0.5), ("gap a la baja > 0,5 ATR", salto < -0.5)],
        propia,
    )
    sube = c > o
    racha = np.zeros(n, int)
    for t in range(n):
        if t and np.sign(c[t] - o[t]) == np.sign(c[t - 1] - o[t - 1]) and c[t] != o[t]:
            racha[t] = racha[t - 1] + (1 if sube[t] else -1)
        else:
            racha[t] = 0 if c[t] == o[t] else (1 if sube[t] else -1)
    grupo_de(
        "rachas",
        [(f"tras {k} barras al alza", racha >= k) for k in (3, 5)]
        + [(f"tras {k} barras a la baja", racha <= -k) for k in (3, 5)],
        siguiente,
    )
    # «Grande» frente a la desviación de las 100 barras anteriores: la de todo el histórico usaría
    # en la barra t datos posteriores (revisión del cierre de la 5b).
    desv_previa = np.full(n, np.inf)
    for t in range(100, n):
        v = propia[t - 100 : t]
        v = v[np.isfinite(v)]
        if len(v) > 10:
            desv_previa[t] = v.std()
    grupo_de(
        "momentum",
        [
            ("tras una barra al alza", sube),
            ("tras una barra grande al alza", propia > 2 * desv_previa),
            ("tras una barra grande a la baja", propia < -2 * desv_previa),
        ],
        siguiente,
    )
    pct_atr = np.full(n, np.nan)
    for t in range(100, n):
        v = a14[t - 100 : t + 1]
        if np.isfinite(v).all():
            pct_atr[t] = (v <= a14[t]).mean()
    grupo_de(
        "volatilidad",
        [
            ("volatilidad baja (ATR en el 20 % inferior)", pct_atr <= 0.2),
            ("volatilidad alta (ATR en el 20 % superior)", pct_atr >= 0.8),
        ],
        siguiente,
    )
    rel = rango / np.maximum(a14, 1e-12)
    grupo_de(
        "rangos",
        [("barra estrecha (< 0,5 ATR)", rel < 0.5), ("barra ancha (> 2 ATR)", rel > 2.0)],
        siguiente,
    )
    cuerpo = np.abs(c - o) / np.maximum(rango, 1e-12)
    mecha_inf = (np.minimum(o, c) - lo) / np.maximum(rango, 1e-12)
    mecha_sup = (h - np.maximum(o, c)) / np.maximum(rango, 1e-12)
    grupo_de(
        "velas",
        [
            ("doji (cuerpo < 10 %)", cuerpo < 0.1),
            ("martillo (mecha inferior > 60 %)", mecha_inf > 0.6),
            ("estrella fugaz (mecha superior > 60 %)", mecha_sup > 0.6),
            (
                "envolvente alcista",
                sube
                & (c > np.r_[np.nan, o[:-1]])
                & (o < np.r_[np.nan, c[:-1]])
                & ~np.r_[False, sube[:-1]],
            ),
        ],
        siguiente,
    )
    r14 = rsi(c, 14)
    div_al = np.zeros(n, bool)
    div_ba = np.zeros(n, bool)
    for t in range(20, n):
        ven = slice(t - 20, t)
        if np.isfinite(r14[t]) and np.isfinite(r14[ven]).all():
            if c[t] < c[ven].min() and r14[t] > r14[ven].min():
                div_al[t] = True
            if c[t] > c[ven].max() and r14[t] < r14[ven].max():
                div_ba[t] = True
    grupo_de(
        "senales",
        [
            ("RSI < 30", r14 < 30),
            ("RSI > 70", r14 > 70),
            ("divergencia alcista del RSI", div_al),
            ("divergencia bajista del RSI", div_ba),
        ],
        siguiente,
    )
    if regimen is not None:
        from core.regime.clasificador import ESTADOS

        grupo_de("regimenes", [(e, regimen == k) for k, e in enumerate(ESTADOS)], siguiente)

    # Benjamini-Hochberg sobre todo lo mirado.
    q = benjamini_hochberg(np.array([p.p for p in patrones]))
    for p, qq in zip(patrones, q, strict=True):
        p.q = float(qq)
        p.significativo = bool(qq < ALFA)
    ranking = sorted(
        patrones, key=lambda p: (not (p.significativo and p.estable), p.q, -abs(p.ventaja))
    )

    r_ok = propia[np.isfinite(propia)]
    resumen_dist = {
        "barras": int(n),
        "media": float(r_ok.mean()),
        "desviacion": float(r_ok.std()),
        "asimetria": float(stats.skew(r_ok)),
        "curtosis": float(stats.kurtosis(r_ok)),
        "acierto": float((r_ok > 0).mean()),
        "p01": float(np.percentile(r_ok, 1)),
        "p99": float(np.percentile(r_ok, 99)),
    }
    # La autocorrelación de orden 1: cada barra con la siguiente (revisión del cierre de la 5b:
    # antes se correlacionaba la serie consigo misma y salía siempre +1).
    par = np.isfinite(propia[:-1]) & np.isfinite(siguiente[:-1])
    a1 = float(np.corrcoef(propia[:-1][par], siguiente[:-1][par])[0, 1]) if par.sum() > 3 else 0.0
    buenos = [p for p in ranking if p.significativo and p.estable]
    titulos = {
        "dia_semana": "Día de la semana",
        "calendario": "Calendario",
        "hora": "Hora de entrada",
        "sesiones": "Sesiones",
        "gaps": "Gaps",
        "rachas": "Rachas",
        "momentum": "Momentum frente a reversión",
        "volatilidad": "Volatilidad",
        "rangos": "Rangos",
        "velas": "Estructura de velas",
        "senales": "Señales técnicas y divergencias RSI",
        "regimenes": "Regímenes",
    }
    salida: list[Seccion] = [
        Seccion(
            "resumen",
            "Resumen ejecutivo",
            f"{len(patrones)} patrones mirados; {len(buenos)} significativos tras "
            f"Benjamini-Hochberg y estables en los tres tercios.",
            [_fila(p) for p in buenos[:10]],
        ),
        Seccion(
            "distribucion",
            "Distribución",
            f"Retorno medio por barra {100 * resumen_dist['media']:.4f} %, con un "
            f"{100 * resumen_dist['acierto']:.1f} % de barras al alza.",
            [resumen_dist],
        ),
    ]
    for sid, titulo in titulos.items():
        if sid not in secciones:
            continue
        ps = secciones[sid]
        mejor = min(ps, key=lambda p: p.q) if ps else None
        texto = (
            "Sin grupos con barras suficientes."
            if mejor is None
            else f"Lo más marcado: {mejor.nombre}, ventaja {100 * mejor.ventaja:+.4f} % por barra "
            f"(q {mejor.q:.3f}{', estable' if mejor.estable else ''})."
        )
        if sid == "momentum":
            texto += f" Autocorrelación de un retorno con el siguiente: {a1:+.3f}."
        salida.append(Seccion(sid, titulo, texto, [_fila(p) for p in ps]))
    salida.append(
        Seccion(
            "cruce",
            "Cruce de estadísticas",
            "Los patrones de todas las secciones, de más a menos sólidos.",
            [{"seccion": p.seccion, **_fila(p)} for p in ranking[:30]],
        )
    )
    return {
        "secciones": [s.__dict__ for s in salida],
        "patrones_mirados": len(patrones),
        "significativos": len([p for p in patrones if p.significativo]),
        "estables_y_significativos": len(buenos),
        "patrones": [{"seccion": p.seccion, **_fila(p)} for p in patrones],
    }
