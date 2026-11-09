"""Quant Lab de indicadores (§5, plan de la fase 5 §4): qué pasa después de una señal.

Una señal es una serie booleana sobre las barras de la estrategia (el puerto de un nodo). La
señal se ve al cierre de t y se entra en la apertura de t + 1, como en el motor; el retorno a h
barras sale al cierre de t + h. Todo se mide **junto a la tasa base** (ADR-0005): el retorno
incondicional del activo con el mismo horizonte y a la misma hora del bróker, con el peso de las
horas de la señal. Un 75 % de acierto de una compra en un activo que sube el 74 % de las veces a
ese horizonte no es nada.

Las cinco pestañas (ADR-0019) son los campos de `Estudio`: `contexto`, `senales`, `radar` (la
tasa base y la ventaja), `proyeccion` y el `edge_score`, con el veredicto.

Veredictos (§10), sobre el horizonte con el valor p más bajo, corregido con Šidák por las
variantes probadas (las del registro, en la familia del indicador) y por los horizontes:
- **sin_ventaja:** no es significativa tras la corrección;
- **sobreajustada:** lo es dentro de muestra y no fuera;
- **fragil:** la ventaja sobre la tasa base no se mantiene en al menos el 70 % de los años;
- **fina:** se mantiene, pero no cubre el spread y la comisión;
- **real:** todo lo anterior se cumple.

Sirve para quedarse con las mejores señales: lo que pasó tras cada una, con su tasa base y su N.
"""

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

import numpy as np

from core.engine.mercado import Mercado

HORIZONTES = (1, 5, 10, 20)
ALFA = 0.05
ESTABILIDAD_MINIMA = 0.7
MIN_POR_ANIO = 5  # un año con menos señales no cuenta para la estabilidad
Veredicto = Literal["real", "fina", "fragil", "sobreajustada", "sin_ventaja"]


@dataclass
class Distribucion:
    n: int
    media: float
    mediana: float
    acierto: float  # fracción con retorno > 0
    p25: float
    p75: float


@dataclass
class Horizonte:
    barras: int
    senal: Distribucion
    base_media: float  # tasa base a la misma hora, con el peso de las horas de la señal
    base_acierto: float
    ventaja: float  # media de la señal − media de la base
    ventaja_acierto: float
    p: float  # permutación con señales al azar de la misma frecuencia, dirección y horas
    percentil: float  # de la media de la señal entre las del azar


@dataclass
class Tramo:
    nombre: str  # is, oos, un año o un régimen
    n: int
    media: float
    base_media: float
    ventaja: float
    p: float | None = None


@dataclass
class Proyeccion:
    barras: list[int]
    senal_media: list[float]
    senal_p25: list[float]
    senal_p75: list[float]
    base_media: list[float]


@dataclass
class Salidas:
    """MAE y MFE en el horizonte más largo, en múltiplos de ATR al entrar, y la propuesta."""

    mae_ganadoras_p75: float
    mfe_ganadoras_p50: float
    mae_perdedoras_p50: float
    stop_atr: float
    objetivo_atr: float


@dataclass
class Estudio:
    direccion: int
    horizontes: list[Horizonte]
    contexto: dict[str, Any]
    is_oos: list[Tramo]
    por_anio: list[Tramo]
    por_regimen: list[Tramo]
    estabilidad: float
    salidas: Salidas | None
    proyeccion: Proyeccion
    coste: float  # spread y comisión de ida y vuelta, como fracción del precio
    n_variantes: int
    principal: int  # el horizonte del veredicto
    p_corregido: float
    veredicto: Veredicto
    edge_score: int
    explicacion: list[str] = field(default_factory=list)

    def a_dict(self) -> dict[str, Any]:
        return asdict(self)


def _distribucion(r: np.ndarray) -> Distribucion:
    if len(r) == 0:
        return Distribucion(0, float("nan"), float("nan"), float("nan"), float("nan"), float("nan"))
    p25, p50, p75 = np.percentile(r, [25, 50, 75])
    return Distribucion(len(r), float(r.mean()), float(p50), float((r > 0).mean()),
                        float(p25), float(p75))  # fmt: skip


def retornos(m: Mercado, h: int, direccion: int) -> np.ndarray:
    """Retorno de cada barra t a h barras: d · (cierre de t + h − apertura de t + 1) / apertura
    de t + 1. NaN donde no hay t + h."""
    b = m.barra
    n = b.n
    r = np.full(n, np.nan)
    if n > h:
        entrada = b.o[1 : n - h + 1]
        r[: n - h] = direccion * (b.c[h:] - entrada) / entrada
    return r


def _hora(m: Mercado) -> np.ndarray:
    hora: np.ndarray = (np.asarray(m.barra.hora_broker) // 60).astype(np.int64)
    return hora


def _base_por_hora(r: np.ndarray, hora: np.ndarray, sel: np.ndarray) -> tuple[float, float]:
    """Media y acierto incondicionales a la misma hora, con el peso de las horas de `sel`."""
    ok = np.isfinite(r)
    horas, cuantas = np.unique(hora[sel & ok], return_counts=True)
    if cuantas.sum() == 0:
        return float("nan"), float("nan")
    media = acierto = 0.0
    for hh, k in zip(horas, cuantas, strict=True):
        x = r[ok & (hora == hh)]
        media += k * x.mean()
        acierto += k * (x > 0).mean()
    return media / cuantas.sum(), acierto / cuantas.sum()


def permutacion(
    r: np.ndarray, hora: np.ndarray, sel: np.ndarray, n_perm: int, semilla: int
) -> tuple[float, float]:
    """Valor p y percentil de la media de la señal frente a `n_perm` señales al azar con las
    mismas barras por hora (la misma frecuencia y, como r ya lleva el signo, la misma dirección).
    p = (1 + nº de medias del azar ≥ la observada) / (1 + n_perm)."""
    ok = np.isfinite(r)
    s = sel & ok
    if s.sum() == 0:
        return 1.0, 0.0
    obs = r[s].mean()
    rng = np.random.default_rng(semilla)
    suma = np.zeros(n_perm)
    for hh in np.unique(hora[s]):
        cand = r[ok & (hora == hh)]
        k = int((s & (hora == hh)).sum())
        if k >= len(cand):
            suma += cand.sum()
            continue
        idx = np.argpartition(rng.random((n_perm, len(cand))), k, axis=1)[:, :k]
        suma += cand[idx].sum(axis=1)
    medias = suma / s.sum()
    p = (1 + int((medias >= obs - 1e-15).sum())) / (1 + n_perm)
    return float(p), float(100.0 * (medias < obs).mean())


def _excursiones(m: Mercado, sel: np.ndarray, h: int, direccion: int, atr: np.ndarray,
                 r: np.ndarray) -> Salidas | None:  # fmt: skip
    b = m.barra
    idx = np.flatnonzero(sel & np.isfinite(r) & np.isfinite(atr))
    if len(idx) < 10:
        return None
    mae = np.empty(len(idx))
    mfe = np.empty(len(idx))
    for k, t in enumerate(idx):
        entrada = b.o[t + 1]
        hi = b.h[t + 1 : t + h + 1].max()
        lo = b.lo[t + 1 : t + h + 1].min()
        arriba, abajo = hi - entrada, entrada - lo
        favor, contra = (arriba, abajo) if direccion > 0 else (abajo, arriba)
        mae[k] = max(contra, 0.0) / atr[t]
        mfe[k] = max(favor, 0.0) / atr[t]
    gan = r[idx] > 0
    if gan.sum() < 3 or (~gan).sum() < 3:
        return None
    mae_g75 = float(np.percentile(mae[gan], 75))
    mfe_g50 = float(np.percentile(mfe[gan], 50))
    mae_p50 = float(np.percentile(mae[~gan], 50))
    # Stop: lo que aguanta el 75 % de las ganadoras. Objetivo: lo que alcanza la mitad de ellas.
    stop = round(max(mae_g75, 0.1), 2)
    return Salidas(mae_g75, mfe_g50, mae_p50, stop, round(max(mfe_g50, 0.1), 2))


def _tramo(nombre: str, r: np.ndarray, hora: np.ndarray, sel: np.ndarray, mascara: np.ndarray,
           perm: tuple[int, int] | None = None) -> Tramo:  # fmt: skip
    """La señal dentro de `mascara` (un tramo de tiempo, un año o un régimen), frente a la tasa
    base y al azar **del mismo tramo**: si no, la tendencia del tramo pasaría por ventaja."""
    rm = np.where(mascara, r, np.nan)
    ok = sel & np.isfinite(rm)
    media = float(rm[ok].mean()) if ok.any() else float("nan")
    base, _ = _base_por_hora(rm, hora, ok) if ok.any() else (float("nan"), 0.0)
    p = permutacion(rm, hora, ok, perm[0], perm[1])[0] if perm and ok.any() else None
    return Tramo(nombre, int(ok.sum()), media, base, media - base, p)


def sidak(p: float, n: int) -> float:
    return float(1.0 - (1.0 - p) ** max(n, 1))


def estudiar(
    m: Mercado,
    senal: np.ndarray,
    *,
    direccion: int,
    horizontes: tuple[int, ...] = HORIZONTES,
    atr: np.ndarray,
    regimen: np.ndarray | None,
    coste: float,
    n_variantes: int,
    n_perm: int = 1000,
    semilla: int = 0,
    fraccion_is: float = 0.7,
) -> Estudio:
    """El estudio de una señal. `senal` y `regimen` van por barra de la estrategia; `atr`, el de
    MT5 de cada barra; `coste`, de ida y vuelta como fracción del precio; `n_variantes`, las
    pruebas del Quant Lab de la familia del indicador, esta incluida."""
    b = m.barra
    s = np.asarray(senal, bool)
    # Cuenta cada vez que la señal se enciende, no cada barra en que sigue encendida: las barras
    # de una racha no son señales independientes, y contarlas daría ventajas donde hay ruido.
    sel = s & ~np.r_[False, s[:-1]]
    sel[-1] = False  # sin barra siguiente no se entra
    hora = _hora(m)
    explicacion: list[str] = []
    hs: list[Horizonte] = []
    r_por_h: dict[int, np.ndarray] = {}
    for k, h in enumerate(horizontes):
        r = retornos(m, h, direccion)
        r_por_h[h] = r
        ok = sel & np.isfinite(r)
        d = _distribucion(r[ok])
        base_m, base_a = _base_por_hora(r, hora, ok)
        p, pct = permutacion(r, hora, ok, n_perm, semilla + k)
        hs.append(Horizonte(h, d, base_m, base_a, d.media - base_m, d.acierto - base_a, p, pct))

    # §10: el horizonte y la significación se deciden dentro de muestra; fuera solo confirma.
    corte = b.ts[0] + (b.ts[-1] - b.ts[0]) * fraccion_is
    dentro = b.ts < corte
    dentro_por_h = {
        h: _tramo("is", r_por_h[h], hora, sel, dentro, (n_perm, semilla + 100 + k))
        for k, h in enumerate(horizontes)
    }
    con_senales = [h for h in horizontes if dentro_por_h[h].n > 0]
    h0 = min(con_senales, key=lambda h: dentro_por_h[h].p or 1.0) if con_senales else horizontes[0]
    mejor = next(x for x in hs if x.barras == h0)
    p_dentro = dentro_por_h[h0].p
    p_corr = sidak(1.0 if p_dentro is None else p_dentro, n_variantes * len(horizontes))
    r0 = r_por_h[h0]
    tramos = [
        dentro_por_h[h0],
        _tramo("oos", r0, hora, sel, ~dentro, (n_perm, semilla + 200)),
    ]
    # Por año y por régimen, cada uno frente a su propia tasa base.
    anio = (b.ts.astype("datetime64[ns]").astype("datetime64[Y]").astype(int) + 1970).astype(int)
    por_anio = [_tramo(str(a), r0, hora, sel, anio == a) for a in np.unique(anio[sel])]
    contables = [t for t in por_anio if t.n >= MIN_POR_ANIO]
    estabilidad = (sum(t.ventaja > 0 for t in contables) / len(contables)) if contables else 0.0
    por_regimen: list[Tramo] = []
    if regimen is not None:
        from core.regime.clasificador import ESTADOS

        for k, nombre in enumerate(ESTADOS):
            t = _tramo(nombre, r0, hora, sel, regimen == k)
            if t.n:
                por_regimen.append(t)

    # Proyección: la trayectoria media hasta el horizonte más largo.
    hmax = max(horizontes)
    pasos = list(range(1, hmax + 1))
    sm, s25, s75, bm = [], [], [], []
    for h in pasos:
        r = r_por_h[h] if h in r_por_h else retornos(m, h, direccion)
        ok = sel & np.isfinite(r)
        sm.append(float(r[ok].mean()) if ok.any() else float("nan"))
        s25.append(float(np.percentile(r[ok], 25)) if ok.any() else float("nan"))
        s75.append(float(np.percentile(r[ok], 75)) if ok.any() else float("nan"))
        bm.append(_base_por_hora(r, hora, ok)[0] if ok.any() else float("nan"))
    proyeccion = Proyeccion(pasos, sm, s25, s75, bm)

    r_max = r_por_h[hmax] if hmax in r_por_h else retornos(m, hmax, direccion)
    salidas = _excursiones(m, sel, hmax, direccion, atr, r_max)

    # Veredicto (§10).
    oos = tramos[1]
    if not tramos[0].n or p_corr >= ALFA:
        veredicto: Veredicto = "sin_ventaja"
        explicacion.append(f"Dentro de muestra, valor p corregido {p_corr:.3f} con {n_variantes} "
                           f"variantes y {len(horizontes)} horizontes: aún no se distingue del "
                           "azar. Más "
                           "historia, otro timeframe o una señal más selectiva pueden "
                           "hacerla pasar.")  # fmt: skip
    elif oos.p is None or oos.p >= ALFA or oos.ventaja <= 0:
        veredicto = "sobreajustada"
        explicacion.append("Significativa dentro de muestra, pero no fuera: con menos "
                           "parámetros o rangos más amplios suele aguantar mejor.")  # fmt: skip
    elif estabilidad < ESTABILIDAD_MINIMA:
        veredicto = "fragil"
        explicacion.append(f"La ventaja sobre la tasa base solo se mantiene en el "
                           f"{100 * estabilidad:.0f} % de los años (mínimo 70 %): mira en qué "
                           "años y regímenes falla para filtrarlos.")  # fmt: skip
    elif mejor.ventaja <= coste:
        veredicto = "fina"
        explicacion.append(f"La ventaja media ({100 * mejor.ventaja:.3f} %) no cubre el coste "
                           f"de ida y vuelta ({100 * coste:.3f} %): prueba un horizonte más "
                           "largo o un activo más barato de operar.")  # fmt: skip
    else:
        veredicto = "real"
        explicacion.append(
            "Ventaja real: significativa tras la corrección, estable y también fuera de muestra. "
            "Siguiente paso: recrearla como EA y validarla."
        )
    explicacion.append(f"Horizonte de {h0} barras: {100 * mejor.senal.acierto:.1f} % de acierto "
                       f"frente a una tasa base del {100 * mejor.base_acierto:.1f} %.")  # fmt: skip

    # Edge Score de 0 a 100: significación × estabilidad × cuánto cubre el coste (2× = lleno).
    if not np.isfinite(mejor.ventaja):
        cubre = 0.0
    elif coste > 0:
        cubre = min(max(mejor.ventaja / (2 * coste), 0.0), 1.0)
    else:
        cubre = 1.0 if mejor.ventaja > 0 else 0.0
    edge = round(100 * (1 - p_corr) * estabilidad * cubre) if mejor.senal.n else 0

    horas, por_hora = np.unique(hora[sel], return_counts=True)
    dias, por_dia = np.unique(np.asarray(b.dia_semana)[sel], return_counts=True)
    contexto = {
        "barras": int(b.n),
        "senales": int(sel.sum()),
        "frecuencia_pct": float(100 * sel.mean()),
        "por_hora": {int(x): int(k) for x, k in zip(horas, por_hora, strict=True)},
        "por_dia_semana": {int(x): int(k) for x, k in zip(dias, por_dia, strict=True)},
        "desde": int(b.ts[0]),
        "hasta": int(b.ts[-1]),
    }
    return Estudio(
        direccion=direccion,
        horizontes=hs,
        contexto=contexto,
        is_oos=tramos,
        por_anio=por_anio,
        por_regimen=por_regimen,
        estabilidad=float(estabilidad),
        salidas=salidas,
        proyeccion=proyeccion,
        coste=float(coste),
        n_variantes=int(n_variantes),
        principal=int(h0),
        p_corregido=float(p_corr),
        veredicto=veredicto,
        edge_score=edge,
        explicacion=explicacion,
    )
