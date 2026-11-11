"""Diseñador multi-régimen (Auto-Pro multi-régimen; plan de la fase 7, §2; §12; ADR-0045).

Una sub-estrategia por estado del clasificador de 7 estados, y un `ia.smart_router` por dirección
que en cada barra da la señal de la del régimen de esa barra.

1. **Por estado.** Cada candidata (una estrategia con órdenes a mercado) corre una vez en el tramo
   de entrenamiento. Sus operaciones se reparten por el régimen de la barra en que se decidieron
   (la columna `regimen` del motor) y se puntúan por estado y dirección con el SQN en R (media /
   desviación · √n), con un mínimo de operaciones. Se quedan las 2 mejores con SQN positivo. La
   candidata corre con su señal y la **gestión común** del grafo final (no con sus salidas): se
   puntúa lo mismo que luego se opera.
2. **El grafo.** De cada candidata elegida se copia el subgrafo que da la señal de su orden de esa
   dirección (con sus nodos renombrados, `c<k>_…`). Cada router recibe esas señales en sus entradas
   `s_<estado>`, y una orden por dirección con la gestión común (stop por ATR, objetivo en R y
   riesgo en %) lee el router. Una operación abierta en un estado se gestiona con sus salidas
   aunque el régimen cambie: el router solo decide las entradas.
3. **La combinación,** como un todo: se parte de la mejor de cada estado y se prueba, estado a
   estado, la segunda o ninguna, quedándose con lo que mejore la puntuación del conjunto (descenso
   por coordenadas). Todo lo evaluado lo anota quien llama (ADR-0051).
"""

import copy
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from core.graph.catalogo import CATALOGO, Catalogo
from core.graph.esquema import Grafo
from core.graph.migrar import cargar
from core.regime.clasificador import ESTADOS

LADOS = ("largo", "corto")


class ConfigMultiRegimen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    min_operaciones: int = Field(default=15, ge=3, le=1000)
    por_estado: int = Field(default=2, ge=1, le=5)
    stop_atr: float = Field(default=2.0, gt=0, le=50)
    objetivo_r: float = Field(default=2.0, gt=0, le=100)
    riesgo_pct: float = Field(default=1.0, gt=0, le=10)
    vueltas: int = Field(default=2, ge=1, le=5)


@dataclass
class Puntuacion:
    candidata: str
    estado: str
    lado: str
    n: int
    media_r: float
    sqn: float


@dataclass
class Combinacion:
    eleccion: dict[tuple[str, str], str | None]  # (estado, lado) → candidata o ninguna
    grafo: Grafo
    puntuacion: float
    metricas: dict[str, Any] = field(default_factory=dict)


@dataclass
class ResultadoMultiRegimen:
    puntuaciones: list[Puntuacion]
    opciones: dict[tuple[str, str], list[str]]
    combinaciones: list[Combinacion]  # en el orden en que se evaluaron
    mejor: Combinacion | None
    descartadas: dict[str, str]  # candidata → por qué no entra
    # candidata → el grafo con que se puntuó (su señal con la gestión común, en el tf pedido)
    puntuadas: dict[str, Grafo] = field(default_factory=dict)


def lado_de(orden: Any) -> str:
    p = orden.params.get("direccion")
    return str(p.valor) if p is not None else "largo"


def ordenes_mercado(g: Grafo) -> dict[str, str]:
    """lado → la referencia de la señal de su orden a mercado (si hay una por lado)."""
    out: dict[str, str] = {}
    for n in g.nodos:
        if n.tipo == "orden.mercado" and "senal" in n.entradas:
            out.setdefault(lado_de(n), n.entradas["senal"])
    return out


def apta(g: Grafo, cat: Catalogo = CATALOGO) -> str | None:
    """None si sirve de candidata; si no, por qué."""
    tipos = {n.tipo for n in g.nodos}
    if any(t.startswith("orden.") and t != "orden.mercado" for t in tipos):
        return "tiene órdenes que no son a mercado"
    if any(n.modelo for n in g.nodos):
        return "lleva un modelo de IA congelado"
    if any(t.startswith("guardian.") or t.startswith("gestion.") for t in tipos):
        return "lleva Guardian o gestor"
    if "ia.smart_router" in tipos:
        return "ya es multi-régimen"
    if not ordenes_mercado(g):
        return "no tiene órdenes a mercado con señal"
    return None


def puntuar(nombre: str, ops: Any, cfg: ConfigMultiRegimen) -> list[Puntuacion]:
    """SQN en R de las operaciones de una candidata, por estado y dirección."""
    if ops.num_rows == 0:
        return []
    reg = np.asarray(ops.column("regimen").to_pylist(), dtype=object)
    dirs = np.asarray(ops.column("direccion").to_numpy())
    r = np.asarray(ops.column("r").to_numpy(), np.float64)
    out = []
    for estado in ESTADOS:
        for lado, d in (("largo", 1), ("corto", -1)):
            sel = (reg == estado) & (dirs == d) & np.isfinite(r)
            n = int(sel.sum())
            if n < cfg.min_operaciones:
                continue
            x = r[sel]
            desv = float(x.std(ddof=1))
            media = float(x.mean())
            sqn = media / desv * np.sqrt(n) if desv > 0 else 0.0
            out.append(Puntuacion(nombre, estado, lado, n, media, float(sqn)))
    return out


def elegir_opciones(
    puntuaciones: list[Puntuacion], cfg: ConfigMultiRegimen
) -> dict[tuple[str, str], list[str]]:
    opciones: dict[tuple[str, str], list[str]] = {}
    for estado in ESTADOS:
        for lado in LADOS:
            buenas = sorted(
                (p for p in puntuaciones if p.estado == estado and p.lado == lado and p.sqn > 0),
                key=lambda p: (-p.sqn, p.candidata),
            )
            if buenas:
                opciones[(estado, lado)] = [p.candidata for p in buenas[: cfg.por_estado]]
    return opciones


def _ancestros(g: Grafo, ref: str) -> list[str]:
    por_id = {n.id: n for n in g.nodos}
    vistos: list[str] = []
    pila = [ref.split(".")[0]]
    while pila:
        i = pila.pop()
        if i in vistos or i not in por_id:
            continue  # una fuente (precio, tiempo, mercado) no es nodo
        vistos.append(i)
        pila += [r.split(".")[0] for r in por_id[i].entradas.values()]
    return vistos


def subgrafo_senal(g: Grafo, ref: str, prefijo: str) -> tuple[list[dict[str, Any]], str]:
    """Los nodos que dan la señal `ref`, renombrados con `prefijo`, y la referencia nueva."""
    ids = set(_ancestros(g, ref))
    nodos = []
    for n in g.nodos:
        if n.id not in ids:
            continue
        d = n.model_dump(mode="json", exclude_none=True)
        d.pop("posicion", None)
        d["id"] = prefijo + n.id
        d["entradas"] = {
            k: (prefijo + v if v.split(".")[0] in ids else v) for k, v in n.entradas.items()
        }
        nodos.append(d)
    return nodos, prefijo + ref


def _gestion(orden: str, lado: str, senal: str, cfg: ConfigMultiRegimen) -> list[dict[str, Any]]:
    """Una orden a mercado con la gestión común: stop por ATR, objetivo en R y riesgo en %."""
    return [
        {"id": orden, "tipo": "orden.mercado", "entradas": {"senal": senal},
         "params": {"direccion": {"valor": lado}}},
        {"id": f"stop_{orden}", "tipo": "salida.stop_atr", "entradas": {"orden": orden},
         "params": {"multiplo": {"valor": cfg.stop_atr}}},
        {"id": f"objetivo_{orden}", "tipo": "salida.objetivo_r", "entradas": {"orden": orden},
         "params": {"multiplo": {"valor": cfg.objetivo_r}}},
        {"id": f"riesgo_{orden}", "tipo": "riesgo.porcentaje", "entradas": {"orden": orden},
         "params": {"riesgo_pct": {"valor": cfg.riesgo_pct}}},
    ]  # fmt: skip


def con_gestion_comun(g: Grafo, cfg: ConfigMultiRegimen) -> Grafo:
    """La candidata con sus señales de entrada y la gestión común del grafo montado."""
    nodos: list[dict[str, Any]] = []
    for lado, ref in sorted(ordenes_mercado(g).items()):
        nuevos, senal = subgrafo_senal(g, ref, "s_")
        ya = {n["id"] for n in nodos}
        nodos += [n for n in nuevos if n["id"] not in ya]
        nodos += _gestion("compra" if lado == "largo" else "venta", lado, senal, cfg)
    return cargar({"schema_version": "1.1", "id": g.id, "nombre": g.nombre,
                   "timeframe": g.timeframe, "nodos": nodos})  # fmt: skip


def montar(
    eleccion: dict[tuple[str, str], str | None],
    candidatas: dict[str, Grafo],
    tf: str,
    cfg: ConfigMultiRegimen,
    *,
    id_: str = "multiregimen",
    nombre: str = "Multi-régimen",
) -> Grafo:
    """El grafo con un router por dirección y la gestión común."""
    claves = sorted(candidatas)
    prefijos = {c: f"c{k + 1}_" for k, c in enumerate(claves)}
    nodos: list[dict[str, Any]] = []
    copiados: dict[tuple[str, str], str] = {}  # (candidata, lado) → la referencia renombrada
    for lado in LADOS:
        entradas: dict[str, str] = {}
        for estado in ESTADOS:
            c = eleccion.get((estado, lado))
            if c is None:
                continue
            if (c, lado) not in copiados:
                ref = ordenes_mercado(candidatas[c])[lado]
                nuevos, ref_nueva = subgrafo_senal(candidatas[c], ref, prefijos[c])
                ya = {n["id"] for n in nodos}
                nodos += [n for n in nuevos if n["id"] not in ya]
                copiados[(c, lado)] = ref_nueva
            entradas[f"s_{estado}"] = copiados[(c, lado)]
        if not entradas:
            continue
        router, orden = f"router_{lado}", "compra" if lado == "largo" else "venta"
        nodos.append({"id": router, "tipo": "ia.smart_router", "entradas": entradas})
        nodos += _gestion(orden, lado, f"{router}.senal", cfg)
    if not nodos:
        raise ValueError("ningún estado tiene sub-estrategia")
    return cargar({"schema_version": "1.1", "id": id_, "nombre": nombre, "timeframe": tf,
                   "nodos": nodos})  # fmt: skip


def disenar(
    candidatas: dict[str, Grafo],
    operaciones: Callable[[Grafo], Any],
    evaluar: Callable[[Grafo], tuple[float, dict[str, Any]]],
    tf: str,
    cfg: ConfigMultiRegimen | None = None,
    *,
    id_: str = "multiregimen",
    nombre: str = "Multi-régimen",
) -> ResultadoMultiRegimen:
    """`operaciones(g)`: la tabla de operaciones de una candidata en el entrenamiento;
    `evaluar(g)`: la puntuación (y métricas) del grafo montado, en el mismo tramo. La candidata
    se puntúa con la gestión común; un grafo que no compila (`ValueError`) se descarta."""
    cfg = cfg or ConfigMultiRegimen()
    aptas: dict[str, Grafo] = {}
    descartadas: dict[str, str] = {}
    for c, g in candidatas.items():
        g = g.model_copy(update={"timeframe": tf})
        motivo = apta(g)
        if motivo:
            descartadas[c] = motivo
        else:
            aptas[c] = g
    puntuaciones: list[Puntuacion] = []
    puntuadas: dict[str, Grafo] = {}
    for c in list(aptas):
        try:
            gc = con_gestion_comun(aptas[c], cfg)
            puntuaciones += puntuar(c, operaciones(gc), cfg)
        except ValueError as e:
            descartadas[c] = f"no compila: {e}"
            del aptas[c]
            continue
        puntuadas[c] = gc
    opciones = elegir_opciones(puntuaciones, cfg)
    combinaciones: list[Combinacion] = []
    if not opciones:
        return ResultadoMultiRegimen(puntuaciones, opciones, [], None, descartadas, puntuadas)
    vistas: dict[tuple[tuple[tuple[str, str], str | None], ...], Combinacion] = {}

    def probar(eleccion: dict[tuple[str, str], str | None]) -> Combinacion | None:
        clave = tuple(sorted(eleccion.items(), key=lambda kv: (kv[0], kv[1] or "")))
        if clave in vistas:
            return vistas[clave]
        try:
            g = montar(eleccion, aptas, tf, cfg, id_=id_, nombre=nombre)
            punt, met = evaluar(g)
        except ValueError:
            return None
        comb = Combinacion(dict(eleccion), g, punt, met)
        vistas[clave] = comb
        combinaciones.append(comb)
        return comb

    eleccion: dict[tuple[str, str], str | None] = {k: v[0] for k, v in opciones.items()}
    mejor = probar(eleccion)
    for _ in range(cfg.vueltas):
        cambio = False
        for k in sorted(opciones):
            for alternativa in [*opciones[k], None]:  # también volver a la primera
                if eleccion.get(k) == alternativa:
                    continue
                prueba = copy.copy(eleccion)
                prueba[k] = alternativa
                comb = probar(prueba)
                if comb is not None and (mejor is None or comb.puntuacion > mejor.puntuacion):
                    mejor, eleccion, cambio = comb, prueba, True
        if not cambio:
            break
    return ResultadoMultiRegimen(
        puntuaciones, opciones, combinaciones, mejor, descartadas, puntuadas
    )
