"""El replay (plan de la fase 7, §4): las velas de un tramo, los indicadores de un grafo y las
métricas de una sesión de órdenes manuales.

Todo sale de los datos del almacén **hasta el corte del holdout** (ADR-0037): ni las velas ni la
sesión ven nunca una barra del holdout. Las métricas de la sesión salen del mismo motor y de las
mismas métricas que un backtest (`core/engine/replay.py`), sobre las barras que van del inicio del
replay a la barra a la que ha llegado.

Una sesión de replay no es la prueba de una estrategia (no hay grafo que la decida), así que no va
al registro de pruebas, como la vista previa del lienzo (ADR-0036). Se guarda en
`replay/<id>.json` para seguirla otro día.
"""

import json
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from core.data.almacen import Almacen
from core.data.ficha import FichaSimbolo, fichas_ejemplo
from core.data.formato import ts_a_iso
from core.data.remuestreo import TF_NS
from core.engine.compilar import evaluar_series
from core.engine.mercado import Mercado, construir
from core.engine.motor import Config, Resultado, ejecutar_plan
from core.engine.replay import OrdenManual, plan_manual
from core.flujos.backtest import (
    ErrorBacktest,
    a_ns,
    asegurar_corte,
    elegir_dataset,
    serie_conversion,
)
from core.graph.catalogo import CATALOGO
from core.graph.esquema import Grafo
from core.graph.tipos import TipoPuerto
from core.metrics.metricas import calcular, resumen
from core.trials.registro import Registro
from core.validate.particion import recortar

MAX_BARRAS = 5000  # las velas que se mandan de una vez a la pantalla
CATEGORIAS_SIN_LINEA = ("orden", "salida", "riesgo", "gestion", "guardian", "datos", "fuente")


@dataclass
class Sesion:
    resultado: Resultado
    metricas: dict[str, Any]
    corte: int
    hasta: int  # apertura de la última barra que entra


@dataclass(frozen=True)
class DatosReplay:
    """Lo que el replay lee del almacén una vez: las barras base hasta el corte, la ficha y la
    conversión. La API lo guarda en caché para no releer el parquet en cada paso del play."""

    dataset_id: str
    tf_base: str
    tabla: Any  # pa.Table, ya sin nada del holdout
    corte: int
    ficha: FichaSimbolo
    conversion: Any


def datos_replay(
    almacen: Almacen, registro: Registro, simbolo: str, dataset: str | None = None
) -> DatosReplay:
    ficha = fichas_ejemplo().get(simbolo)
    if ficha is None:
        raise ErrorBacktest(f"no hay ficha de símbolo para {simbolo}")
    ds = elegir_dataset(almacen, simbolo, dataset)
    tf_base = almacen.tf_base(ds, simbolo)
    tabla = almacen.leer(ds.dataset_id, simbolo, tf_base)
    ts = tabla.column("ts").to_numpy()
    corte = a_ns(asegurar_corte(registro, simbolo, tf_base, ts))
    tabla = recortar(tabla, int(ts[0]), corte, TF_NS[tf_base])
    return DatosReplay(ds.dataset_id, tf_base, tabla, corte, ficha,
                       serie_conversion(almacen, ficha))  # fmt: skip


def mercado_replay(
    almacen: Almacen,
    registro: Registro,
    simbolo: str,
    tf: str,
    desde_ns: int,
    hasta_ns: int,
    dataset: str | None = None,
    *,
    datos: DatosReplay | None = None,
) -> tuple[Mercado, int]:
    """(mercado de las barras de la estrategia que abren entre `desde_ns` y `hasta_ns`, ambas
    incluidas, sin pasar del corte; corte en ns). `datos`: lo ya leído del almacén."""
    d = datos or datos_replay(almacen, registro, simbolo, dataset)
    if desde_ns >= d.corte:
        raise ErrorBacktest("el replay empieza dentro del holdout: el holdout no se enseña")
    fin = min(hasta_ns + TF_NS[tf], d.corte)  # la barra de `hasta_ns` entera, si cabe
    tabla = recortar(d.tabla, desde_ns, fin, TF_NS[d.tf_base])
    if tabla.num_rows == 0:
        raise ErrorBacktest("no hay barras en ese tramo del replay")
    m = construir(tabla, d.tf_base, tf, d.ficha, conversion=d.conversion,
                  dataset_id=d.dataset_id)  # fmt: skip
    return m, d.corte


def simular(
    almacen: Almacen,
    registro: Registro,
    simbolo: str,
    tf: str,
    desde_ns: int,
    hasta_ns: int,
    ordenes: list[OrdenManual],
    *,
    config: Config | None = None,
    dataset: str | None = None,
    datos: DatosReplay | None = None,
) -> Sesion:
    """La sesión hasta la barra `hasta_ns`: lo que ha pasado con las órdenes hasta ahí. Lo que
    sigue abierto se cierra al final de los datos, como en un backtest (motivo `fin_datos`)."""
    c = config or Config()
    m, corte = mercado_replay(almacen, registro, simbolo, tf, desde_ns, hasta_ns, dataset,
                              datos=datos)  # fmt: skip
    resultado = ejecutar_plan(plan_manual(m, ordenes), m, c)
    metricas = calcular(
        resultado.operaciones, resultado.equity, resultado.equity_ts, capital=c.capital,
        clase=m.ficha.clase, calendario=m.calendario, ts_base=m.base.ts,
    )  # fmt: skip
    return Sesion(resultado, metricas, corte, int(m.barra.ts[-1]))


def _sobre_el_precio(v: np.ndarray, c: np.ndarray, t: TipoPuerto) -> bool:
    """Si la línea va sobre las velas (una media, una banda, un nivel) o en un panel aparte (un
    RSI, un ATR): por su tipo de puerto o, en una serie, por lo cerca que anda del precio."""
    if t == TipoPuerto.PRECIO:
        return True
    ok = np.isfinite(v) & (c != 0)
    if not ok.any():
        return False
    return bool(np.median(np.abs(v[ok] - c[ok]) / np.abs(c[ok])) < 0.1)


def _proyeccion(grafo: Grafo | None, m: Mercado, i: int, f: int) -> dict[str, Any] | None:
    """Las «velas del futuro» del primer Pattern Scalp del grafo (plan de la fase 8, §5): en cada
    barra, el camino medio de sus vecinos en las H siguientes, en retorno log acumulado. Solo
    usa el pasado de esa barra; la pantalla lo dibuja como proyección, nunca como velas."""
    if grafo is None:
        return None
    nodo = next((n for n in grafo.nodos if n.tipo == "ia.pattern_scalp"), None)
    if nodo is None:
        return None
    from core.indicators.patrones import pattern_scalp

    q = {k: p.valor for k, p in nodo.params.items()}
    defecto = CATALOGO.obtener("ia.pattern_scalp").params
    v: dict[str, Any] = {
        k: q.get(k, defecto[k].por_defecto)
        for k in ("patron", "vecinos", "horizonte", "memoria", "peso_markov")
    }
    clave = "proyeccion:" + json.dumps(v, sort_keys=True)
    if clave not in m.memo:  # el mercado del lienzo vive en caché en la API: una vez
        m.memo[clave] = pattern_scalp(m.barra.c, int(v["patron"]), int(v["vecinos"]),
                                      int(v["horizonte"]), int(v["memoria"]),
                                      float(v["peso_markov"]))[2]  # fmt: skip
    camino = m.memo[clave]
    trozo = camino[i:f]
    return {
        "nodo": nodo.id, "horizonte": int(v["horizonte"]),
        "camino": [None if not np.isfinite(fila).all() else [float(x) for x in fila]
                   for fila in trozo],
        "aviso": "Proyección de Pattern Scalp: una referencia medida en el Quant Lab "
                 "(forja proyeccion), no una predicción.",
    }  # fmt: skip


def velas(
    almacen: Almacen,
    registro: Registro,
    simbolo: str,
    tf: str,
    desde_ns: int,
    *,
    barras: int = MAX_BARRAS,
    grafo: Grafo | None = None,
    m: Mercado | None = None,
    corte: int | None = None,
) -> dict[str, Any]:
    """Las velas del replay desde `desde_ns` (como mucho `barras`) y las líneas del grafo.

    Los indicadores se calculan sobre todo el histórico hasta el corte (`m`, el del lienzo), para
    que lleguen calientes al inicio del replay, y luego se recortan: el valor de cada barra solo
    depende de las anteriores, como en el motor."""
    if m is None or corte is None:
        from core.flujos.vista import mercado_para_lienzo

        m, corte = mercado_para_lienzo(almacen, registro, simbolo, tf)
    b = m.barra
    i = int(np.searchsorted(b.ts, desde_ns, side="left"))
    if i >= b.n:
        raise ErrorBacktest("el replay empieza dentro del holdout: el holdout no se enseña")
    f = min(b.n, i + max(1, min(barras, MAX_BARRAS)))
    lineas: list[dict[str, Any]] = []
    if grafo is not None:
        ev = evaluar_series(grafo, m)
        for n in grafo.nodos:
            tipo = CATALOGO.obtener(n.tipo)
            if tipo.categoria in CATEGORIAS_SIN_LINEA:
                continue
            for puerto, t in tipo.salidas.items():
                numerica = t in (TipoPuerto.PRECIO, TipoPuerto.SERIE)
                if not numerica or (n.id, puerto) not in ev.valores:
                    continue
                v = np.asarray(ev.valores[(n.id, puerto)], np.float64)[i:f]
                lineas.append({
                    "id": f"{n.id}.{puerto}", "precio": _sobre_el_precio(v, b.c[i:f], t),
                    "valores": [None if not np.isfinite(x) else float(x) for x in v],
                })  # fmt: skip
    return {
        # En segundos: un ns de 2015 no cabe exacto en un número de JavaScript.
        "t": (b.ts[i:f] // 10**9).tolist(), "o": b.o[i:f].tolist(), "h": b.h[i:f].tolist(),
        "l": b.lo[i:f].tolist(), "c": b.c[i:f].tolist(), "lineas": lineas,
        "proyeccion": _proyeccion(grafo, m, i, f),
        "punto": m.ficha.punto, "corte_holdout": ts_a_iso(corte),
        "primera": ts_a_iso(int(b.ts[0])), "fin_de_datos": f >= b.n,
    }  # fmt: skip


# --- sesiones guardadas ---------------------------------------------------------------

_ID = re.compile(r"^[0-9a-f]{32}$")


def _carpeta(raiz: Path) -> Path:
    c = raiz / "replay"
    c.mkdir(parents=True, exist_ok=True)
    return c


def guardar_sesion(raiz: Path, datos: dict[str, Any], sesion_id: str | None = None) -> str:
    """Guarda (o reescribe) una sesión: símbolo, tf, inicio, posición y órdenes."""
    if sesion_id is not None and not _ID.match(sesion_id):
        raise ErrorBacktest("id de sesión no válido")
    sid = sesion_id or uuid.uuid4().hex
    d = datos | {"id": sid, "guardada": datetime.now(UTC).isoformat(timespec="seconds")}
    (_carpeta(raiz) / f"{sid}.json").write_text(
        json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return sid


def leer_sesion(raiz: Path, sesion_id: str) -> dict[str, Any] | None:
    if not _ID.match(sesion_id):
        return None
    ruta = _carpeta(raiz) / f"{sesion_id}.json"
    if not ruta.exists():
        return None
    d: dict[str, Any] = json.loads(ruta.read_text(encoding="utf-8"))
    return d


def listar_sesiones(raiz: Path) -> list[dict[str, Any]]:
    out = []
    for ruta in _carpeta(raiz).glob("*.json"):
        d = json.loads(ruta.read_text(encoding="utf-8"))
        campos = ("id", "nombre", "simbolo", "tf", "desde", "posicion", "guardada")
        out.append({k: d.get(k) for k in campos} | {"ordenes": len(d.get("ordenes", []))})
    return sorted(out, key=lambda x: x.get("guardada") or "", reverse=True)


def resumen_sesion(s: Sesion) -> dict[str, Any]:
    ops = s.resultado.operaciones
    filas = ops.to_pylist() if ops.num_rows else []
    claves = ("orden", "direccion", "lotes", "precio_entrada", "precio_salida", "motivo", "neto",
              "r")  # fmt: skip
    return {
        "operaciones": [
            {k: x[k] for k in claves}
            | {"entrada_t": x["entrada_ts"] // 10**9, "salida_t": x["salida_ts"] // 10**9}
            for x in filas
        ],
        "equity": s.resultado.equity.tolist(),
        "equity_t": (s.resultado.equity_ts // 10**9).tolist(),
        "metricas": resumen(s.metricas),
        "hasta": ts_a_iso(s.hasta),
        "corte_holdout": ts_a_iso(s.corte),
    }
