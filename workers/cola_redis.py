"""Cola con Redis para los workers remotos (plan de la fase 7, §6; ADR-0035 y ADR-0052).

La misma interfaz que la cola local (`enviar`, `trabajo`, `trabajos`, `cancelar`, `arrancar`,
`parar`): la API no cambia, solo la implementación, que se elige con `FORJA_REDIS_URL`.

- **Remotos:** los trabajos largos de cálculo (`REMOTAS`: optimizaciones, validaciones, GenomeLab,
  multi-régimen, el papel…) van a Redis, una lista por tipo (`forja:cola:<tipo>`). Los toma
  cualquier `forja worker` que escuche ese tipo, en el PC o en un servidor Linux.
- **Locales:** MT5 y la paridad siguen en el PC (ADR-0009): el resto de tipos corre en la cola
  local de siempre, dentro de la API.
- **Estado:** cada trabajo es un hash `forja:trabajo:<id>` con los mismos campos que la tabla de
  SQLite; `forja:trabajos` los ordena por creación. El avance lo escribe el worker y la API lo lee.
- **Cancelar:** uno en cola se saca de su lista; uno que corre se para en su siguiente aviso de
  avance, como en la cola local.
- **Latido:** mientras corre, el worker renueva `forja:latido:<id>` (caduca en `LATIDO_S`). Si
  caduca con el trabajo corriendo (el worker murió), se cierra como fallido al leerlo.
- **Rutas:** las rutas de las opciones que caen dentro del almacén de la API viajan relativas
  (`@almacen/…`) y el worker las resuelve con el suyo: las dos máquinas no tienen por qué tener
  el almacén en el mismo sitio.

No usa RQ (necesita `fork`, que Windows no tiene): solo listas y hashes de Redis. Los workers y la
API tienen que ver el mismo almacén (`FORJA_DATA_STORE`): en Docker Compose, un volumen; en otra
máquina, una copia sincronizada.
"""

import json
import threading
import time
import traceback
import uuid
from collections.abc import Callable, Iterable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from core.progreso import Avance
from workers.cola import ESTADOS_FINALES, Cancelado, Cola, ErrorPeticion, Tarea, resolver

REMOTAS = frozenset({
    "optimizar", "autopro", "validar", "validar-lote", "estres", "inversa", "escaner", "genoma",
    "multiregimen", "papel", "campana", "binarias",
})  # fmt: skip
CAMPOS = ("id", "tipo", "opciones", "estado", "creado", "empezado", "terminado", "avance",
          "resultado", "error")  # fmt: skip
JSON = ("opciones", "avance", "resultado")
LATIDO_S = 90
ALMACEN = "@almacen/"


def _texto(x: Any) -> Any:
    return x.decode() if isinstance(x, bytes) else x


def _ahora() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


class ColaRedis:
    def __init__(
        self,
        cliente: Any,
        tareas: Mapping[str, Tarea],
        *,
        local: Cola | None = None,
        entorno: dict[str, str] | None = None,
        remotas: Iterable[str] = REMOTAS,
        prefijo: str = "forja",
        raiz: Path | None = None,
    ) -> None:
        """`cliente`: un `redis.Redis` (o uno falso en las pruebas). `local`: la cola de los tipos
        que no van a Redis (los de MT5)."""
        self.r = cliente
        self.tareas = dict(tareas)
        self.local = local
        self.remotas = frozenset(remotas)
        self.p = prefijo
        self.raiz = raiz
        self._entorno = entorno or {}

    # La API cambia el entorno al guardar los ajustes: también la cola local.
    @property
    def entorno(self) -> dict[str, str]:
        return self._entorno

    @entorno.setter
    def entorno(self, valor: dict[str, str]) -> None:
        self._entorno = valor
        if self.local is not None:
            self.local.entorno = valor

    def _clave(self, id_: str) -> str:
        return f"{self.p}:trabajo:{id_}"

    def _lista(self, tipo: str) -> str:
        return f"{self.p}:cola:{tipo}"

    def es_remota(self, tipo: str) -> bool:
        return tipo in self.remotas or self.local is None

    def arrancar(self) -> int:
        """Los trabajos de Redis siguen aunque la API se reinicie (los corre otro proceso): solo
        se marcan los de la cola local."""
        return self.local.arrancar() if self.local is not None else 0

    def parar(self) -> None:
        if self.local is not None:
            self.local.parar()

    def enviar(self, tipo: str, opciones: dict[str, Any]) -> str:
        if tipo not in self.tareas:
            raise ErrorPeticion(f"tipo de trabajo desconocido: {tipo}")
        if not self.es_remota(tipo):
            assert self.local is not None
            return self.local.enviar(tipo, opciones)
        id_ = uuid.uuid4().hex
        creado = _ahora()
        opciones = {k: _a_relativa(v, self.raiz) for k, v in opciones.items()}
        pipe = self.r.pipeline()
        pipe.hset(self._clave(id_), mapping={"id": id_, "tipo": tipo, "estado": "en_cola",
                                             "creado": creado, "opciones": json.dumps(opciones),
                                             "entorno": json.dumps(self._entorno)})  # fmt: skip
        pipe.zadd(f"{self.p}:trabajos", {id_: time.time()})
        pipe.rpush(self._lista(tipo), id_)
        pipe.execute()
        return id_

    def _leer(self, id_: str) -> dict[str, Any] | None:
        h = self.r.hgetall(self._clave(id_))
        if not h:
            return None
        d = {_texto(k): _texto(v) for k, v in h.items()}
        out: dict[str, Any] = {c: d.get(c) for c in CAMPOS}
        for c in JSON:
            out[c] = json.loads(out[c]) if out[c] not in (None, "") else None
        if out["estado"] in ("corriendo", "cancelando") and not self.r.exists(self._latido(id_)):
            error = "el worker dejó de responder (sin latido): se cierra el trabajo"
            _terminar(self.r, self._clave(id_), "fallido", None, error)
            out.update(estado="fallido", error=error, terminado=_ahora())
        return out

    def _latido(self, id_: str) -> str:
        return f"{self.p}:latido:{id_}"

    def trabajo(self, id_: str) -> dict[str, Any] | None:
        t = self._leer(id_)
        if t is None and self.local is not None:
            return self.local.trabajo(id_)
        return t

    def trabajos(self, limite: int = 50) -> list[dict[str, Any]]:
        ids = [x.decode() if isinstance(x, bytes) else x
               for x in self.r.zrevrange(f"{self.p}:trabajos", 0, limite - 1)]  # fmt: skip
        lista = [t for t in (self._leer(i) for i in ids) if t is not None]
        if self.local is not None:
            lista += self.local.trabajos(limite)
        return sorted(lista, key=lambda t: t["creado"], reverse=True)[:limite]

    def cancelar(self, id_: str) -> bool:
        t = self._leer(id_)
        if t is None:
            return self.local.cancelar(id_) if self.local is not None else False
        if t["estado"] in ESTADOS_FINALES:
            return False
        if t["estado"] == "en_cola" and self.r.lrem(self._lista(t["tipo"]), 0, id_):
            self.r.hset(self._clave(id_), mapping={"estado": "cancelado", "terminado": _ahora()})
        else:
            self.r.hset(self._clave(id_), "estado", "cancelando")
        return True


# --- el worker ---------------------------------------------------------------------------


def _terminar(r: Any, clave: str, estado: str, resultado: Any, error: str | None) -> None:
    datos = {"estado": estado, "terminado": _ahora()}
    if resultado is not None:
        datos["resultado"] = json.dumps(resultado)
    if error is not None:
        datos["error"] = error
    r.hset(clave, mapping=datos)


def ejecutar_uno(cola: ColaRedis, id_: str) -> str:
    """Corre el trabajo `id_` en este proceso y devuelve en qué estado acabó."""
    r, clave = cola.r, cola._clave(id_)
    t = cola._leer(id_)
    if t is None:
        return "perdido"
    if t["estado"] == "cancelando":
        _terminar(r, clave, "cancelado", None, None)
        return "cancelado"
    if t["estado"] != "en_cola":
        return str(t["estado"])
    # El worker usa su propio entorno (su almacén y su MT5, si lo tiene): las rutas de la API
    # pueden ser de otra máquina; las del almacén viajan relativas.
    raiz = _raiz_worker()
    opciones = {k: _de_relativa(v, raiz) for k, v in t["opciones"].items()}
    latido = cola._latido(id_)
    r.set(latido, "1", ex=LATIDO_S)
    r.hset(clave, mapping={"estado": "corriendo", "empezado": _ahora()})
    parar = threading.Event()

    def latir() -> None:
        while not parar.wait(LATIDO_S / 3):
            r.set(latido, "1", ex=LATIDO_S)

    hilo = threading.Thread(target=latir, daemon=True)
    hilo.start()

    def progreso(a: Avance) -> None:
        estado = r.hget(clave, "estado")
        if (estado.decode() if isinstance(estado, bytes) else estado) == "cancelando":
            raise Cancelado
        avance = {"etapa": a.etapa, "paso": a.paso, "pasos": a.pasos, "detalle": a.detalle,
                  "fraccion": a.fraccion}  # fmt: skip
        r.hset(clave, "avance", json.dumps(avance))

    try:
        resultado = resolver(cola.tareas[t["tipo"]].funcion)(opciones, progreso)
    except Cancelado:
        _terminar(r, clave, "cancelado", None, None)
        return "cancelado"
    except Exception as e:
        _terminar(r, clave, "fallido", None, f"{type(e).__name__}: {e}\n{traceback.format_exc()}")
        return "fallido"
    finally:
        parar.set()
        r.delete(latido)
    _terminar(r, clave, "hecho", resultado, None)
    return "hecho"


def _a_relativa(v: Any, raiz: Path | None) -> Any:
    if raiz is None or not isinstance(v, str) or not v:
        return v
    try:
        ruta = Path(v)
        if not ruta.is_absolute():
            return v
        return ALMACEN + ruta.resolve().relative_to(raiz.resolve()).as_posix()
    except ValueError, OSError:
        return v  # fuera del almacén: tal cual


def _de_relativa(v: Any, raiz: Path) -> Any:
    if isinstance(v, str) and v.startswith(ALMACEN):
        return str(raiz / v[len(ALMACEN) :])
    return v


def _raiz_worker() -> Path:
    from cli.config import raiz_almacen

    return raiz_almacen()


def trabajar(
    cola: ColaRedis,
    tipos: Iterable[str],
    *,
    espera_s: int = 5,
    vueltas: int | None = None,
    al_tomar: Callable[[str, str], None] | None = None,
) -> int:
    """El bucle de un worker: toma trabajos de las listas de `tipos` (por orden de llegada en
    cada una) y los corre de uno en uno. Devuelve cuántos corrió."""
    listas = [cola._lista(t) for t in tipos]
    hechos = 0
    n = 0
    while vueltas is None or n < vueltas:
        n += 1
        item = cola.r.blpop(listas, timeout=espera_s)
        if item is None:
            continue
        _, id_ = item
        id_ = id_.decode() if isinstance(id_, bytes) else id_
        t = cola._leer(id_)
        if al_tomar is not None and t is not None:
            al_tomar(id_, t["tipo"])
        ejecutar_uno(cola, id_)
        hechos += 1
    return hechos


def desde_entorno(tareas: Mapping[str, Tarea], raiz: Path, **kw: Any) -> ColaRedis | None:
    """La cola de Redis si `FORJA_REDIS_URL` está puesta; si no, None (la cola local)."""
    import os

    url = os.environ.get("FORJA_REDIS_URL")
    if not url:
        return None
    import redis

    return ColaRedis(redis.Redis.from_url(url), tareas, raiz=raiz, **kw)
