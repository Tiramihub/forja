"""Supervisor de cartera y kill switch de la cartera (plan de la fase 6, §3; ADR-0048).

- **Estilo** de cada estrategia, por su huella: tendencia, reversión o híbrida (mixta o sin
  perfil).
- **Encendido por régimen:** cada estrategia lleva un `guardian.pausa_regimen` que la deja operar
  solo en los estados de su estilo (tendencia: tendencias; reversión: rangos y reversivo; híbrida:
  todos menos el choque). Cada EA lo calcula con su propio activo: no hace falta un EA aparte.
- **Reparto por estilo** (por defecto 40 % tendencia, 40 % reversión y 20 % híbridos), dividido
  entre las estrategias de cada estilo; lo de un estilo sin estrategias se reparte entre los otros.
- **Kill switch de la cartera:** los escalones de drawdown sobre la equity diaria del conjunto
  (aproximación por días: en el EA cada barra los mira con la equity de la cuenta).
"""

from typing import Literal

import numpy as np

from core.graph.esquema import Grafo, Nodo, ParamOpcion
from core.graph.huella import huella
from core.regime.clasificador import ESTADOS

Estilo = Literal["tendencia", "reversion", "hibrido"]
REPARTO = {"tendencia": 0.4, "reversion": 0.4, "hibrido": 0.2}
OPERA: dict[str, set[str]] = {
    "tendencia": {"tendencia_alcista", "tendencia_bajista"},
    "reversion": {"rango_tranquilo", "rango_volatil", "reversivo"},
    "hibrido": set(ESTADOS) - {"choque"},
}


def estilo_de(grafo: Grafo) -> Estilo:
    perfil = huella(grafo).perfil
    if perfil == "tendencia":
        return "tendencia"
    if perfil == "reversion":
        return "reversion"
    return "hibrido"


def reparto(estilos: list[Estilo], cuotas: dict[str, float] | None = None) -> np.ndarray:
    """El peso de cada estrategia: la cuota de su estilo entre las de ese estilo."""
    cuotas = dict(cuotas or REPARTO)
    presentes = {e for e in estilos}
    total = sum(v for k, v in cuotas.items() if k in presentes)
    w = np.array([cuotas[e] / total / estilos.count(e) for e in estilos])
    out: np.ndarray = w / w.sum()
    return out


def supervisar(grafo: Grafo, estilo: Estilo) -> Grafo:
    """El grafo con su pausa por régimen: fuera de los estados de su estilo, no abre. Si una orden
    ya tenía su pausa por régimen, se suman las exclusiones (una por orden, regla G13)."""
    opera = OPERA[estilo]
    ordenes = [n.id for n in grafo.nodos if n.tipo.startswith("orden.")]
    nodos = []
    con_pausa = set()
    for n in grafo.nodos:
        if n.tipo == "guardian.pausa_regimen":
            orden = n.entradas["orden"].split(".")[0]
            con_pausa.add(orden)
            params = dict(n.params)
            for e in ESTADOS:
                if e not in opera:
                    params[e] = ParamOpcion(valor="excluir")
            n = n.model_copy(update={"params": params})
        nodos.append(n)
    for o in ordenes:
        if o in con_pausa:
            continue
        nodos.append(
            Nodo(
                id=f"supervisor_{o}"[:41],
                tipo="guardian.pausa_regimen",
                entradas={"orden": o},
                params={
                    e: ParamOpcion(valor="operar" if e in opera else "excluir") for e in ESTADOS
                },
            )
        )
    return grafo.model_copy(update={"nodos": nodos})


def kill_switch_diario(
    rp: np.ndarray, escalones: list[tuple[float, str]]
) -> tuple[np.ndarray, dict[str, int]]:
    """Los retornos diarios del conjunto con el kill switch: cada día decide con la equity con
    que empieza (como el EA al abrir). Devuelve los retornos y los días en cada estado."""
    escalones = sorted((e for e in escalones if e[0] > 0), key=lambda e: e[0])
    out = np.zeros(len(rp))
    eq = 1.0
    pico = 1.0
    detenida = False
    dias = {"mitad": 0, "parada": 0, "detenida": 0}
    for t, r in enumerate(rp):
        pico = max(pico, eq)
        dd = (pico - eq) / pico * 100.0
        nivel = sum(1 for u, _ in escalones if dd >= u)
        acciones = {a for _, a in escalones[:nivel]}
        if "detener" in acciones:
            detenida = True
        if detenida:
            dias["detenida"] += 1
            continue
        if acciones & {"sin_nuevas", "cerrar_todo"}:
            # Sin entradas nuevas (y, al entrar en «cerrar todo», nada abierto): el día no se mueve.
            dias["parada"] += 1
            continue
        factor = 0.5 if "riesgo_mitad" in acciones else 1.0
        if factor < 1.0:
            dias["mitad"] += 1
        out[t] = r * factor
        eq *= 1.0 + out[t]
    return out, dias
