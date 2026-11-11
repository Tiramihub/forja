"""Las sesiones de paper trading (plan de la fase 7, §5): lo que el bucle del papel guarda y lee.

`vivo/<id>/` en el almacén:

- `sesion.json`: la estrategia (el grafo), el símbolo, la fuente, desde cuándo opera, el capital
  y, si se dio, la validación con cuyo abanico se mide la deriva;
- `barras.parquet`: las barras base cerradas que se han ido bajando (con su calentamiento);
- `estado.json`: el último estado del papel (`core/vivo/papel.py`) con su deriva y su semáforo;
- `parar`: el interruptor manual. Si existe, el bucle se detiene en la próxima vuelta.

Cada operación que se cierra va a las alertas como información; un cambio del semáforo a amarillo
o rojo, o salir de la banda del abanico, como alerta (panel, Windows y, si está, Telegram).
"""

import json
import re
import time
import uuid
from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from core.data.ficha import fichas_ejemplo
from core.data.formato import a_canonico, ts_a_iso
from core.data.remuestreo import TF_NS
from core.graph.esquema import Grafo
from core.graph.migrar import cargar
from core.progreso import Progreso, avisar
from core.vivo import alertas
from core.vivo.binance import klines
from core.vivo.deriva import PROPUESTA, Abanico, Deriva, deriva
from core.vivo.papel import EstadoPapel, calentamiento_ns, nuevas_cerradas, paso, tf_base_para

_ID = re.compile(r"^[0-9a-f]{12}$")
# Binance no da ask ni spread (docs/datos.md): el papel usa un spread fijo de 1 punto básico del
# precio de la primera barra, que queda en `sesion.json` (misma entrada, mismo resultado). La
# comisión de la ficha (0,2 % ida y vuelta) pesa mucho más.
SPREAD_RELATIVO = 1e-4
FUENTES = ("binance",)


class ErrorSesion(ValueError):
    pass


def carpeta(raiz: Path, sid: str) -> Path:
    if not _ID.match(sid):
        raise ErrorSesion("id de sesión no válido")
    return raiz / "vivo" / sid


def abanico_de(raiz: Path, validacion: str | None) -> Abanico | None:
    """El abanico de Monte Carlo de una validación (`resultados/validacion-…`), si lo tiene."""
    if not validacion:
        return None
    # Relativa al almacén (`resultados/validacion-…`) o a resultados (como la da el resumen).
    for base in (raiz, raiz / "resultados"):
        ruta = (base / validacion / "informe.json").resolve()
        if raiz.resolve() in ruta.parents and ruta.exists():
            break
    else:
        return None
    d = json.loads(ruta.read_text(encoding="utf-8"))
    ab = (d.get("montecarlo") or {}).get("abanico") or {}
    if not ab.get("operacion"):
        return None
    return Abanico.de_validacion(ab, float((d.get("motor") or {}).get("capital", 10_000.0)))


def crear(
    raiz: Path,
    grafo: Grafo,
    simbolo: str,
    *,
    fuente: str = "binance",
    capital: float = 10_000.0,
    validacion: str | None = None,
    desde_ns: int | None = None,
) -> str:
    simbolo = simbolo.upper()
    if fuente not in FUENTES:
        raise ErrorSesion(f"fuente desconocida: {fuente} (el resto de activos va por el EA demo)")
    ficha = fichas_ejemplo().get(simbolo)
    if ficha is None or ficha.clase != "cripto":
        raise ErrorSesion(f"{simbolo}: el papel propio es para cripto; el resto, el EA en la demo")
    sid = uuid.uuid4().hex[:12]
    c = carpeta(raiz, sid)
    c.mkdir(parents=True)
    ahora = time.time_ns()
    if desde_ns is None:  # desde la apertura de la próxima barra base
        paso_ns = TF_NS[tf_base_para(grafo.timeframe)]
        desde_ns = -(-ahora // paso_ns) * paso_ns
    datos = {
        "id": sid,
        "estrategia": grafo.model_dump(mode="json", exclude_none=True),
        "nombre": grafo.nombre,
        "simbolo": simbolo,
        "fuente": fuente,
        "capital": capital,
        "validacion": validacion,
        "desde": ts_a_iso(desde_ns),
        "creada": ts_a_iso(ahora),
    }
    (c / "sesion.json").write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n",
                                   encoding="utf-8")  # fmt: skip
    return sid


def leer(raiz: Path, sid: str, *, completo: bool = True) -> dict[str, Any]:
    """La sesión con su estado (`completo`: el entero; si no, el resumen ligero de la lista)."""
    c = carpeta(raiz, sid)
    ruta = c / "sesion.json"
    if not ruta.exists():
        raise ErrorSesion("no existe esa sesión")
    d: dict[str, Any] = json.loads(ruta.read_text(encoding="utf-8"))
    nombre = "estado.json" if completo or not (c / "resumen.json").exists() else "resumen.json"
    estado = c / nombre
    d["estado"] = json.loads(estado.read_text(encoding="utf-8")) if estado.exists() else None
    d["parada"] = (c / "parar").exists()
    d["sin_actualizar"] = not d["parada"] and _parado_sin_aviso(d)
    return d


def _parado_sin_aviso(d: dict[str, Any], ahora_ns: int | None = None) -> bool:
    """Si el bucle lleva más de tres barras base sin escribir: el proceso murió (la API se
    reinició, el PC se apagó). La sesión no está parada, pero tampoco corre."""
    from core.flujos.backtest import a_ns

    tf = (d.get("estrategia") or {}).get("timeframe") or d.get("timeframe") or "H1"
    margen = 3 * TF_NS[tf_base_para(tf)] + 120 * 10**9
    ultimo = (d.get("estado") or {}).get("actualizado") or d.get("creada")
    if not ultimo:
        return False
    ahora = ahora_ns if ahora_ns is not None else time.time_ns()
    return ahora - a_ns(str(ultimo)) > margen


def listar(raiz: Path) -> list[dict[str, Any]]:
    base = raiz / "vivo"
    if not base.exists():
        return []
    out = []
    for c in sorted(base.iterdir()):
        if c.is_dir() and _ID.match(c.name) and (c / "sesion.json").exists():
            d = leer(raiz, c.name, completo=False)
            d["timeframe"] = (d.pop("estrategia", None) or {}).get("timeframe")
            if d["estado"]:
                d["estado"] = {k: d["estado"].get(k) for k in RESUMEN}
            out.append(d)
    return sorted(out, key=lambda x: x["creada"], reverse=True)


def parar(raiz: Path, sid: str, motivo: str = "manual") -> None:
    """El interruptor manual del papel: el bucle se detiene en la próxima vuelta."""
    c = carpeta(raiz, sid)
    if not (c / "sesion.json").exists():
        raise ErrorSesion("no existe esa sesión")
    (c / "parar").write_text(f"{datetime.now(UTC).isoformat()} {motivo}\n", encoding="utf-8")
    alertas.avisar(raiz, "aviso", f"papel:{sid}", f"Interruptor: el papel se detiene ({motivo}).")


def reanudar(raiz: Path, sid: str) -> None:
    (carpeta(raiz, sid) / "parar").unlink(missing_ok=True)


Bajar = Callable[[str, str, int, int], Any]  # (símbolo, tf, desde_ms, ahora_ms) → tabla


def _bajar_binance(simbolo: str, tf: str, desde_ms: int, ahora_ms: int) -> Any:
    return klines(simbolo, tf, desde_ms, ahora_ms)


def _juntar(antes: Any, nuevas: Any) -> Any:
    if antes is None:
        return nuevas
    if nuevas.num_rows == 0:
        return antes
    t = pa.concat_tables([antes, nuevas]).sort_by("ts")
    ts = t.column("ts").to_numpy()
    keep = [True] + [bool(ts[i] != ts[i - 1]) for i in range(1, len(ts))]
    return a_canonico(t.filter(pa.array(keep)))


def actualizar(
    raiz: Path, sid: str, *, ahora_ns: int | None = None, bajar: Bajar = _bajar_binance
) -> dict[str, Any]:
    """Una vuelta del papel: baja las barras nuevas, corre el motor y guarda el estado."""
    c = carpeta(raiz, sid)
    s = leer(raiz, sid)
    grafo = cargar(s["estrategia"])
    tf_base = tf_base_para(grafo.timeframe)
    ficha = fichas_ejemplo()[s["simbolo"]]
    from core.flujos.backtest import a_ns

    desde = a_ns(s["desde"])
    ahora = ahora_ns if ahora_ns is not None else time.time_ns()
    ruta = c / "barras.parquet"
    tabla = a_canonico(pq.read_table(ruta)) if ruta.exists() else None
    if tabla is not None and tabla.num_rows:
        inicio = int(tabla.column("ts").to_numpy()[-1]) + TF_NS[tf_base]
    else:
        inicio = desde - calentamiento_ns(grafo.timeframe)
    nuevas = bajar(s["simbolo"], tf_base, inicio // 10**6, ahora // 10**6)
    tabla = _juntar(tabla, nuevas)
    if tabla is None or tabla.num_rows == 0:
        return {"estado": None, "nuevas": 0}
    pq.write_table(tabla, ruta)
    if s.get("spread_puntos") is None:
        precio = float(tabla.column("close").to_numpy()[0])
        s["spread_puntos"] = max(1.0, round(precio * SPREAD_RELATIVO / ficha.punto))
        guardado = {k: v for k, v in s.items() if k not in ("estado", "parada")}
        texto = json.dumps(guardado, ensure_ascii=False, indent=2)
        (c / "sesion.json").write_text(texto + chr(10), encoding="utf-8")
    antes = EstadoPapel(**{k: v for k, v in s["estado"].items() if k in _CAMPOS}) \
        if s["estado"] else None  # fmt: skip
    estado = paso(grafo, tabla, tf_base, ficha, desde, capital=float(s["capital"]),
                  ahora_ns=ahora, spread_puntos=float(s["spread_puntos"]))  # fmt: skip
    for x in nuevas_cerradas(antes, estado):
        alertas.avisar(raiz, "info", f"papel:{sid}",
                       f"{s['nombre']}: cerrada {x['orden']} ({x['motivo']}), neto "
                       f"{x['neto']:.2f}.", fuera=False)  # fmt: skip
    d = _deriva(raiz, s, estado)
    color_antes = (s["estado"] or {}).get("color")
    if d is not None and d.color != color_antes and d.color in ("amarillo", "rojo"):
        alertas.avisar(raiz, "alerta", f"deriva:{sid}",
                       f"{s['nombre']}: semáforo en {d.color}. {PROPUESTA[d.color]} "
                       + " ".join(d.motivos))  # fmt: skip
    datos = asdict(estado) | {
        "operaciones": len(estado.cerradas),
        "color": d.color if d else "sin_datos",
        "deriva": None if d is None else asdict(d),
        "propuesta": PROPUESTA[d.color if d else "sin_datos"],
        "actualizado": ts_a_iso(ahora),
    }
    # La curva, como mucho MAX_CURVA puntos (los últimos, enteros); la lista lee solo el resumen.
    curva = datos["equity_curva"]
    if len(curva) > MAX_CURVA:
        cada = -(-len(curva) // MAX_CURVA)  # el entero de arriba
        datos["equity_curva"] = [*curva[::cada], curva[-1]]
    (c / "estado.json").write_text(json.dumps(datos, ensure_ascii=False) + "\n", encoding="utf-8")
    resumen = {k: datos.get(k) for k in RESUMEN}
    (c / "resumen.json").write_text(json.dumps(resumen) + "\n", encoding="utf-8")
    return {"estado": datos, "nuevas": int(nuevas.num_rows)}


_CAMPOS = ("hasta", "barras", "balance", "equity", "cerradas", "abiertas", "equity_curva")
RESUMEN = ("hasta", "balance", "equity", "color", "operaciones", "actualizado")
MAX_CURVA = 2000


def _deriva(raiz: Path, s: dict[str, Any], estado: EstadoPapel) -> Deriva | None:
    ab = abanico_de(raiz, s.get("validacion"))
    if ab is None:
        return None
    capital = float(s["capital"])
    if abs(capital - ab.capital) < 1e-9:
        return deriva(estado.netos, ab)
    # Otro capital: se compara en % del capital (el abanico se hizo con el de la validación).
    d = deriva([n * ab.capital / capital for n in estado.netos], ab)
    d.motivos.append(f"Comparado en % del capital: la validación usó {ab.capital:.0f} y el papel "
                     f"{capital:.0f}; con lotes fijos la escala no es exacta.")  # fmt: skip
    return d


def bucle(
    raiz: Path,
    sid: str,
    *,
    progreso: Progreso | None = None,
    dormir: Callable[[float], None] = time.sleep,
    vueltas: int | None = None,
) -> dict[str, Any]:
    """El papel hasta que se active el interruptor: una vuelta al cerrar cada barra base. Un fallo
    de red no lo para: se avisa y se reintenta en la siguiente."""
    s = leer(raiz, sid)
    tf_base = tf_base_para(cargar(s["estrategia"]).timeframe)
    paso_s = TF_NS[tf_base] / 1e9
    alertas.avisar(raiz, "info", f"papel:{sid}", f"{s['nombre']}: empieza el papel.", fuera=False)
    ultimo: dict[str, Any] = {}
    n = 0
    fallos = 0
    while not (carpeta(raiz, sid) / "parar").exists():
        try:
            ultimo = actualizar(raiz, sid)
            fallos = 0
        except Exception as e:  # la red o Binance: se reintenta
            fallos += 1
            if fallos in (1, 10):
                alertas.avisar(raiz, "aviso", f"papel:{sid}", f"No se pudo actualizar: {e}")
        n += 1
        avisar(progreso, "papel", n, n)
        if vueltas is not None and n >= vueltas:
            break
        # Hasta unos segundos después del cierre de la próxima barra base.
        espera = paso_s - (time.time() % paso_s) + 5
        dormir(espera)
    return ultimo
