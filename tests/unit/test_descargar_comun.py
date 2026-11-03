"""Piezas comunes de los descargadores: límite de velocidad, reintentos, caché y disco."""

import io
import urllib.error
from email.message import Message
from pathlib import Path
from typing import Any

import pytest

from core.data.descargar import (
    SIN_DATOS,
    Cache,
    DiscoInsuficiente,
    ErrorDescarga,
    Limitador,
    comprobar_disco,
    pedir,
    sha256_bytes,
)


class Respuesta:
    def __init__(self, datos: bytes) -> None:
        self._datos = datos

    def read(self) -> bytes:
        return self._datos

    def close(self) -> None:
        pass


def servidor(*guion: Any) -> tuple[Any, list[str]]:
    """Un `urlopen` falso: cada llamada consume un elemento del guion. Un entero es un
    estado HTTP de error; bytes, una respuesta buena; una excepción se lanza tal cual."""
    llamadas: list[str] = []
    cola = list(guion)

    def abrir(peticion: Any, timeout: float = 0) -> Respuesta:
        llamadas.append(peticion.full_url)
        paso = cola.pop(0)
        if isinstance(paso, Exception):
            raise paso
        if isinstance(paso, int):
            cabeceras = Message()
            raise urllib.error.HTTPError(peticion.full_url, paso, "x", cabeceras, io.BytesIO())
        return Respuesta(paso)

    return abrir, llamadas


def error_http(
    codigo: int, retry_after: str | None = None, cuerpo: bytes = b""
) -> urllib.error.HTTPError:
    cabeceras = Message()
    if retry_after:
        cabeceras["Retry-After"] = retry_after
    return urllib.error.HTTPError("http://x", codigo, "x", cabeceras, io.BytesIO(cuerpo))


def test_limitador_separa_las_peticiones() -> None:
    t = [0.0]
    dormidos: list[float] = []

    def dormir(s: float) -> None:
        dormidos.append(s)
        t[0] += s

    lim = Limitador(0.5, reloj=lambda: t[0], dormir=dormir)
    lim.esperar()  # la primera sale sin espera
    lim.esperar()
    lim.esperar()
    assert dormidos == [0.5, 0.5]
    t[0] += 10.0  # tras una pausa larga no se acumulan esperas
    lim.esperar()
    assert dormidos == [0.5, 0.5]


def test_pedir_devuelve_los_bytes() -> None:
    abrir, llamadas = servidor(b"hola")
    assert pedir("http://x/a", abrir=abrir) == b"hola"
    assert llamadas == ["http://x/a"]


def test_pedir_404_es_no_hay_datos_y_no_reintenta() -> None:
    abrir, llamadas = servidor(404)
    assert pedir("http://x/a", abrir=abrir, dormir=lambda s: None) is None
    assert len(llamadas) == 1


def test_pedir_reintenta_con_espera_creciente() -> None:
    abrir, llamadas = servidor(503, 429, b"ok")
    esperas: list[float] = []
    r = pedir("http://x/a", abrir=abrir, espera_base_s=2.0, dormir=esperas.append)
    assert r == b"ok"
    assert len(llamadas) == 3
    assert esperas == [2.0, 4.0]


def test_pedir_respeta_retry_after_y_el_tope() -> None:
    abrir, _ = servidor(error_http(429, "30"), error_http(503, "9999"), b"ok")
    esperas: list[float] = []
    pedir("http://x/a", abrir=abrir, espera_base_s=1.0, espera_maxima_s=60, dormir=esperas.append)
    assert esperas == [30.0, 60.0]


def test_pedir_reintenta_errores_de_red() -> None:
    abrir, _ = servidor(urllib.error.URLError("sin red"), TimeoutError(), b"ok")
    assert pedir("http://x/a", abrir=abrir, dormir=lambda s: None) == b"ok"


def test_pedir_falla_tras_los_reintentos() -> None:
    abrir, llamadas = servidor(503, 503, 503)
    with pytest.raises(ErrorDescarga, match="3 intentos"):
        pedir("http://x/a", abrir=abrir, reintentos=2, dormir=lambda s: None)
    assert len(llamadas) == 3


def test_pedir_no_reintenta_un_403() -> None:
    abrir, llamadas = servidor(403)
    with pytest.raises(ErrorDescarga, match="HTTP 403"):
        pedir("http://x/a", abrir=abrir, dormir=lambda s: None)
    assert len(llamadas) == 1


def test_pedir_reintenta_un_400_suelto() -> None:
    """Dukascopy dio un 400 tras miles de peticiones buenas, y la misma URL volvió a responder
    (AUD-CAD, 2018-01-29): un 400 aislado no debe parar toda la tanda."""
    abrir, llamadas = servidor(400, b"ok")
    assert pedir("http://x/a", abrir=abrir, dormir=lambda s: None) == b"ok"
    assert len(llamadas) == 2


def test_pedir_para_si_el_400_persiste_y_dice_que_respondio() -> None:
    abrir, llamadas = servidor(*(error_http(400, cuerpo=b" fecha\n no valida ") for _ in "123"))
    with pytest.raises(ErrorDescarga, match=r"HTTP 400: fecha no valida tras 3 intentos"):
        pedir("http://x/a", abrir=abrir, reintentos=2, dormir=lambda s: None)
    assert len(llamadas) == 3


def test_pedir_recorta_la_respuesta_del_error() -> None:
    abrir, _ = servidor(error_http(403, cuerpo=b"x" * 1000))
    with pytest.raises(ErrorDescarga) as e:
        pedir("http://x/a", abrir=abrir, dormir=lambda s: None)
    assert str(e.value) == "http://x/a: HTTP 403: " + "x" * 300


def test_pedir_pasa_por_el_limitador() -> None:
    cuenta = {"n": 0}

    class Contador(Limitador):
        def esperar(self) -> None:
            cuenta["n"] += 1

    abrir, _ = servidor(503, b"ok")
    pedir("http://x/a", abrir=abrir, limitador=Contador(0), dormir=lambda s: None)
    assert cuenta["n"] == 2  # una por intento


def test_cache_distingue_ausente_de_sin_datos(tmp_path: Path) -> None:
    cache = Cache(tmp_path / "c")
    assert cache.leer("a/b.bin") is None
    cache.escribir("a/b.bin", b"123")
    assert cache.leer("a/b.bin") == b"123"
    cache.escribir("a/vacio.bin", SIN_DATOS)
    assert cache.leer("a/vacio.bin") == b""  # «lo pedí y no hay nada»
    assert not list((tmp_path / "c").rglob("*.tmp"))


def test_comprobar_disco(tmp_path: Path) -> None:
    libres = comprobar_disco(tmp_path / "no_existe_aun" / "sub", 1)
    assert libres > 1
    with pytest.raises(DiscoInsuficiente, match="libres"):
        comprobar_disco(tmp_path, 10**18)


def test_sha256_bytes_concatena() -> None:
    assert sha256_bytes(b"a", b"b") == sha256_bytes(b"ab")
