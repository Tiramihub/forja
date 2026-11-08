"""Clasificador de regímenes de 7 estados por reglas (§10, ADR-0019; plan de la Fase 5, §1 y
respuesta 1).

Cada barra se etiqueta **solo con el pasado** (la prueba de causalidad lo comprueba como el
lookahead de los nodos). Por orden de prioridad:

1. **Choque:** el rango verdadero de la barra supera al menos al `choque_cuantil` de los de las
   `ventana_choque` barras anteriores. Es un evento: no espera a la persistencia.
2. **Tendencia alcista o bajista:** ADX ≥ `adx_umbral` y la pendiente de la EMA, medida en ATR por
   barra sobre `pendiente_barras`, de al menos `pendiente_umbral` en valor absoluto.
3. Sin tendencia, por el **Hurst móvil** (R/S corregido de Anis-Lloyd-Peters, como
   `core/metrics/hurst.py`) de los últimos `ventana_hurst` retornos logarítmicos:
   - **reversivo** si H < `h_reversivo`;
   - **paseo aleatorio** si H está entre `h_reversivo` y `h_tendencial`;
   - si H > `h_tendencial`, **rango tranquilo** o **rango volátil** según el percentil del ATR
     actual entre los de las últimas `ventana_atr` barras (por debajo o por encima de la mitad).

**Persistencia con memoria finita:** el estado de la barra t es el de la racha más reciente de al
menos `persistencia` barras seguidas con el mismo estado bruto, buscada en las últimas
`ventana_persistencia` barras; si no hay ninguna, el bruto de t. Así el EA lo calcula igual con las
barras que tiene (como el Supertrend, ADR-0038). El choque se impone en su barra.

Los percentiles se cuentan (cuántos valores de la ventana quedan por debajo), sin interpolar: el EA
hace la misma cuenta. La EMA, el ATR y el ADX son los de MT5.
"""

import math
from dataclasses import asdict, dataclass

import numpy as np
from numba import njit

from core.indicators import medias, tendencia, volatilidad
from core.metrics.hurst import rs_esperado

ESTADOS = (
    "tendencia_alcista",
    "tendencia_bajista",
    "rango_tranquilo",
    "rango_volatil",
    "choque",
    "reversivo",
    "paseo_aleatorio",
)
NOMBRE_ESTADO = {
    "tendencia_alcista": "Tendencia alcista",
    "tendencia_bajista": "Tendencia bajista",
    "rango_tranquilo": "Rango tranquilo",
    "rango_volatil": "Rango volátil",
    "choque": "Choque",
    "reversivo": "Reversivo",
    "paseo_aleatorio": "Paseo aleatorio",
}
ALCISTA, BAJISTA, TRANQUILO, VOLATIL, CHOQUE, REVERSIVO, PASEO = range(7)
SIN_DATOS = -1


@dataclass(frozen=True)
class ConfigRegimen:
    ema: int = 50
    atr: int = 14
    adx: int = 14
    adx_umbral: float = 25.0
    pendiente_barras: int = 10
    pendiente_umbral: float = 0.05  # en ATR por barra
    ventana_atr: int = 252
    ventana_choque: int = 500
    choque_cuantil: float = 0.99
    ventana_hurst: int = 256
    h_reversivo: float = 0.45
    h_tendencial: float = 0.55
    persistencia: int = 3
    ventana_persistencia: int = 200

    def calentamiento(self) -> int:
        """Barras antes de la primera etiqueta: la ventana más larga de las que se miran."""
        return max(self.ventana_choque + 1, self.ventana_atr + self.atr, self.ventana_hurst + 1,
                   self.ema + self.pendiente_barras) + self.ventana_persistencia  # fmt: skip


def tamanos_hurst(ventana: int) -> np.ndarray:
    """Tamaños de bloque del Hurst móvil: escala geométrica de 8 a la cuarta parte de la ventana."""
    maximo = ventana // 4
    return np.unique(np.geomspace(8, maximo, 7).astype(np.int64))


@njit(cache=True)
def _hurst_movil(r: np.ndarray, ventana: int, tamanos: np.ndarray, log_e: np.ndarray) -> np.ndarray:
    n = r.shape[0]
    out = np.full(n, np.nan)
    m = tamanos.shape[0]
    lx = np.log(tamanos.astype(np.float64))
    for t in range(ventana - 1, n):
        ok = True
        for i in range(t - ventana + 1, t + 1):
            if not np.isfinite(r[i]):
                ok = False
                break
        if not ok:
            continue
        ly = np.empty(m)
        valido = True
        for j in range(m):
            b = tamanos[j]
            k = ventana // b
            inicio = t + 1 - k * b  # los bloques más recientes
            suma = 0.0
            cuenta = 0
            for q in range(k):
                a = inicio + q * b
                media = 0.0
                for i in range(a, a + b):
                    media += r[i]
                media /= b
                acum = 0.0
                mx = 0.0
                mn = 0.0
                var = 0.0
                for i in range(a, a + b):
                    d = r[i] - media
                    acum += d
                    if acum > mx:
                        mx = acum
                    if acum < mn:
                        mn = acum
                    var += d * d
                s = math.sqrt(var / b)
                if s > 0.0:
                    suma += (mx - mn) / s
                    cuenta += 1
            if cuenta == 0:
                valido = False
                break
            ly[j] = math.log(suma / cuenta) - log_e[j]
        if not valido:
            continue
        # Pendiente por mínimos cuadrados de (log n, log R/S − log E[R/S]).
        mxv = 0.0
        myv = 0.0
        for j in range(m):
            mxv += lx[j]
            myv += ly[j]
        mxv /= m
        myv /= m
        num = 0.0
        den = 0.0
        for j in range(m):
            num += (lx[j] - mxv) * (ly[j] - myv)
            den += (lx[j] - mxv) * (lx[j] - mxv)
        out[t] = 0.5 + num / den
    return out


@njit(cache=True)
def _cuenta_debajo(x: np.ndarray, ventana: int, incluir_actual: bool) -> np.ndarray:
    """Por barra: cuántos de la ventana quedan estrictamente por debajo del valor actual (con
    `incluir_actual`, la ventana acaba en t; si no, en t − 1). −1 si falta algún dato."""
    n = x.shape[0]
    out = np.full(n, -1, np.int64)
    fin_rel = 0 if incluir_actual else 1
    for t in range(n):
        ini = t - ventana + 1 - fin_rel
        fin = t - fin_rel
        if ini < 0 or not np.isfinite(x[t]):
            continue
        c = 0
        ok = True
        for i in range(ini, fin + 1):
            if not np.isfinite(x[i]):
                ok = False
                break
            if x[i] < x[t]:
                c += 1
        if ok:
            out[t] = c
    return out


@njit(cache=True)
def _persistir(bruto: np.ndarray, persistencia: int, ventana: int) -> np.ndarray:
    n = bruto.shape[0]
    out = np.full(n, -1, np.int64)
    for t in range(n):
        b = bruto[t]
        if b == 4 or b < 0:  # el choque y la falta de datos se imponen
            out[t] = b
            continue
        out[t] = b
        racha = 0
        previo = -2
        lim = max(0, t - ventana + 1)
        # La racha más reciente de al menos `persistencia` barras con el mismo estado (sin choques).
        for i in range(t, lim - 1, -1):
            s = bruto[i]
            if s < 0:
                break
            if s == 4:
                racha = 0
                previo = -2
                continue
            if s == previo:
                racha += 1
            else:
                previo = s
                racha = 1
            if racha >= persistencia:
                out[t] = s
                break
    return out


@dataclass(frozen=True)
class Componentes:
    ema: np.ndarray
    atr: np.ndarray
    adx: np.ndarray
    pendiente: np.ndarray
    hurst: np.ndarray
    atr_debajo: np.ndarray  # cuántos ATR de la ventana quedan por debajo del actual
    tr_debajo: np.ndarray  # cuántos rangos verdaderos anteriores quedan por debajo del actual
    bruto: np.ndarray
    estado: np.ndarray


def clasificar(
    h: np.ndarray, lo: np.ndarray, c: np.ndarray, cfg: ConfigRegimen | None = None
) -> Componentes:
    """El estado de cada barra (−1 sin datos) y todo lo que lo decide."""
    cfg = cfg or ConfigRegimen()
    h, lo, c = (np.asarray(v, np.float64) for v in (h, lo, c))
    n = len(c)
    e = medias.ema(c, cfg.ema)
    a = volatilidad.atr(h, lo, c, cfg.atr)
    _, _, adx = tendencia.adx(h, lo, c, cfg.adx)
    k = cfg.pendiente_barras
    pendiente = np.full(n, np.nan)
    if n > k:
        with np.errstate(invalid="ignore", divide="ignore"):
            pendiente[k:] = (e[k:] - e[:-k]) / (k * a[k:])
    with np.errstate(invalid="ignore", divide="ignore"):
        r = np.r_[np.nan, np.diff(np.log(np.where(c > 0, c, np.nan)))]
    tam = tamanos_hurst(cfg.ventana_hurst)
    log_e = np.log([rs_esperado(int(b)) for b in tam])
    hu = _hurst_movil(r, cfg.ventana_hurst, tam, log_e)
    tr = volatilidad.rango_verdadero(h, lo, c)
    atr_debajo = _cuenta_debajo(a, cfg.ventana_atr, True)
    tr_debajo = _cuenta_debajo(tr, cfg.ventana_choque, False)
    minimo_choque = math.ceil(cfg.choque_cuantil * cfg.ventana_choque)

    bruto = np.full(n, SIN_DATOS, np.int64)
    listo = (
        np.isfinite(pendiente) & np.isfinite(adx) & np.isfinite(hu)
        & (atr_debajo >= 0) & (tr_debajo >= 0)
    )  # fmt: skip
    fuerte = np.abs(np.nan_to_num(pendiente)) >= cfg.pendiente_umbral
    tendencia_ok = (adx >= cfg.adx_umbral) & fuerte
    for t in np.flatnonzero(listo):
        if tr_debajo[t] >= minimo_choque:
            bruto[t] = CHOQUE
        elif tendencia_ok[t]:
            bruto[t] = ALCISTA if pendiente[t] > 0 else BAJISTA
        elif hu[t] < cfg.h_reversivo:
            bruto[t] = REVERSIVO
        elif hu[t] <= cfg.h_tendencial:
            bruto[t] = PASEO
        else:
            # Por debajo de la mitad de la ventana, tranquilo; si no, volátil.
            bruto[t] = TRANQUILO if 2 * atr_debajo[t] < cfg.ventana_atr else VOLATIL
    estado = _persistir(bruto, cfg.persistencia, cfg.ventana_persistencia)
    return Componentes(e, a, adx, pendiente, hu, atr_debajo, tr_debajo, bruto, estado)


def config_dict(cfg: ConfigRegimen) -> dict[str, float]:
    return {k: float(v) for k, v in asdict(cfg).items()}
