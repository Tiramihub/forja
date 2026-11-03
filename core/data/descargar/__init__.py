"""Descargadores del catálogo amplio de mercados (ADR-0023, docs/datos.md).

Piezas comunes a Dukascopy y Binance:
- `Limitador`: separa las peticiones en el tiempo (un mínimo de segundos entre dos).
- `pedir`: GET con reintentos y espera creciente; 404 es «no hay datos», no un error.
- `Cache`: lo ya bajado, para reanudar sin repetir peticiones (`data_store/descargas/`).
- `comprobar_disco`: se detiene antes de llenar el disco.
"""

import contextlib
import hashlib
import os
import shutil
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

# El 400 va aquí porque Dukascopy lo da suelto: AUD-CAD del 2018-01-29 lo dio tras miles de
# peticiones buenas y la misma URL volvió a responder. Si persiste, se para igual.
ESTADOS_REINTENTABLES = {400, 408, 425, 429, 500, 502, 503, 504}
MAX_TEXTO_ERROR = 300
SIN_DATOS = b""  # lo que guarda la caché de una petición que respondió «no hay datos»


class ErrorDescarga(RuntimeError):
    """Una petición falló tras todos los reintentos."""


class SinDatos(ValueError):
    """La fuente no tiene datos del mercado en el rango pedido."""


class DiscoInsuficiente(RuntimeError):
    """Queda menos disco libre que el mínimo exigido."""


class Limitador:
    """Garantiza un intervalo mínimo entre peticiones, también entre hilos."""

    def __init__(
        self,
        intervalo_s: float,
        *,
        reloj: Callable[[], float] = time.monotonic,
        dormir: Callable[[float], None] = time.sleep,
    ) -> None:
        self.intervalo_s = intervalo_s
        self._reloj = reloj
        self._dormir = dormir
        self._cerrojo = threading.Lock()
        self._proxima = 0.0

    def esperar(self) -> None:
        with self._cerrojo:
            ahora = self._reloj()
            espera = self._proxima - ahora
            self._proxima = max(ahora, self._proxima) + self.intervalo_s
        if espera > 0:
            self._dormir(espera)


def comprobar_disco(ruta: Path, minimo_bytes: int) -> int:
    """Devuelve los bytes libres; levanta `DiscoInsuficiente` si hay menos del mínimo."""
    destino = Path(ruta)
    while not destino.exists() and destino != destino.parent:
        destino = destino.parent
    libres = shutil.disk_usage(destino).free
    if libres < minimo_bytes:
        raise DiscoInsuficiente(
            f"quedan {libres / 1e9:.1f} GB libres en {destino}; "
            f"el mínimo es {minimo_bytes / 1e9:.1f} GB"
        )
    return libres


def _texto_error(e: urllib.error.HTTPError) -> str:
    """Lo que respondió el servidor junto al error, en una línea y recortado."""
    try:
        cuerpo = e.read(MAX_TEXTO_ERROR * 4)
    except OSError, ValueError:
        return ""
    texto = " ".join(cuerpo.decode("utf-8", "replace").split())[:MAX_TEXTO_ERROR]
    return f": {texto}" if texto else ""


def pedir(
    url: str,
    *,
    cabeceras: Mapping[str, str] | None = None,
    limitador: Limitador | None = None,
    reintentos: int = 6,
    espera_base_s: float = 2.0,
    espera_maxima_s: float = 120.0,
    timeout_s: float = 30.0,
    abrir: Callable[..., Any] = urllib.request.urlopen,
    dormir: Callable[[float], None] = time.sleep,
) -> bytes | None:
    """GET de `url`. Devuelve los bytes, o `None` si el servidor dice 404 (no hay datos).

    Reintenta con espera creciente (2, 4, 8... s, con tope) los errores de red y los estados
    400/408/425/429/5xx; respeta `Retry-After`. Tras `reintentos` fallos levanta
    `ErrorDescarga`, con lo que respondió el servidor.
    """
    ultimo = "sin intentos"
    for intento in range(reintentos + 1):
        if limitador is not None:
            limitador.esperar()
        peticion = urllib.request.Request(url, headers=dict(cabeceras or {}))
        espera = min(espera_maxima_s, espera_base_s * 2**intento)
        try:
            with contextlib.closing(abrir(peticion, timeout=timeout_s)) as r:
                datos: bytes = r.read()
                return datos
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            ultimo = f"HTTP {e.code}{_texto_error(e)}"
            if e.code not in ESTADOS_REINTENTABLES:
                raise ErrorDescarga(f"{url}: {ultimo}") from e
            retry = e.headers.get("Retry-After") if e.headers else None
            if retry and retry.strip().isdigit():
                espera = min(espera_maxima_s, max(espera, float(retry)))
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            ultimo = f"{type(e).__name__}: {e}"
        if intento < reintentos:
            dormir(espera)
    raise ErrorDescarga(f"{url}: {ultimo} tras {reintentos + 1} intentos")


class Cache:
    """Ficheros descargados, uno por clave. Una escritura atómica nunca deja un fichero a
    medias. Un fichero vacío significa «el servidor respondió que no hay datos»."""

    def __init__(self, raiz: Path) -> None:
        self.raiz = Path(raiz)

    def ruta(self, clave: str) -> Path:
        return self.raiz / clave

    def leer(self, clave: str) -> bytes | None:
        """Los bytes guardados, `SIN_DATOS` si se anotó que no hay datos, o `None` si aún no
        se ha pedido."""
        ruta = self.ruta(clave)
        return ruta.read_bytes() if ruta.is_file() else None

    def escribir(self, clave: str, datos: bytes) -> Path:
        ruta = self.ruta(clave)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        tmp = ruta.with_name(f"{ruta.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        tmp.write_bytes(datos)
        tmp.replace(ruta)
        return ruta


def sha256_bytes(*trozos: bytes) -> str:
    h = hashlib.sha256()
    for t in trozos:
        h.update(t)
    return h.hexdigest()
