"""Descargador de velas M1 de Dukascopy, bid y ask (ADR-0023, docs/datos.md).

**Dos servidores, la misma información.** Se comprobó el 2026-10-29 con EUR/USD del
2024-01-02: las 1.438 barras del JSON y las del `.bi5` son idénticas en OHLC y volumen. El
JSON solo omite las barras planas sin volumen, que el `.bi5` rellena.

- `jetta` (por defecto): la API de exportación de Dukascopy, `jetta.dukascopy.com/v1`. Un
  JSON por día (`candles/minute/<código>/<BID|ASK>/<año>/<mes 1-12>/<día>`) con los
  precios en incrementos y el `multiplier` (1e-5 en EUR/USD, 1e-3 en el oro y los índices),
  que dice el divisor del precio sin suponerlo. Pide la cabecera `Referer` del widget de
  exportación.
- `datafeed`: el almacén histórico clásico, `datafeed.dukascopy.com/datafeed`. Un `.bi5` por
  día (`<símbolo>/<año>/<mes 0-11>/<día>/BID_candles_min_1.bi5`). Desde 2026-10 limita con
  429/503 y se corta; queda como alternativa. No trae divisor: se toma de los metadatos
  (`priceScale`).

**Formato `.bi5`** (comprobado contra el JSON): LZMA con registros big-endian.
- Velas, 24 bytes: `>iiiiif` = segundos desde las 00:00 UTC del día, **open, close, low,
  high** (¡en ese orden!) como enteros, volumen float32. Precio = entero / 10^escala.
- Ticks, 20 bytes: `>iiiff` = ms desde el inicio de la hora, ask, bid (enteros), volumen
  ask y bid (float32).

**Divisor.** Es 10^escala, con escala = `priceScale` de los metadatos del instrumento:
5 en los pares con 5 decimales, 3 en los JPY, el oro, los índices y las acciones, 1 en el BTC.
Con `jetta` se lee del `multiplier` de cada respuesta y se contrasta con los metadatos: si no
cuadran se detiene (`EscalaInconsistente`), porque un divisor mal puesto no da error, solo
precios falsos.

**Qué hace.** Pide por día las velas M1 de bid y de ask, las junta por hora de apertura y quita
las barras de relleno (planas y con volumen 0), como el importador del vault. Si un día
laborable no tiene velas, pide los ticks horarios y los agrega a M1. Lo ya bajado queda en la
caché y no se vuelve a pedir. `tick_volume` es el volumen de las velas bid, como en el vault.
"""

import gzip
import json
import math
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
import pyarrow as pa

from core.data.descargar import (
    SIN_DATOS,
    Cache,
    Limitador,
    SinDatos,
    comprobar_disco,
    pedir,
    sha256_bytes,
)
from core.data.formato import a_canonico
from core.data.importar import Importado

API = "https://jetta.dukascopy.com/v1"
DATAFEED = "https://datafeed.dukascopy.com/datafeed"
CABECERAS = {
    "Referer": "https://widgets.dukascopy.com/en/historical-data-export",
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/155.0.0.0 Safari/537.36"
    ),
}
BACKENDS = ("jetta", "datafeed")
MS_MINUTO = 60_000
_PRECIOS = ("open", "high", "low", "close")

_DTYPE_VELAS_BI5 = np.dtype([("t", ">i4"), ("o", ">i4"), ("c", ">i4"), ("l", ">i4"),
                             ("h", ">i4"), ("v", ">f4")])  # fmt: skip
_DTYPE_TICKS_BI5 = np.dtype([("ms", ">i4"), ("ask", ">i4"), ("bid", ">i4"),
                             ("va", ">f4"), ("vb", ">f4")])  # fmt: skip


class EscalaInconsistente(ValueError):
    """El divisor de la respuesta no coincide con los metadatos del instrumento."""


@dataclass
class Velas:
    """Velas de un lado (bid o ask). `ts` en ns UTC; precios ya divididos por el divisor."""

    ts: np.ndarray
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volumen: np.ndarray

    def __len__(self) -> int:
        return int(self.ts.shape[0])


@dataclass
class Ticks:
    """Ticks de una hora. `ts` en ms UTC; volúmenes en las unidades de las velas (millones)."""

    ts_ms: np.ndarray
    ask: np.ndarray
    bid: np.ndarray
    vol_ask: np.ndarray
    vol_bid: np.ndarray


def _vacias() -> Velas:
    f = np.empty(0, np.float64)
    return Velas(np.empty(0, np.int64), f, f, f, f, f)


def escala_de(multiplicador: float) -> int:
    """Decimales del precio a partir del `multiplier` (1e-5 -> 5). Acepta el ruido de los
    float (0.010000000000000002 -> 2)."""
    if not math.isfinite(multiplicador) or multiplicador <= 0:
        raise ValueError(f"multiplier no válido: {multiplicador}")
    escala = round(-math.log10(multiplicador))
    if not math.isclose(multiplicador, 10.0**-escala, rel_tol=1e-6):
        raise ValueError(f"el multiplier {multiplicador} no es una potencia de diez")
    return escala


# --------------------------------------------------------------------------------------
# Decodificadores
# --------------------------------------------------------------------------------------


def decodificar_velas_json(obj: dict[str, Any]) -> tuple[Velas, int]:
    """Velas de un día de la API `jetta` y la escala de sus precios."""
    n = len(obj.get("times", []))
    if n == 0:
        return _vacias(), 0
    escala = escala_de(float(obj["multiplier"]))
    m = float(obj["multiplier"])
    paso = np.cumsum(np.asarray(obj["times"], np.int64)) * int(obj["shift"])
    ts_ms = int(obj["timestamp"]) + paso
    d = 10**escala

    def serie(base: str, deltas: str) -> np.ndarray:
        enteros = round(float(obj[base]) / m) + np.cumsum(np.asarray(obj[deltas], np.int64))
        return np.asarray(enteros / d, np.float64)

    return (
        Velas(
            ts_ms * 10**6,
            serie("open", "opens"),
            serie("high", "highs"),
            serie("low", "lows"),
            serie("close", "closes"),
            np.asarray(obj["volumes"], np.float64),
        ),
        escala,
    )


def decodificar_velas_bi5(datos: bytes, dia: date, escala: int) -> Velas:
    """Velas de un fichero diario `BID|ASK_candles_min_1.bi5` (bytes LZMA tal como bajan)."""
    if not datos:
        return _vacias()
    import lzma

    crudo = lzma.decompress(datos)
    if len(crudo) % _DTYPE_VELAS_BI5.itemsize:
        raise ValueError(f"fichero de velas con {len(crudo)} bytes: no es múltiplo de 24")
    r = np.frombuffer(crudo, _DTYPE_VELAS_BI5)
    inicio = int(datetime(dia.year, dia.month, dia.day, tzinfo=UTC).timestamp())
    ts = (inicio + r["t"].astype(np.int64)) * 10**9
    d = 10.0**escala
    return Velas(
        ts,
        r["o"] / d,
        r["h"] / d,
        r["l"] / d,
        r["c"] / d,
        r["v"].astype(np.float64),
    )


def decodificar_ticks_json(obj: dict[str, Any]) -> tuple[Ticks, int]:
    n = len(obj.get("times", []))
    if n == 0:
        f = np.empty(0, np.float64)
        return Ticks(np.empty(0, np.int64), f, f, f, f), 0
    m = float(obj["multiplier"])
    escala = escala_de(m)
    d = 10**escala
    ts = int(obj["timestamp"]) + np.cumsum(np.asarray(obj["times"], np.int64))
    ask = round(float(obj["ask"]) / m) + np.cumsum(np.asarray(obj["asks"], np.int64))
    bid = round(float(obj["bid"]) / m) + np.cumsum(np.asarray(obj["bids"], np.int64))
    return (
        Ticks(
            ts,
            np.asarray(ask / d, np.float64),
            np.asarray(bid / d, np.float64),
            np.asarray(obj["askVolumes"], np.float64) / 1e6,
            np.asarray(obj["bidVolumes"], np.float64) / 1e6,
        ),
        escala,
    )


def decodificar_ticks_bi5(datos: bytes, hora: datetime, escala: int) -> Ticks:
    """Ticks de un fichero horario `<HH>h_ticks.bi5`."""
    if not datos:
        f = np.empty(0, np.float64)
        return Ticks(np.empty(0, np.int64), f, f, f, f)
    import lzma

    crudo = lzma.decompress(datos)
    if len(crudo) % _DTYPE_TICKS_BI5.itemsize:
        raise ValueError(f"fichero de ticks con {len(crudo)} bytes: no es múltiplo de 20")
    r = np.frombuffer(crudo, _DTYPE_TICKS_BI5)
    d = 10.0**escala
    return Ticks(
        int(hora.timestamp() * 1000) + r["ms"].astype(np.int64),
        r["ask"] / d,
        r["bid"] / d,
        r["va"].astype(np.float64),
        r["vb"].astype(np.float64),
    )


def agregar_ticks_m1(ts_ms: np.ndarray, precio: np.ndarray, volumen: np.ndarray) -> Velas:
    """Ticks de un lado -> velas M1 (apertura = primer tick del minuto, cierre = el último).
    Los minutos sin ticks no generan barra."""
    if ts_ms.size == 0:
        return _vacias()
    orden = np.argsort(ts_ms, kind="stable")
    ts_ms, precio, volumen = ts_ms[orden], precio[orden], volumen[orden]
    minuto = ts_ms // MS_MINUTO
    ini = np.concatenate(([0], np.flatnonzero(np.diff(minuto)) + 1))
    fin = np.concatenate((ini[1:], [ts_ms.size])) - 1
    return Velas(
        minuto[ini] * MS_MINUTO * 10**6,
        precio[ini],
        np.maximum.reduceat(precio, ini),
        np.minimum.reduceat(precio, ini),
        precio[fin],
        np.add.reduceat(volumen, ini),
    )


# --------------------------------------------------------------------------------------
# Metadatos
# --------------------------------------------------------------------------------------


def _json_gz(datos: bytes) -> dict[str, Any]:
    cargado: dict[str, Any] = json.loads(gzip.decompress(datos))
    return cargado


def metadatos_instrumento(
    codigo: str,
    cache: Cache,
    *,
    limitador: Limitador | None = None,
    abrir: Callable[..., Any] = urllib.request.urlopen,
    refrescar: bool = False,
) -> dict[str, Any]:
    """Detalle del instrumento (`priceScale`, `pipValue`, `groupCode`, `histories`...)."""
    clave = f"dukascopy/metadatos/{codigo}.json.gz"
    guardado = None if refrescar else cache.leer(clave)
    if guardado:
        return _json_gz(guardado)
    datos = pedir(f"{API}/instruments/{codigo}", cabeceras=CABECERAS, limitador=limitador,
                  abrir=abrir)  # fmt: skip
    if datos is None:
        raise KeyError(f"Dukascopy no conoce el instrumento {codigo}")
    cache.escribir(clave, gzip.compress(datos))
    cargado: dict[str, Any] = json.loads(datos)
    cargado.pop("holidays", None)
    return cargado


def primer_dia_m1(meta: dict[str, Any]) -> date:
    """Primer día con velas M1. Dukascopy pone 2000-01-01 cuando no hay dato real; entonces
    manda el primer tick."""
    desde = {h["period"]: int(h["from"]) for h in meta.get("histories", [])}
    ms = desde.get("MINUTE", desde.get("TICK", 0))
    if datetime.fromtimestamp(ms / 1000, UTC).year <= 2000 and "TICK" in desde:
        ms = desde["TICK"]
    return datetime.fromtimestamp(ms / 1000, UTC).date()


# --------------------------------------------------------------------------------------
# Descarga
# --------------------------------------------------------------------------------------


@dataclass
class Opciones:
    backend: str = "jetta"
    hilos: int = 4
    intervalo_s: float = 0.1
    reintentos: int = 6
    espera_base_s: float = 2.0
    ticks_si_faltan: bool = True
    minimo_disco_bytes: int = 20 * 10**9
    # Dukascopy no cotiza el sábado salvo en cripto: ahorra una petición por semana y lado.
    saltar_sabados: bool = True
    descargar_ask: bool = True


@dataclass
class _Dia:
    dia: date
    bid: Velas | None
    ask: Velas | None
    huella: str
    por_ticks: bool = False
    peticiones: int = 0


class Descargador:
    def __init__(
        self,
        codigo: str,
        cache_raiz: Path,
        *,
        escala_esperada: int | None,
        opciones: Opciones | None = None,
        abrir: Callable[..., Any] = urllib.request.urlopen,
        dormir: Callable[[float], None] | None = None,
        hoy: date | None = None,
    ) -> None:
        self.codigo = codigo
        self.cache = Cache(cache_raiz)
        self.opc = opciones or Opciones()
        if self.opc.backend not in BACKENDS:
            raise ValueError(f"backend desconocido: {self.opc.backend} (usa {BACKENDS})")
        self.escala_esperada = escala_esperada
        self._abrir = abrir
        self._limitador = Limitador(self.opc.intervalo_s)
        self._dormir = dormir
        self._hoy = hoy or datetime.now(UTC).date()
        self.escala_vista: int | None = None

    # --- peticiones y caché ----------------------------------------------------------

    def _a_cache(self, datos: bytes) -> bytes:
        return gzip.compress(datos) if self.opc.backend == "jetta" else datos

    def _de_cache(self, almacenado: bytes) -> bytes:
        return gzip.decompress(almacenado) if self.opc.backend == "jetta" else almacenado

    def _pedir(self, url: str, clave: str, dia: date) -> bytes | None:
        """Datos crudos de `url`, o `None` si no hay. Usa la caché y anota en ella los 404.
        Los días sin cerrar no se guardan: cambiarán."""
        if (guardado := self.cache.leer(clave)) is not None:
            return self._de_cache(guardado) if guardado else None
        kw: dict[str, Any] = {}
        if self._dormir is not None:
            kw["dormir"] = self._dormir
        datos = pedir(
            url,
            cabeceras=CABECERAS if self.opc.backend == "jetta" else {"User-Agent": "Mozilla/5.0"},
            limitador=self._limitador,
            reintentos=self.opc.reintentos,
            espera_base_s=self.opc.espera_base_s,
            abrir=self._abrir,
            **kw,
        )
        if dia < self._hoy:
            self.cache.escribir(clave, self._a_cache(datos) if datos else SIN_DATOS)
        return datos or None

    # --- una jornada -----------------------------------------------------------------

    def _url_velas(self, dia: date, lado: str) -> str:
        if self.opc.backend == "jetta":
            return f"{API}/candles/minute/{self.codigo}/{lado}/{dia.year}/{dia.month}/{dia.day}"
        simbolo = self.codigo.replace("-", "").replace("/", "")
        return (
            f"{DATAFEED}/{simbolo}/{dia.year}/{dia.month - 1:02d}/{dia.day:02d}/"
            f"{lado}_candles_min_1.bi5"
        )

    def _clave_velas(self, dia: date, lado: str) -> str:
        ext = "json.gz" if self.opc.backend == "jetta" else "bi5"
        return f"dukascopy/{self.opc.backend}/{self.codigo}/{dia:%Y/%m}/{dia:%d}_{lado}.{ext}"

    def _url_ticks(self, dia: date, hora: int) -> str:
        if self.opc.backend == "jetta":
            return f"{API}/ticks/{self.codigo}/{dia.year}/{dia.month}/{dia.day}/{hora}"
        simbolo = self.codigo.replace("-", "").replace("/", "")
        ruta = f"{simbolo}/{dia.year}/{dia.month - 1:02d}/{dia.day:02d}"
        return f"{DATAFEED}/{ruta}/{hora:02d}h_ticks.bi5"

    def _clave_ticks(self, dia: date, hora: int) -> str:
        ext = "json.gz" if self.opc.backend == "jetta" else "bi5"
        base = f"dukascopy/{self.opc.backend}/{self.codigo}/{dia:%Y/%m}"
        return f"{base}/ticks/{dia:%d}_{hora:02d}.{ext}"

    def _comprobar_escala(self, escala: int) -> None:
        if self.escala_esperada is not None and escala != self.escala_esperada:
            raise EscalaInconsistente(
                f"{self.codigo}: la respuesta usa {escala} decimales y los metadatos "
                f"dicen {self.escala_esperada}. No se sigue: los precios saldrían falsos."
            )
        self.escala_vista = escala

    def _velas_lado(self, dia: date, lado: str) -> tuple[Velas | None, bytes]:
        crudo = self._pedir(self._url_velas(dia, lado), self._clave_velas(dia, lado), dia)
        if not crudo:
            return None, b""
        if self.opc.backend == "jetta":
            velas, escala = decodificar_velas_json(json.loads(crudo))
            if len(velas):
                self._comprobar_escala(escala)
        else:
            escala = self.escala_esperada if self.escala_esperada is not None else 5
            velas = decodificar_velas_bi5(crudo, dia, escala)
            self.escala_vista = escala
        return (velas if len(velas) else None), crudo

    def _ticks_hora(self, dia: date, hora: int) -> tuple[Ticks | None, bytes]:
        crudo = self._pedir(self._url_ticks(dia, hora), self._clave_ticks(dia, hora), dia)
        if not crudo:
            return None, b""
        if self.opc.backend == "jetta":
            ticks, escala = decodificar_ticks_json(json.loads(crudo))
            if ticks.ts_ms.size:
                self._comprobar_escala(escala)
        else:
            inicio = datetime(dia.year, dia.month, dia.day, hora, tzinfo=UTC)
            escala = self.escala_esperada if self.escala_esperada is not None else 5
            ticks = decodificar_ticks_bi5(crudo, inicio, escala)
        return (ticks if ticks.ts_ms.size else None), crudo

    def _dia_por_ticks(self, dia: date) -> tuple[Velas | None, Velas | None, bytes]:
        """Velas M1 de bid y ask agregadas desde los ticks. Empieza por la hora 12: si no hay
        ticks a mediodía se da el día por cerrado (festivo) con una sola petición."""
        sondeo, crudo_12 = self._ticks_hora(dia, 12)
        if sondeo is None:
            return None, None, b""
        trozos: list[Ticks] = []
        huellas = b""
        for hora in range(24):
            t, crudo = (sondeo, crudo_12) if hora == 12 else self._ticks_hora(dia, hora)
            if t is not None:
                trozos.append(t)
                huellas += crudo
        ts = np.concatenate([t.ts_ms for t in trozos])
        bid = agregar_ticks_m1(ts, np.concatenate([t.bid for t in trozos]),
                               np.concatenate([t.vol_bid for t in trozos]))  # fmt: skip
        ask = agregar_ticks_m1(ts, np.concatenate([t.ask for t in trozos]),
                               np.concatenate([t.vol_ask for t in trozos]))  # fmt: skip
        return bid, ask, huellas

    def bajar_dia(self, dia: date) -> _Dia:
        bid, crudo_b = self._velas_lado(dia, "BID")
        ask, crudo_a = (None, b"")
        if self.opc.descargar_ask and bid is not None:
            ask, crudo_a = self._velas_lado(dia, "ASK")
        huella = sha256_bytes(crudo_b, crudo_a)
        por_ticks = False
        if bid is None and self.opc.ticks_si_faltan and dia.weekday() < 5:
            bid, ask, crudo_t = self._dia_por_ticks(dia)
            por_ticks = bid is not None
            huella = sha256_bytes(crudo_t)
        return _Dia(dia, bid, ask, huella, por_ticks)

    # --- el rango --------------------------------------------------------------------

    def dias(self, desde: date, hasta: date) -> list[date]:
        """Días [desde, hasta) a pedir, sin el día en curso (incompleto)."""
        tope = min(hasta, self._hoy)
        lista = []
        d = desde
        while d < tope:
            if not (self.opc.saltar_sabados and d.weekday() == 5):
                lista.append(d)
            d += timedelta(days=1)
        return lista

    def descargar(
        self,
        desde: date,
        hasta: date,
        *,
        progreso: Callable[[int, int], None] | None = None,
    ) -> Importado:
        lista = self.dias(desde, hasta)
        if not lista:
            raise ValueError(f"no hay días que descargar entre {desde} y {hasta}")
        comprobar_disco(self.cache.raiz, self.opc.minimo_disco_bytes)
        resultados: list[_Dia] = []
        with ThreadPoolExecutor(max_workers=max(1, self.opc.hilos)) as pool:
            for i, r in enumerate(pool.map(self.bajar_dia, lista), start=1):
                resultados.append(r)
                if i % 200 == 0:
                    comprobar_disco(self.cache.raiz, self.opc.minimo_disco_bytes)
                if progreso is not None:
                    progreso(i, len(lista))
        return construir(resultados, self.codigo, self.opc.backend, self.escala_vista)


def construir(dias: list[_Dia], codigo: str, backend: str, escala: int | None) -> Importado:
    """Junta las jornadas en una tabla canónica M1 (bid + ask), sin barras de relleno."""
    con_datos = [d for d in dias if d.bid is not None]
    if not con_datos:
        raise SinDatos(f"Dukascopy no devolvió velas de {codigo} en el rango pedido")

    def frame(trozos: list[Velas], prefijo: str) -> pl.DataFrame:
        return pl.DataFrame(
            {
                "ts": np.concatenate([v.ts for v in trozos]),
                **{
                    f"{prefijo}{c}": np.concatenate([getattr(v, c) for v in trozos])
                    for c in _PRECIOS
                },
                f"{prefijo}volumen": np.concatenate([v.volumen for v in trozos]),
            }
        )

    bid = frame([d.bid for d in con_datos if d.bid is not None], "")
    bid = bid.unique(subset="ts", keep="first", maintain_order=True).sort("ts")
    con_ask = [d.ask for d in con_datos if d.ask is not None]
    if con_ask:
        ask = frame(con_ask, "ask_").drop("ask_volumen")
        ask = ask.unique(subset="ts", keep="first", maintain_order=True)
        bid = bid.join(ask, on="ts", how="left")
    else:
        bid = bid.with_columns(*(pl.lit(None, pl.Float64).alias(f"ask_{c}") for c in _PRECIOS))
    plana = (pl.col("open") == pl.col("high")) & (pl.col("high") == pl.col("low"))
    plana = plana & (pl.col("low") == pl.col("close")) & (pl.col("volumen") == 0)
    n_relleno = int(bid.select(plana.sum()).item())
    bid = bid.filter(~plana)
    sin_ask = int(bid["ask_open"].null_count())

    tabla = pa.table(
        {
            "ts": pa.array(bid["ts"].to_numpy(), pa.int64()),
            **{c: pa.array(bid[c].to_numpy(), pa.float64()) for c in _PRECIOS},
            **{f"ask_{c}": pa.array(bid[f"ask_{c}"].to_list(), pa.float64()) for c in _PRECIOS},
            "tick_volume": pa.array(bid["volumen"].to_numpy(), pa.float64()),
        }
    )
    # Una huella por mes, no por día: el manifiesto no debe llevar decenas de miles de líneas.
    meses: dict[str, list[str]] = {}
    for d in dias:
        meses.setdefault(f"{d.dia:%Y-%m}", []).append(d.huella)
    origen = [
        (f"dukascopy:{backend}:{codigo}/{mes}", sha256_bytes(*(h.encode() for h in hs)))
        for mes, hs in sorted(meses.items())
    ]
    informe = {
        "fuente": "dukascopy",
        "backend": backend,
        "codigo": codigo,
        "escala_decimales": escala,
        "dias_pedidos": len(dias),
        "dias_con_datos": len(con_datos),
        "dias_sin_datos": len(dias) - len(con_datos),
        "dias_por_ticks": sum(1 for d in dias if d.por_ticks),
        "barras_relleno_eliminadas": n_relleno,
        "barras_sin_ask": sin_ask,
    }
    return Importado(a_canonico(tabla), origen, informe)
