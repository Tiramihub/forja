"""Descargador de klines M1 de data.binance.vision (ADR-0023).

Un ZIP por par y mes: `data/spot/monthly/klines/<PAR>/1m/<PAR>-1m-<AAAA-MM>.zip`, con su
`.CHECKSUM` (sha256), que se comprueba antes de aceptar el fichero. Se descargan solo los
meses cerrados. Un mes que el servidor no tiene (el par aún no existía o ya no cotiza) se
anota en la caché como vacío y no se vuelve a pedir.

El resultado pasa por `core/data/importar/binance.py`, el mismo importador de los ZIP
locales: la hora en ms o µs se detecta sola. Binance no da ask ni spread, así que el motor
necesitará un spread fijo para estos datos (docs/datos.md).
"""

import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from core.data.descargar import (
    SIN_DATOS,
    Cache,
    ErrorDescarga,
    Limitador,
    SinDatos,
    comprobar_disco,
    pedir,
    sha256_bytes,
)
from core.data.importar import Importado
from core.data.importar import binance as importador

RAIZ = "https://data.binance.vision/data/spot/monthly/klines"
PRIMER_MES = date(2017, 8, 1)  # Binance abrió en julio de 2017


@dataclass
class Opciones:
    hilos: int = 3
    intervalo_s: float = 0.2
    reintentos: int = 6
    espera_base_s: float = 2.0
    minimo_disco_bytes: int = 20 * 10**9
    intervalo: str = "1m"


def meses(desde: date, hasta: date) -> list[date]:
    """Primer día de cada mes entre `desde` y `hasta` (exclusivo)."""
    resultado = []
    a, m = desde.year, desde.month
    while date(a, m, 1) < hasta:
        resultado.append(date(a, m, 1))
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    return resultado


def _primer_dia_mes_actual(hoy: date) -> date:
    return date(hoy.year, hoy.month, 1)


class Descargador:
    def __init__(
        self,
        simbolo: str,
        cache_raiz: Path,
        *,
        opciones: Opciones | None = None,
        abrir: Callable[..., Any] = urllib.request.urlopen,
        dormir: Callable[[float], None] | None = None,
        hoy: date | None = None,
    ) -> None:
        self.simbolo = simbolo.upper()
        self.cache = Cache(cache_raiz)
        self.opc = opciones or Opciones()
        self._abrir = abrir
        self._dormir = dormir
        self._limitador = Limitador(self.opc.intervalo_s)
        self._hoy = hoy or datetime.now(UTC).date()

    def _nombre(self, mes: date) -> str:
        return f"{self.simbolo}-{self.opc.intervalo}-{mes:%Y-%m}.zip"

    def _clave(self, mes: date) -> str:
        return f"binance/{self.simbolo}/{self.opc.intervalo}/{self._nombre(mes)}"

    def _get(self, url: str) -> bytes | None:
        kw: dict[str, Any] = {}
        if self._dormir is not None:
            kw["dormir"] = self._dormir
        return pedir(
            url,
            limitador=self._limitador,
            reintentos=self.opc.reintentos,
            espera_base_s=self.opc.espera_base_s,
            abrir=self._abrir,
            **kw,
        )

    def bajar_mes(self, mes: date) -> Path | None:
        """Ruta del ZIP del mes en la caché, o `None` si Binance no lo tiene."""
        clave = self._clave(mes)
        guardado = self.cache.leer(clave)
        if guardado is not None:
            return self.cache.ruta(clave) if guardado else None
        url = f"{RAIZ}/{self.simbolo}/{self.opc.intervalo}/{self._nombre(mes)}"
        datos = self._get(url)
        if datos is None:
            self.cache.escribir(clave, SIN_DATOS)
            return None
        esperado = self._get(url + ".CHECKSUM")
        if esperado is None:
            raise ErrorDescarga(f"{url}: el fichero existe pero no tiene .CHECKSUM")
        suma = esperado.split()[0].decode()
        if sha256_bytes(datos) != suma:
            raise ErrorDescarga(f"{url}: el sha256 del fichero no coincide con el .CHECKSUM")
        return self.cache.escribir(clave, datos)

    def descargar(
        self,
        desde: date,
        hasta: date,
        *,
        progreso: Callable[[int, int], None] | None = None,
    ) -> Importado:
        """Klines de los meses cerrados entre `desde` y `hasta` (exclusivo)."""
        tope = min(hasta, _primer_dia_mes_actual(self._hoy))
        lista = meses(max(desde, PRIMER_MES), tope)
        if not lista:
            raise ValueError(f"no hay meses cerrados entre {desde} y {hasta}")
        comprobar_disco(self.cache.raiz, self.opc.minimo_disco_bytes)
        rutas: list[Path] = []
        with ThreadPoolExecutor(max_workers=max(1, self.opc.hilos)) as pool:
            for i, ruta in enumerate(pool.map(self.bajar_mes, lista), start=1):
                if ruta is not None:
                    rutas.append(ruta)
                if progreso is not None:
                    progreso(i, len(lista))
        if not rutas:
            raise SinDatos(f"Binance no tiene klines de {self.simbolo} en el rango pedido")
        r = importador.importar(rutas)
        r.informe.update(
            {
                "meses_pedidos": len(lista),
                "meses_con_datos": len(rutas),
                "meses_sin_datos": len(lista) - len(rutas),
            }
        )
        return r
