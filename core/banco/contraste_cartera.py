"""El contraste de confirmación de la cartera, el nulo barajado, la función que planta un efecto y
la calibración de la cadena (fase 17, plan §5 y §6, ADR-0063).

**El contraste** (plan §5): la diferencia diaria entre la cartera y su cartera de referencia
(ADR-0005) se remuestrea en **bloques de 10 días hábiles** (bloques móviles, que conservan las
rachas), 10.000 veces, a **una cola** (la cartera gana a su referencia) y con la semilla que se
registra. El p-valor es `(1 + #{media remuestreada ≥ media observada}) / (remuestreos + 1)` sobre la
diferencia **centrada** (la hipótesis nula: diferencia media 0). Nunca vale 0.

**El nulo barajado:** `nulo_barajado` cambia al azar, bloque a bloque, qué serie hace de cartera y
cuál de referencia: bajo la hipótesis nula (ninguna es mejor) los papeles son intercambiables, y
con un efecto real el p-valor sale uniforme igualmente. `barajar_senal` es el nulo de las señales de
la cadena entera (plan §6, «sin ventaja»): mismo número de encendidos por hora y tramo, en
posiciones al azar (reutiliza `core.banco.calibracion.senal_al_azar`).

**La función que planta el efecto** (`plantar_efecto`) suma a unos rendimientos diarios la deriva
de un Sharpe anual dado. Con ella se comprueba la potencia y, con efecto 0, el error de tipo I.

**La calibración** (plan §6): `calibrar_sin_ventaja` pasa la cadena (selección → riesgo igualado →
contraste de confirmación, `cadena`) por universos sin ventaja y exige un p uniforme (Kolmogorov-
Smirnov a 0,01); `calibrar_con_ventaja` planta efectos de Sharpe 0,6, 1,0 y 1,5 en 10 componentes
y devuelve la tabla (cuántos elige la selección, Sharpe de la cartera). Aquí corre sobre universos
sintéticos; con datos reales (paso 9) se le dan los mismos universos desde el descubrimiento
partido: la cadena no cambia, solo cambia de dónde salen las series.
"""

from collections.abc import Callable, Collection, Iterable
from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np
from scipy import stats

from core.banco import cartera_spot as cs
from core.banco.calibracion import senal_al_azar
from core.banco.cartera_spot import Candidata
from core.campana.medir import Tramos

BLOQUE = 10
REMUESTREOS = 10_000
ALFA_KS = 0.01
DIAS_ANIO = 252
_CHUNK = 1000


# --- El contraste por bloques ------------------------------------------------------------------


@dataclass(frozen=True)
class ResultadoContraste:
    p: float
    media: float  # diferencia diaria media observada
    n: int
    bloque: int
    remuestreos: int
    semilla: int


def indices_de_bloques(
    n: int, bloque: int, remuestreos: int, rng: np.random.Generator
) -> np.ndarray:
    """Para cada remuestreo, `n` índices que son tiras de `bloque` días seguidos con el inicio al
    azar (bloques móviles); la última tira se corta en `n`."""
    tiras = -(-n // bloque)
    inicio = rng.integers(0, n - bloque + 1, (remuestreos, tiras))
    idx = (inicio[:, :, None] + np.arange(bloque)[None, None, :]).reshape(remuestreos, -1)
    out: np.ndarray = idx[:, :n]
    return out


def contraste_bloques(
    diferencia: np.ndarray,
    *,
    bloque: int = BLOQUE,
    remuestreos: int = REMUESTREOS,
    semilla: int,
) -> ResultadoContraste:
    """p-valor a una cola de «la diferencia media es mayor que 0», por bloques."""
    d = np.asarray(diferencia, float)
    n = len(d)
    if n < 2 * bloque or not np.isfinite(d).all():
        raise ValueError(
            f"hacen falta al menos {2 * bloque} días finitos para contrastar por bloques"
        )
    rng = np.random.default_rng(semilla)
    media = float(d.mean())
    centrada = d - media
    mayores = 0
    hechos = 0
    while hechos < remuestreos:
        k = min(_CHUNK, remuestreos - hechos)
        medias = centrada[indices_de_bloques(n, bloque, k, rng)].mean(axis=1)
        mayores += int((medias >= media).sum())
        hechos += k
    return ResultadoContraste(
        (1 + mayores) / (remuestreos + 1), media, n, bloque, remuestreos, semilla
    )


def contraste_cartera(
    dias_cartera: np.ndarray,
    rend_cartera: np.ndarray,
    dias_ref: np.ndarray,
    rend_ref: np.ndarray,
    *,
    bloque: int = BLOQUE,
    remuestreos: int = REMUESTREOS,
    semilla: int,
) -> ResultadoContraste:
    """La cartera contra su referencia en los días que tienen las dos."""
    _, ic, ir = np.intersect1d(dias_cartera, dias_ref, return_indices=True)
    dif = np.asarray(rend_cartera, float)[ic] - np.asarray(rend_ref, float)[ir]
    return contraste_bloques(dif, bloque=bloque, remuestreos=remuestreos, semilla=semilla)


# --- El nulo barajado y el efecto plantado -----------------------------------------------------


def nulo_barajado(
    cartera: np.ndarray, referencia: np.ndarray, semilla: int, bloque: int = BLOQUE
) -> tuple[np.ndarray, np.ndarray]:
    """Intercambia al azar (cara o cruz por tira de `bloque` días) cuál es la cartera y cuál la
    referencia. La suma de las dos no cambia; la diferencia media pasa a ser 0 en esperanza."""
    c = np.asarray(cartera, float)
    r = np.asarray(referencia, float)
    rng = np.random.default_rng(semilla)
    cambia = np.repeat(rng.random(-(-len(c) // bloque)) < 0.5, bloque)[: len(c)]
    return np.where(cambia, r, c), np.where(cambia, c, r)


def barajar_senal(real: np.ndarray, hora: np.ndarray, tramos: Tramos, semilla: int) -> np.ndarray:
    """La señal real con los mismos encendidos por hora y tramo, en otras posiciones al azar."""
    return senal_al_azar(real, hora, tramos, np.random.default_rng(semilla))


def plantar_efecto(
    rend: np.ndarray, sharpe_anual: float, *, vol: float | None = None
) -> np.ndarray:
    """Una copia de `rend` con la deriva diaria de un Sharpe anual `sharpe_anual`: constante, de
    `sharpe / √252 × vol` (la volatilidad diaria `vol`, por defecto la de `rend`). Cada día solo
    depende de sí mismo y de `vol`: dándola, nada del futuro entra en el pasado."""
    r = np.asarray(rend, float)
    v = float(np.std(r, ddof=1)) if vol is None else vol
    out: np.ndarray = r + sharpe_anual / np.sqrt(DIAS_ANIO) * v
    return out


def _par(semilla: Any, n: int, efecto: float) -> tuple[np.ndarray, np.ndarray]:
    """Cartera y referencia sintéticas: un ruido común y otro propio de cada una."""
    rng = np.random.default_rng(semilla)
    comun = rng.normal(0, 0.01, n)
    ref = comun + rng.normal(0, 0.005, n)
    car = comun + rng.normal(0, 0.005, n)
    return plantar_efecto(car, efecto), ref


def potencia(
    efectos: Iterable[float],
    *,
    repeticiones: int,
    semilla: int,
    remuestreos: int = 999,
    alfa: float = 0.05,
    n: int = 500,
) -> dict[float, float]:
    """La fracción de repeticiones en que el contraste da p < alfa, por efecto plantado (Sharpe
    anual). Con efecto 0 es el error de tipo I."""
    out: dict[float, float] = {}
    for i, e in enumerate(efectos):
        golpes = 0
        for k in range(repeticiones):
            car, ref = _par([semilla, i, k], n, e)
            p = contraste_bloques(car - ref, remuestreos=remuestreos, semilla=semilla + 7 * k).p
            golpes += p < alfa
        out[e] = golpes / repeticiones
    return out


# --- La cadena y su calibración ----------------------------------------------------------------


@dataclass(frozen=True, eq=False)
class ComponenteSintetico:
    """Una candidata con lo del descubrimiento (`candidata`) y, aparte, lo de la confirmación: sus
    rendimientos y los de su referencia (ADR-0005)."""

    candidata: Candidata
    dias_conf: np.ndarray
    rend_conf: np.ndarray
    ref_conf: np.ndarray
    plantada: bool = False

    @property
    def rend_desc(self) -> np.ndarray:
        return self.candidata.rend


def universo_sintetico(
    semilla: int,
    *,
    n_candidatas: int = 30,
    n_plantadas: int = 0,
    efecto: float = 0.0,
    dias_desc: int = 1000,
    dias_conf: int = 500,
    sigma: float = 0.01,
    ya_miradas: Collection[int] = (),
) -> list[ComponenteSintetico]:
    """`n_candidatas` componentes independientes entre sí, con una referencia que comparte su
    ruido; `efecto` (Sharpe anual) plantado en las primeras `n_plantadas`, en los dos tramos."""
    from core.banco.generador_spot import ACTIVOS

    total = dias_desc + dias_conf
    dias = np.arange(total)
    vol_comp = float(np.sqrt(sigma**2 + (sigma / 2) ** 2))
    out = []
    for k in range(n_candidatas):
        rng = np.random.default_rng([semilla, k])
        comun = rng.normal(0, sigma, total)
        comp = comun + rng.normal(0, sigma / 2, total)
        ref = comun + rng.normal(0, sigma / 2, total)
        plantada = k < n_plantadas
        if plantada:
            comp = plantar_efecto(comp, efecto, vol=vol_comp)
        lado = "largo" if (k // len(ACTIVOS)) % 2 == 0 else "corto"
        cand = Candidata.de_serie(
            f"c{k:03d}", ACTIVOS[k % len(ACTIVOS)], lado, f"f{k}",  # type: ignore[arg-type]
            dias[:dias_desc], comp[:dias_desc], np.ones(dias_desc, bool), dias_desc - 1,
            ya_mirada=k in ya_miradas,
        )  # fmt: skip
        out.append(
            ComponenteSintetico(cand, dias[dias_desc:], comp[dias_desc:], ref[dias_desc:], plantada)
        )
    return out


Fabrica = Callable[[int], list[ComponenteSintetico]]


def plantar_en_universo(
    universo: list[ComponenteSintetico], efecto: float, n_plantadas: int
) -> list[ComponenteSintetico]:
    """Una copia del universo con `efecto` (Sharpe anual, `plantar_efecto`) plantado en los
    rendimientos de los `n_plantadas` primeros componentes, en el descubrimiento y en la
    confirmación, con la volatilidad propia que cada uno tuvo **en el descubrimiento** (nada de la
    confirmación entra en lo que se planta antes). La referencia no se toca. Los originales no
    cambian: es una copia en memoria."""
    out: list[ComponenteSintetico] = []
    for k, c in enumerate(universo):
        if k >= n_plantadas:
            out.append(c)
            continue
        cand = c.candidata
        vol = cand.vol
        nueva = Candidata.de_serie(
            cand.id, cand.simbolo, cand.lado, cand.familia, cand.dias,
            plantar_efecto(cand.rend, efecto, vol=vol), cand.posicion, int(cand.dias[-1]),
            cand.filtros, cand.ya_mirada,
        )  # fmt: skip
        out.append(
            replace(
                c,
                candidata=nueva,
                rend_conf=plantar_efecto(c.rend_conf, efecto, vol=vol),
                plantada=True,
            )
        )
    return out


@dataclass
class ResultadoCadena:
    elegidas: list[Candidata]
    factores: np.ndarray
    sharpe_conf: float
    contraste: ResultadoContraste | None  # None si no se elige ninguna
    # Plan §4b: con componentes «ya mirada», el mismo contraste sin ellos (riesgo reigualado con
    # el descubrimiento); la puerta P1-a se juzga con este. None si no hay ya miradas.
    contraste_sin_ya_miradas: ResultadoContraste | None = None
    factores_sin_ya_miradas: np.ndarray | None = None
    ya_miradas: list[str] = field(default_factory=list)

    @property
    def p(self) -> float:
        return self.contraste.p if self.contraste is not None else 1.0

    @property
    def p_p1a(self) -> float:
        """El p que cuenta para la puerta P1-a: sin los «ya mirada» si los hay (si todos lo son,
        no queda nada que contraste: 1,0)."""
        if not self.ya_miradas:
            return self.p
        c = self.contraste_sin_ya_miradas
        return c.p if c is not None else 1.0


def _contrastar(
    comps: list[ComponenteSintetico], f: np.ndarray, bloque: int, remuestreos: int, semilla: int
) -> tuple[float, ResultadoContraste]:
    dc, rc = cs.combinar([(c.dias_conf, c.rend_conf) for c in comps], f)
    dr, rr = cs.combinar([(c.dias_conf, c.ref_conf) for c in comps], f)
    con = contraste_cartera(dc, rc, dr, rr, bloque=bloque, remuestreos=remuestreos, semilla=semilla)
    return cs.sharpe_anual(rc), con


def cadena(
    universo: list[ComponenteSintetico],
    *,
    vol_objetivo: float,
    remuestreos: int,
    semilla: int,
    bloque: int = BLOQUE,
    ids: list[str] | None = None,
) -> ResultadoCadena:
    """Riesgo con el descubrimiento; la cartera y su referencia en la confirmación con esos mismos
    factores, y el contraste por bloques. Lo único de la confirmación que entra es la medida
    final. Los componentes salen de la selección mecánica (`ids=None`) o de la lista dada a mano
    (`ids`, en ese orden). Si entre ellos hay «ya mirada», se calcula además el contraste sin
    ellos con la misma semilla."""
    por_id = {c.candidata.id: c for c in universo}
    if ids is None:
        elegidas = cs.seleccionar([c.candidata for c in universo])
    else:
        faltan = [i for i in ids if i not in por_id]
        if faltan:
            raise ValueError(f"componentes que no están en el universo: {', '.join(faltan)}")
        elegidas = [por_id[i].candidata for i in ids]
    if not elegidas:
        return ResultadoCadena([], np.array([]), 0.0, None)
    f = cs.riesgo_igualado(elegidas, vol_objetivo)
    sharpe, con = _contrastar([por_id[c.id] for c in elegidas], f, bloque, remuestreos, semilla)
    r = ResultadoCadena(elegidas, f, sharpe, con)
    r.ya_miradas = [c.id for c in elegidas if c.ya_mirada]
    limpias = [c for c in elegidas if not c.ya_mirada]
    if r.ya_miradas and limpias:
        r.factores_sin_ya_miradas = cs.riesgo_igualado(limpias, vol_objetivo)
        r.contraste_sin_ya_miradas = _contrastar(
            [por_id[c.id] for c in limpias], r.factores_sin_ya_miradas, bloque, remuestreos, semilla
        )[1]
    return r


@dataclass
class ResultadoSinVentaja:
    p: list[float]
    sin_cartera: int  # semillas en que no se eligió nada (no entran en el KS)
    ks_p: float

    @property
    def pasa(self) -> bool:
        return self.ks_p > ALFA_KS


def calibrar_sin_ventaja(
    *,
    semillas: Iterable[int],
    remuestreos: int = 999,
    n_candidatas: int = 30,
    dias_desc: int = 1000,
    dias_conf: int = 500,
    vol_objetivo: float = 0.01,
    fabrica: Fabrica | None = None,
) -> ResultadoSinVentaja:
    """Universos sin ventaja, una semilla cada uno: el p final tiene que salir uniforme (KS a
    `ALFA_KS`). Si no pasa, el plan manda repetir una vez con 200 semillas nuevas escritas antes.
    `fabrica(semilla)` da el universo sin ventaja de una semilla (con datos reales y señales
    barajadas, paso 9); sin ella, el sintético."""
    ps: list[float] = []
    vacias = 0
    for s in semillas:
        u = (
            fabrica(s)
            if fabrica is not None
            else universo_sintetico(
                s, n_candidatas=n_candidatas, efecto=0.0, dias_desc=dias_desc, dias_conf=dias_conf
            )
        )
        r = cadena(u, vol_objetivo=vol_objetivo, remuestreos=remuestreos, semilla=s + 1_000_003)
        if r.contraste is None:
            vacias += 1
        else:
            ps.append(r.p)
    ks = float(stats.kstest(ps, "uniform").pvalue) if ps else 0.0
    return ResultadoSinVentaja(ps, vacias, ks)


@dataclass(frozen=True)
class FilaVentaja:
    efecto: float
    elegidas_medias: float
    plantadas_elegidas_medias: float
    sharpe_medio: float  # de la cartera en la confirmación
    p_mediana: float
    detecta: float  # fracción de semillas con p < 0,01


def calibrar_con_ventaja(
    efectos: Iterable[float],
    *,
    semillas: Iterable[int],
    remuestreos: int = 999,
    n_candidatas: int = 30,
    n_plantadas: int = 10,
    dias_desc: int = 1000,
    dias_conf: int = 500,
    vol_objetivo: float = 0.01,
    fabrica: Fabrica | None = None,
) -> list[FilaVentaja]:
    """La tabla del plan §6: con `efecto` plantado en `n_plantadas` de las candidatas, cuántas
    elige la selección, cuántas de ellas son las plantadas, con qué Sharpe sale la cartera y con
    qué frecuencia el contraste la detecta. Con `fabrica`, el universo sin ventaja de cada semilla
    sale de ella y el efecto se planta con `plantar_en_universo`."""
    semillas = list(semillas)
    filas = []
    for e in efectos:
        elegidas, plantadas, sharpes, ps = [], [], [], []
        for s in semillas:
            u = (
                plantar_en_universo(fabrica(s), e, n_plantadas)
                if fabrica is not None
                else universo_sintetico(
                    s, n_candidatas=n_candidatas, n_plantadas=n_plantadas, efecto=e,
                    dias_desc=dias_desc, dias_conf=dias_conf,
                )
            )  # fmt: skip
            r = cadena(u, vol_objetivo=vol_objetivo, remuestreos=remuestreos, semilla=s + 1_000_003)
            ids_plantados = {c.candidata.id for c in u if c.plantada}
            elegidas.append(len(r.elegidas))
            plantadas.append(sum(c.id in ids_plantados for c in r.elegidas))
            sharpes.append(r.sharpe_conf)
            ps.append(r.p)
        filas.append(
            FilaVentaja(
                e, float(np.mean(elegidas)), float(np.mean(plantadas)), float(np.mean(sharpes)),
                float(np.median(ps)), float((np.array(ps) < 0.01).mean()),
            )
        )  # fmt: skip
    return filas
