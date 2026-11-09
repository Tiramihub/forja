"""Fusionador, ingeniería inversa y «Recrear como EA» del Quant Lab (plan de la fase 5, §4).

- **Fusionador:** junta varias señales (todas, alguna o un mínimo de votos) y da la **nota de
  diversidad**: el número efectivo de señales independientes, (Σλ)² / Σλ², con los autovalores λ
  de la matriz de correlación de las señales. Dos señales que disparan a la vez cuentan como una.
- **Ingeniería inversa:** el usuario marca las barras donde quiere señales y se buscan, en el
  espacio de los parámetros optimizables, los que dan señales más cerca de las marcas (F1 con una
  tolerancia en barras). Cada combinación probada cuenta en el registro: es selección.
- **Recrear como EA:** la señal pasa a ser la de una orden a mercado, con un riesgo y unas salidas
  de partida (las que propone el MAE/MFE si las hay) que el usuario completa.
"""

from dataclasses import dataclass
from typing import Literal

import numpy as np

from core.engine.compilar import evaluar_series
from core.engine.mercado import Mercado
from core.graph.catalogo import CATALOGO
from core.graph.esquema import Grafo
from core.graph.migrar import cargar
from core.graph.validar import partir_referencia
from core.optimize.espacio import Espacio, Indice, Valor
from core.optimize.metodos import sobol
from core.quantlab import Salidas

ModoFusion = Literal["todas", "alguna", "votos"]
CATEGORIAS_DE_ESTRATEGIA = ("orden", "salida", "riesgo", "guardian", "gestion")


# --- señales de un grafo ------------------------------------------------------------------------


def normalizar(grafo: Grafo, puerto: str) -> str:
    """`nodo` → `nodo.salida_por_defecto`; `nodo.puerto` se queda igual."""
    partes = partir_referencia(puerto)
    nodos = {n.id: n for n in grafo.nodos}
    if partes is None or partes[0] not in nodos:
        raise ValueError(f"{puerto}: no es un puerto del grafo")
    if partes[1] is not None:
        return puerto
    defecto = CATALOGO.obtener(nodos[partes[0]].tipo).salida_por_defecto
    if defecto is None:
        raise ValueError(f"{puerto}: el nodo no tiene una salida por defecto")
    return f"{partes[0]}.{defecto}"


def senal_de(grafo: Grafo, puerto: str, m: Mercado) -> np.ndarray:
    """La serie booleana de `nodo.puerto` (o `nodo`, su salida por defecto) en ese mercado."""
    ev = evaluar_series(grafo, m)
    s: np.ndarray = np.asarray(ev.resolver(normalizar(grafo, puerto)), dtype=float) != 0.0
    return s


def puertos_de_senal(grafo: Grafo) -> list[str]:
    """Los puertos de señal o de evento del grafo, para elegir qué estudiar."""
    salida = []
    for n in grafo.nodos:
        tipo = CATALOGO.obtener(n.tipo)
        for p, t in tipo.salidas.items():
            if t.value in ("senal", "evento"):
                salida.append(f"{n.id}.{p}")
    return salida


# --- Fusionador ---------------------------------------------------------------------------------


def fusionar(senales: list[np.ndarray], modo: ModoFusion, minimo: int = 2) -> np.ndarray:
    x = np.vstack([np.asarray(s, bool) for s in senales])
    if modo == "todas":
        out: np.ndarray = x.all(axis=0)
    elif modo == "alguna":
        out = x.any(axis=0)
    else:
        out = x.sum(axis=0) >= minimo
    return out


@dataclass
class Diversidad:
    n_senales: int
    n_efectivo: float  # de 1 (todas iguales) a n_senales (independientes)
    correlaciones: list[list[float]]


def diversidad(senales: list[np.ndarray]) -> Diversidad:
    """Nota de diversidad: el número efectivo de señales independientes. Una señal que nunca
    dispara (o siempre) no aporta: cuenta como 0."""
    x = np.vstack([np.asarray(s, float) for s in senales])
    vivas = x.std(axis=1) > 0
    k = len(senales)
    corr = np.eye(k)
    if vivas.sum() >= 2:
        c = np.corrcoef(x[vivas])
        idx = np.flatnonzero(vivas)
        for a, i in enumerate(idx):
            for b, j in enumerate(idx):
                corr[i, j] = c[a, b]
    if vivas.sum() == 0:
        return Diversidad(k, 0.0, corr.tolist())
    sub = corr[np.ix_(vivas, vivas)]
    lam = np.clip(np.linalg.eigvalsh(sub), 0.0, None)
    n_ef = float(lam.sum() ** 2 / (lam**2).sum()) if (lam**2).sum() > 0 else 1.0
    return Diversidad(k, n_ef, np.round(corr, 6).tolist())


# --- ingeniería inversa -------------------------------------------------------------------------


@dataclass
class Coincidencia:
    params: dict[str, Valor]
    f1: float
    precision: float  # señales cerca de una marca / señales
    exhaustividad: float  # marcas con una señal cerca / marcas
    senales: int


def coincidencia(
    senal: np.ndarray, marcas: np.ndarray, tolerancia: int
) -> tuple[float, float, float]:
    """(F1, precisión, exhaustividad) de los eventos de `senal` frente a las barras marcadas."""
    eventos = np.flatnonzero(np.asarray(senal, bool) & ~np.r_[False, np.asarray(senal, bool)[:-1]])
    marcas = np.asarray(sorted(set(int(x) for x in marcas)), np.int64)
    if len(eventos) == 0 or len(marcas) == 0:
        return 0.0, 0.0, 0.0
    cerca_de_marca = np.abs(eventos[:, None] - marcas[None, :]) <= tolerancia
    precision = float(cerca_de_marca.any(axis=1).mean())
    exhaustividad = float(cerca_de_marca.any(axis=0).mean())
    f1 = (
        0.0
        if precision + exhaustividad == 0
        else 2 * precision * exhaustividad / (precision + exhaustividad)
    )
    return f1, precision, exhaustividad


def buscar_parametros(
    grafo: Grafo,
    puerto: str,
    m: Mercado,
    marcas: np.ndarray,
    *,
    tolerancia: int = 2,
    presupuesto: int = 200,
    semilla: int = 0,
) -> tuple[list[Coincidencia], list[Indice], Espacio]:
    """Las 5 combinaciones más cercanas a las marcas, y todas las probadas (para el registro)."""
    espacio = Espacio.desde_grafo(grafo)
    if not espacio.dims:
        raise ValueError("el grafo no tiene parámetros optimizables: no hay nada que buscar")
    combos = sobol(espacio, presupuesto, semilla)
    if espacio.actual not in combos:
        combos = [espacio.actual, *combos[: presupuesto - 1]]
    resultados = []
    for idx in combos:
        g = espacio.aplicar(grafo, idx)
        s = senal_de(g, puerto, m)
        f1, pr, ex = coincidencia(s, marcas, tolerancia)
        resultados.append(Coincidencia(espacio.valores(idx), f1, pr, ex, int(s.sum())))
    orden = sorted(range(len(resultados)), key=lambda i: (-resultados[i].f1, i))
    return [resultados[i] for i in orden[:5]], combos, espacio


# --- Recrear como EA ------------------------------------------------------------------------------


def recrear_como_ea(
    grafo: Grafo, puerto: str, direccion: Literal["largo", "corto"], salidas: Salidas | None
) -> Grafo:
    """Una estrategia con la señal como entrada: los nodos de cálculo del grafo, sin sus órdenes
    ni salidas, y una orden a mercado con un riesgo y unas salidas de partida. Si el Quant Lab
    propuso stop y objetivo (en ATR), van esos; si no, 2 y 3 ATR. El usuario las completa."""
    puerto = normalizar(grafo, puerto)
    datos = grafo.model_dump(mode="json", exclude_none=True)
    # Solo lo que la señal necesita: lo demás (la otra orden y su lógica) quedaría suelto.
    por_id = {n["id"]: n for n in datos["nodos"]}
    necesarios: set[str] = set()
    pendientes = [puerto.split(".")[0]]
    while pendientes:
        nid = pendientes.pop()
        if nid in necesarios or nid not in por_id:
            continue
        necesarios.add(nid)
        for ref in por_id[nid].get("entradas", {}).values():
            partes = partir_referencia(ref)
            if partes is not None:
                pendientes.append(partes[0])
    datos["nodos"] = [n for n in datos["nodos"] if n["id"] in necesarios]
    datos["nodos"] = [
        n
        for n in datos["nodos"]
        if CATALOGO.obtener(n["tipo"]).categoria not in CATEGORIAS_DE_ESTRATEGIA
    ]
    stop = salidas.stop_atr if salidas else 2.0
    objetivo = salidas.objetivo_atr if salidas else 3.0
    ids = {n["id"] for n in datos["nodos"]}

    def libre(base: str) -> str:
        k, nombre = 1, base
        while nombre in ids:
            k += 1
            nombre = f"{base}_{k}"
        ids.add(nombre)
        return nombre

    orden, riesgo, s_id, o_id = libre("entrada"), libre("riesgo"), libre("stop"), libre("objetivo")
    datos["nodos"] += [
        {"id": orden, "tipo": "orden.mercado", "entradas": {"senal": puerto},
         "params": {"direccion": {"valor": direccion}}},
        {"id": riesgo, "tipo": "riesgo.lote_fijo", "entradas": {"orden": orden},
         "params": {"lotes": {"valor": 0.01}}},
        {"id": s_id, "tipo": "salida.stop_atr", "entradas": {"orden": orden},
         "params": {"multiplo": {"valor": stop}, "periodo_atr": {"valor": 14}}},
        {"id": o_id, "tipo": "salida.objetivo_atr", "entradas": {"orden": orden},
         "params": {"multiplo": {"valor": objetivo}, "periodo_atr": {"valor": 14}}},
    ]  # fmt: skip
    datos["id"] = f"{grafo.id}-ea"
    datos["nombre"] = f"{grafo.nombre} (recreada como EA)"
    datos.pop("lienzo", None)
    return cargar(datos)
