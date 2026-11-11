"""GenomeLab (plan de la fase 7, §1; §12; ADR-0020): un algoritmo genético sobre la estructura y
los parámetros de una estrategia base.

- **El genoma es el grafo.** Cada mutación es una lista de operaciones (`core/graph/operaciones`,
  las mismas del Copilot) y cada hijo pasa el validador antes de evaluarse: un grafo que no valida
  no ocupa sitio. Mutaciones:
  - cambiar una media por otra de su familia (SMA, EMA, SMMA, LWMA, DEMA, TEMA, HMA), con su
    periodo;
  - añadir un filtro a la señal de una orden (régimen, horario o tendencia mayor) o quitar uno
    de los que puso GenomeLab;
  - cambiar una salida (stop por ATR o por porcentaje; objetivo en R, por ATR o trailing);
  - mover un parámetro numérico dentro de su rango.
- **Cruce:** el hijo toma los parámetros de los nodos que comparte con el otro padre (la mitad, al
  azar) y, a veces, las salidas enteras de una orden.
- **Aptitud:** la puntuación del objetivo (solo dentro de muestra) por (1 − λ · nodos de más sobre
  la base), para frenar la complejidad.
- **Selección:** élite de 2 y torneo de 3. Todo con una semilla: misma entrada, mismo resultado.

Aquí no se toca el registro ni el mercado: `evaluar(grafo)` lo pone quien llama
(`core/flujos/genoma.py`), que anota cada individuo como una prueba (ADR-0051).
"""

import copy
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from core.graph.catalogo import CATALOGO, Catalogo
from core.graph.esquema import Grafo
from core.graph.hash import hash_familia, hash_logica
from core.graph.migrar import cargar
from core.graph.operaciones import Operacion, OperacionInvalida, aplicar

MEDIAS = (
    "indicador.sma", "indicador.ema", "indicador.smma", "indicador.lwma", "indicador.dema",
    "indicador.tema", "indicador.hma",
)  # fmt: skip
STOPS = {"salida.stop_atr": {"multiplo": "2"}, "salida.stop_pct": {"pct": "1"}}
OBJETIVOS = {
    "salida.objetivo_r": {"multiplo": "2"},
    "salida.objetivo_atr": {"multiplo": "3"},
    "salida.trailing_atr": {"multiplo": "2.5"},
}
TODAS_STOPS = (*STOPS, "salida.stop_fijo")
TODOS_OBJETIVOS = (*OBJETIVOS, "salida.objetivo_fijo")
PREFIJO = "gen_"  # los nodos que añade GenomeLab: los únicos que también puede quitar
NO_MUTAR = frozenset({"magico", "lotes"})


class ConfigGenoma(BaseModel):
    """Respuesta 5 del plan de la fase 7."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    poblacion: int = Field(default=40, ge=4, le=500)
    generaciones: int = Field(default=15, ge=1, le=200)
    lambda_nodo: float = Field(default=0.02, ge=0.0, le=1.0)
    elite: int = Field(default=2, ge=0, le=20)
    torneo: int = Field(default=3, ge=2, le=10)
    prob_cruce: float = Field(default=0.5, ge=0.0, le=1.0)
    top: int = Field(default=5, ge=1, le=20)


@dataclass
class Evaluado:
    puntuacion: float
    metricas: dict[str, Any] = field(default_factory=dict)


@dataclass
class Individuo:
    datos: dict[str, Any]
    hash_logica: str
    hash_familia: str
    nodos: int
    generacion: int
    origen: str  # "base", "mutacion: …", "cruce + mutacion: …"
    puntuacion: float = 0.0
    aptitud: float = 0.0
    metricas: dict[str, Any] = field(default_factory=dict)


@dataclass
class ResultadoGenoma:
    base: Individuo
    individuos: list[Individuo]  # todos los evaluados, en el orden en que se evaluaron
    top: list[Individuo]  # los mejores de estructuras distintas
    historia: list[dict[str, float]]  # por generación: mejor y media de la aptitud
    descartados: int  # hijos que no validaron


def _grafo(datos: dict[str, Any]) -> Grafo:
    """Normalizado (cada referencia con su puerto), como lo pide el motor."""
    return cargar(datos)


def _id_nuevo(datos: dict[str, Any], base: str) -> str:
    ids = {n["id"] for n in datos["nodos"]}
    k = 1
    while f"{PREFIJO}{base}{k}" in ids:
        k += 1
    return f"{PREFIJO}{base}{k}"


def _op(**kw: Any) -> Operacion:
    return Operacion.model_validate({"motivo": "GenomeLab"} | kw)


def _ordenes(datos: dict[str, Any], cat: Catalogo) -> list[dict[str, Any]]:
    return [n for n in datos["nodos"] if (t := cat.buscar(n["tipo"])) and t.categoria == "orden"]


def _de_la_orden(datos: dict[str, Any], orden: str, tipos: tuple[str, ...]) -> list[dict[str, Any]]:
    return [
        n for n in datos["nodos"]
        if n["tipo"] in tipos and n.get("entradas", {}).get("orden", "").split(".")[0] == orden
    ]  # fmt: skip


def _cambiar_media(
    datos: dict[str, Any], rng: np.random.Generator, cat: Catalogo
) -> list[Operacion] | None:
    medias = [n for n in datos["nodos"] if n["tipo"] in MEDIAS]
    if not medias:
        return None
    n = medias[int(rng.integers(len(medias)))]
    otros = [t for t in MEDIAS if t != n["tipo"]]
    nuevo = otros[int(rng.integers(len(otros)))]
    periodo = n.get("params", {}).get("periodo", {}).get("valor", 20)
    periodo = max(2, int(periodo))
    salientes = [
        (m["id"], k, ref) for m in datos["nodos"] for k, ref in m.get("entradas", {}).items()
        if ref.split(".")[0] == n["id"]
    ]  # fmt: skip
    # Mismo id: las referencias siguen valiendo; se borra y se añade con el otro tipo.
    ops = [_op(op="eliminar", nodo=n["id"])]
    ops.append(_op(op="agregar_nodo", nodo=n["id"], tipo=nuevo,
                   entradas=[{"entrada": k, "origen": v} for k, v in n.get("entradas", {}).items()],
                   params=[{"param": "periodo", "valor": str(periodo)}]))  # fmt: skip
    ops += [_op(op="conectar", nodo=d, entrada=k, origen=ref) for d, k, ref in salientes]
    return ops


def _cambiar_salida(
    datos: dict[str, Any], rng: np.random.Generator, cat: Catalogo
) -> list[Operacion] | None:
    candidatos = []
    for o in _ordenes(datos, cat):
        for n in _de_la_orden(datos, o["id"], TODAS_STOPS):
            candidatos.append((n, STOPS))
        for n in _de_la_orden(datos, o["id"], TODOS_OBJETIVOS):
            candidatos.append((n, OBJETIVOS))
    if not candidatos:
        return None
    n, familia = candidatos[int(rng.integers(len(candidatos)))]
    otros = [t for t in familia if t != n["tipo"]]
    nuevo = otros[int(rng.integers(len(otros)))]
    return [
        _op(op="eliminar", nodo=n["id"]),
        _op(op="agregar_nodo", nodo=n["id"], tipo=nuevo, entradas=[
            {"entrada": "orden", "origen": n["entradas"]["orden"]}],
            params=[{"param": k, "valor": v} for k, v in familia[nuevo].items()]),
    ]  # fmt: skip


def _anadir_filtro(
    datos: dict[str, Any], rng: np.random.Generator, cat: Catalogo
) -> list[Operacion] | None:
    ordenes = [o for o in _ordenes(datos, cat) if "senal" in o.get("entradas", {})]
    if not ordenes:
        return None
    o = ordenes[int(rng.integers(len(ordenes)))]
    senal = o["entradas"]["senal"]
    clase = ("regimen", "horario", "tendencia")[int(rng.integers(3))]
    f = _id_nuevo(datos, "filtro")
    ops: list[Operacion] = []
    if clase == "regimen":
        estados = ("tendencia_alcista", "tendencia_bajista", "rango_tranquilo", "rango_volatil",
                   "choque", "reversivo", "paseo_aleatorio")  # fmt: skip
        fuera = rng.choice(len(estados), size=int(rng.integers(1, 3)), replace=False)
        excluir = [{"param": estados[i], "valor": "excluir"} for i in sorted(fuera)]
        ops.append(_op(op="agregar_nodo", nodo=f, tipo="filtro.regimen", params=excluir))
        salida = f"{f}.senal"
    elif clase == "horario":
        desde = int(rng.integers(0, 12))
        hasta = int(rng.integers(desde + 4, 25))
        horas = [
            {"param": "desde_hora", "valor": str(desde)},
            {"param": "hasta_hora", "valor": str(hasta)},
        ]
        ops.append(_op(op="agregar_nodo", nodo=f, tipo="filtro.horario", params=horas))
        salida = f
    else:
        lado = o.get("params", {}).get("direccion", {}).get("valor", "largo")
        media = _id_nuevo(datos, "tendencia")
        periodo = str(int(rng.choice([100, 150, 200])))
        ops.append(
            _op(op="agregar_nodo", nodo=media, tipo="indicador.ema",
                entradas=[{"entrada": "serie", "origen": "precio.close"}],
                params=[{"param": "periodo", "valor": periodo}])
        )  # fmt: skip
        operador = ">" if lado == "largo" else "<"
        ops.append(
            _op(op="agregar_nodo", nodo=f, tipo="logica.comparar",
                entradas=[{"entrada": "a", "origen": "precio.close"},
                          {"entrada": "b", "origen": media}],
                params=[{"param": "operador", "valor": operador}])
        )  # fmt: skip
        salida = f
    y = _id_nuevo({"nodos": [*datos["nodos"], {"id": f}]}, "y")
    ambas = [{"entrada": "a", "origen": senal}, {"entrada": "b", "origen": salida}]
    ops.append(_op(op="agregar_nodo", nodo=y, tipo="logica.y", entradas=ambas))
    ops.append(_op(op="conectar", nodo=o["id"], entrada="senal", origen=y))
    return ops


def _quitar_filtro(
    datos: dict[str, Any], rng: np.random.Generator, cat: Catalogo
) -> list[Operacion] | None:
    """Deshace un filtro de GenomeLab: la orden vuelve a leer la señal de antes."""
    por_id = {n["id"]: n for n in datos["nodos"]}
    candidatos = []
    for o in _ordenes(datos, cat):
        y = por_id.get(o.get("entradas", {}).get("senal", "").split(".")[0])
        if y is None or y["tipo"] != "logica.y" or not y["id"].startswith(PREFIJO):
            continue
        f = y["entradas"].get("b", "").split(".")[0]
        candidatos.append((o, y, f))
    if not candidatos:
        return None
    o, y, f = candidatos[int(rng.integers(len(candidatos)))]
    ops = [_op(op="conectar", nodo=o["id"], entrada="senal", origen=y["entradas"]["a"]),
           _op(op="eliminar", nodo=y["id"])]  # fmt: skip
    usado = any(
        ref.split(".")[0] == f for n in datos["nodos"] if n["id"] != y["id"]
        for ref in n.get("entradas", {}).values()
    )  # fmt: skip
    if f.startswith(PREFIJO) and not usado:
        ops.append(_op(op="eliminar", nodo=f))
        media = por_id.get(f, {}).get("entradas", {}).get("b", "").split(".")[0]
        if media.startswith(PREFIJO):
            ops.append(_op(op="eliminar", nodo=media))
    return ops


def _mover_parametro(
    datos: dict[str, Any], rng: np.random.Generator, cat: Catalogo
) -> list[Operacion] | None:
    opciones = []
    for n in datos["nodos"]:
        t = cat.buscar(n["tipo"])
        if t is None:
            continue
        for k, p in n.get("params", {}).items():
            e = t.params.get(k)
            if e is not None and e.tipo != "opcion" and k not in NO_MUTAR:
                opciones.append((n, k, p, e))
    if not opciones:
        return None
    n, k, p, e = opciones[int(rng.integers(len(opciones)))]
    actual = float(p["valor"])
    bajo = p.get("min") if p.get("min") is not None else e.min
    alto = p.get("max") if p.get("max") is not None else e.max
    nuevo = (
        actual * float(np.exp(rng.normal(0.0, 0.25))) if actual != 0 else float(rng.normal(0, 1))
    )
    if bajo is not None:
        nuevo = max(nuevo, float(bajo))
    if alto is not None:
        nuevo = min(nuevo, float(alto))
    paso = p.get("paso")
    if paso and p.get("min") is not None:
        nuevo = float(p["min"]) + round((nuevo - float(p["min"])) / float(paso)) * float(paso)
    if e.tipo == "int":
        nuevo = float(round(nuevo))
        if nuevo == actual:
            nuevo = actual + (1 if rng.random() < 0.5 else -1)
            if (bajo is not None and nuevo < bajo) or (alto is not None and nuevo > alto):
                return None
        texto = str(int(nuevo))
    else:
        nuevo = round(nuevo, 6)
        if nuevo == actual:
            return None
        texto = repr(nuevo)
    return [_op(op="cambiar_parametro", nodo=n["id"], param=k, valor=texto)]


MUTACIONES: dict[
    str, Callable[[dict[str, Any], np.random.Generator, Catalogo], list[Operacion] | None]
] = {
    "media": _cambiar_media,
    "salida": _cambiar_salida,
    "filtro +": _anadir_filtro,
    "filtro −": _quitar_filtro,
    "parametro": _mover_parametro,
}
PESOS = np.array([0.15, 0.2, 0.15, 0.1, 0.4])


def mutar(
    datos: dict[str, Any], rng: np.random.Generator, cat: Catalogo = CATALOGO, veces: int = 1
) -> tuple[dict[str, Any], list[str]] | None:
    """Un hijo válido con `veces` mutaciones, o None si no salió (lo dice el validador)."""
    hijo = copy.deepcopy(datos)
    hechas = []
    for _ in range(veces):
        nombre = list(MUTACIONES)[int(rng.choice(len(MUTACIONES), p=PESOS / PESOS.sum()))]
        ops = MUTACIONES[nombre](hijo, rng, cat)
        if not ops:
            continue
        try:
            a = aplicar(hijo, ops, cat)
        except OperacionInvalida:
            continue
        if not a.valido:
            continue
        hijo = a.datos
        hechas.append(nombre)
    return (hijo, hechas) if hechas else None


def cruzar(
    a: dict[str, Any], b: dict[str, Any], rng: np.random.Generator, cat: Catalogo = CATALOGO
) -> dict[str, Any]:
    """Los parámetros de los nodos comunes, mitad y mitad; y a veces las salidas de una orden."""
    hijo = copy.deepcopy(a)
    de_b = {n["id"]: n for n in b["nodos"]}
    for n in hijo["nodos"]:
        otro = de_b.get(n["id"])
        if otro is not None and otro["tipo"] == n["tipo"] and rng.random() < 0.5:
            n["params"] = copy.deepcopy(otro.get("params", {}))
    if rng.random() < 0.5:
        comunes = [o["id"] for o in _ordenes(hijo, cat) if o["id"] in de_b]
        if comunes:
            orden = comunes[int(rng.integers(len(comunes)))]
            tipos = (*TODAS_STOPS, *TODOS_OBJETIVOS)
            suyas = {n["id"] for n in _de_la_orden(hijo, orden, tipos)}
            otras = _de_la_orden(b, orden, tipos)
            if not ({n["id"] for n in otras} - suyas) & {n["id"] for n in hijo["nodos"]}:
                hijo["nodos"] = [n for n in hijo["nodos"] if n["id"] not in suyas]
                hijo["nodos"] += copy.deepcopy(otras)
    return hijo


def _individuo(datos: dict[str, Any], generacion: int, origen: str) -> Individuo:
    g = _grafo(datos)
    return Individuo(datos, hash_logica(g), hash_familia(g), len(g.nodos), generacion, origen)


def buscar(
    base: Grafo,
    evaluar: Callable[[Grafo], Evaluado],
    config: ConfigGenoma | None = None,
    *,
    semilla: int = 0,
    cat: Catalogo = CATALOGO,
    al_generar: Callable[[int, int], None] | None = None,
) -> ResultadoGenoma:
    """La búsqueda. `evaluar` da la puntuación dentro de muestra de un grafo; cada grafo distinto
    se evalúa una sola vez. `al_generar(generación, total)`: el avance."""
    cfg = config or ConfigGenoma()
    rng = np.random.default_rng(semilla)
    datos_base = base.model_dump(mode="json", exclude_none=True)
    vistos: dict[str, Individuo] = {}
    orden: list[Individuo] = []
    descartados = 0

    def evaluado(ind: Individuo) -> Individuo:
        if ind.hash_logica in vistos:
            return vistos[ind.hash_logica]
        e = evaluar(_grafo(ind.datos))
        ind.puntuacion, ind.metricas = e.puntuacion, e.metricas
        extra = max(0, ind.nodos - len(base.nodos))
        ind.aptitud = (
            ind.puntuacion * (1 - cfg.lambda_nodo * extra) if ind.puntuacion > 0 else ind.puntuacion
        )
        vistos[ind.hash_logica] = ind
        orden.append(ind)
        return ind

    primero = evaluado(_individuo(datos_base, 0, "base"))
    poblacion = [primero]
    intentos = 0
    while len(poblacion) < cfg.poblacion and intentos < cfg.poblacion * 20:
        intentos += 1
        r = mutar(datos_base, rng, cat, veces=int(rng.integers(1, 4)))
        if r is None:
            descartados += 1
            continue
        poblacion.append(evaluado(_individuo(r[0], 0, "mutacion: " + ", ".join(r[1]))))
    historia = [_fila(poblacion)]
    if al_generar:
        al_generar(0, cfg.generaciones)

    def torneo() -> Individuo:
        elegidos = rng.choice(len(poblacion), size=min(cfg.torneo, len(poblacion)), replace=False)
        mejor: Individuo = max((poblacion[int(i)] for i in elegidos), key=lambda x: x.aptitud)
        return mejor

    for gen in range(1, cfg.generaciones + 1):
        nueva = sorted(poblacion, key=lambda x: -x.aptitud)[: cfg.elite]
        intentos = 0
        while len(nueva) < cfg.poblacion and intentos < cfg.poblacion * 20:
            intentos += 1
            padre = torneo()
            datos = padre.datos
            prefijo = ""
            if rng.random() < cfg.prob_cruce:
                datos = cruzar(datos, torneo().datos, rng, cat)
                prefijo = "cruce + "
            r = mutar(datos, rng, cat, veces=int(rng.integers(1, 3)))
            if r is None:
                descartados += 1
                continue
            nueva.append(evaluado(_individuo(r[0], gen, prefijo + "mutacion: " + ", ".join(r[1]))))
        poblacion = nueva
        historia.append(_fila(poblacion))
        if al_generar:
            al_generar(gen, cfg.generaciones)

    top: list[Individuo] = []
    familias: set[str] = set()
    for ind in sorted(orden, key=lambda x: (-x.aptitud, x.hash_logica)):
        if ind.hash_familia not in familias and ind.aptitud > 0:
            top.append(ind)
            familias.add(ind.hash_familia)
        if len(top) == cfg.top:
            break
    return ResultadoGenoma(primero, orden, top, historia, descartados)


def _fila(poblacion: list[Individuo]) -> dict[str, float]:
    a = np.array([x.aptitud for x in poblacion])
    return {"mejor": float(a.max()), "media": float(a.mean())}
