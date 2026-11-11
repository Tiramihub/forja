"""Lo que el Copilot le cuenta al modelo: las reglas, el catálogo compacto y el grafo actual.

Claude Code recibe el catálogo entero. El modelo local, con poco contexto, recibe un resumen:
las fuentes, los tipos que ya usa el grafo, los imprescindibles para una estrategia completa y
los que el mensaje parece pedir.
"""

import json
import re
import unicodedata
from typing import Any

from core.graph.catalogo import CATALOGO, Catalogo, TipoNodo

FUNCIONES = ("editar", "explicar", "siguiente", "auditar", "informe")
# Las que nunca cambian el grafo, aunque el modelo devuelva operaciones.
SOLO_TEXTO = ("auditar", "informe")
# El Chat Ingeniero recuerda los últimos turnos, cada uno recortado.
MAX_TURNOS = 12
MAX_TEXTO_TURNO = 1500

# Sin estos no hay estrategia que valide: una entrada, su stop, su objetivo y su riesgo.
IMPRESCINDIBLES = (
    "orden.mercado",
    "salida.stop_atr",
    "salida.objetivo_r",
    "riesgo.porcentaje",
    "logica.cruza_arriba",
    "logica.cruza_abajo",
    "logica.comparar",
    "logica.y",
    "indicador.ema",
    "indicador.rsi",
    "indicador.atr",
)
MAX_TIPOS_LOCAL = 40

REGLAS = """\
Eres el Copilot de Forja, una plataforma para construir bots de trading como un grafo de nodos.
Hablas en español de España, directo y sin rodeos.

Cómo es un grafo:
- Cada nodo tiene un id (minúsculas, números, _ o -), un tipo del catálogo, sus entradas y sus
  parámetros.
- Una entrada se conecta a la salida de otro nodo: "ema_rapida" (su salida por defecto, la
  primera del catálogo), "bollinger.superior" (un puerto concreto) o una fuente de sistema:
  precio.close|open|high|low|tipico|mediano, tiempo.hora|dia_semana, mercado.spread|volumen_ticks.
  Ningún nodo puede llamarse precio, tiempo ni mercado.
- Los tipos de puerto tienen que encajar: serie, senal, evento, precio, tamano, entero, orden.
  senal y evento se convierten entre sí; una entrada serie admite precio, pero una entrada precio
  solo admite precio.
- Una orden (orden.*) recibe una señal. Cada salida (salida.*) y su único riesgo (riesgo.*) se
  conectan a la orden por la entrada "orden": {"entrada": "orden", "origen": "id_de_la_orden"}.
- Toda orden necesita un stop de pérdida y exactamente un riesgo. Sin ciclos ni nodos sueltos.
- La señal se calcula al cierre de la barra y se ejecuta en la apertura de la siguiente: nada
  mira el futuro.

Cómo respondes:
- Siempre con el JSON del esquema: "explicacion" (texto breve para el usuario) y "operaciones".
- Para cambiar el grafo usa solo estas operaciones, en orden:
  agregar_nodo (nodo, tipo, entradas, params), conectar (nodo, entrada, origen),
  cambiar_parametro (nodo, param, valor), eliminar (nodo) y
  cambiar_grafo (param: nombre, timeframe o simbolo_por_defecto; valor).
- Los valores van siempre como texto: "14", "2.5", "cierre". Los parámetros que no pongas
  quedan con su valor por defecto. Dentro de su rango del catálogo.
- Usa solo tipos, entradas y parámetros que estén en el catálogo de abajo.
- Cada operación lleva su "motivo" en una frase.
- Si te piden explicar algo o el siguiente paso, explica y deja "operaciones" vacía, salvo que
  te pidan el cambio.
- Nunca prometas resultados, pero tampoco añadas avisos sobre ellos: Forja ya pone su nota.
- No escribes código MQL ni operas.
"""


def _puertos(p: dict[str, Any]) -> str:
    return ", ".join(f"{k}:{v.value if hasattr(v, 'value') else v}" for k, v in p.items())


def _param(nombre: str, e: Any) -> str:
    if e.tipo == "opcion":
        rango = "|".join(e.opciones or ())
    else:
        rango = f"{e.min if e.min is not None else ''}..{e.max if e.max is not None else ''}"
    defecto = f"={e.por_defecto}" if e.por_defecto is not None else ""
    return f"{nombre}:{e.tipo}[{rango}]{defecto}"


def linea_de_tipo(t: TipoNodo) -> str:
    partes = [f"- {t.tipo}: {t.descripcion.split('. ')[0].rstrip('.')}."]
    if t.entradas:
        partes.append(f"entradas: {_puertos(t.entradas)}")
    if t.entradas_opcionales:
        partes.append(f"opcionales: {_puertos(t.entradas_opcionales)}")
    if t.salidas:
        partes.append(f"salidas: {_puertos(t.salidas)}")
    if t.params:
        partes.append("params: " + ", ".join(_param(k, e) for k, e in t.params.items()))
    return " | ".join(partes)


def _sin_tildes(x: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", x.lower()) if unicodedata.category(c) != "Mn"
    )


def tipos_para(
    mensaje: str, grafo: dict[str, Any], cat: Catalogo = CATALOGO, *, local: bool = False
) -> list[str]:
    """Los tipos que entran en el prompt: todos, o (modelo local) un resumen."""
    todos = [t for t in cat.tipos() if not cat.obtener(t).es_fuente]
    if not local:
        return todos
    elegidos = [t for t in IMPRESCINDIBLES if t in todos]
    elegidos += [n["tipo"] for n in grafo.get("nodos", []) if n.get("tipo") in todos]
    palabras = {w for w in re.findall(r"[a-z0-9]{3,}", _sin_tildes(mensaje))}
    puntos = []
    for t in todos:
        texto = _sin_tildes(f"{t} {cat.obtener(t).descripcion}")
        n = sum(1 for w in palabras if w in texto)
        if n:
            puntos.append((-n, t))
    elegidos += [t for _, t in sorted(puntos)]
    return list(dict.fromkeys(elegidos))[:MAX_TIPOS_LOCAL]


def sistema(
    mensaje: str, grafo: dict[str, Any], cat: Catalogo = CATALOGO, *, local: bool = False
) -> str:
    """El prompt de sistema: las reglas y el catálogo (entero o resumido)."""
    tipos = tipos_para(mensaje, grafo, cat, local=local)
    resumen = (
        f"\n(Catálogo resumido a {len(tipos)} tipos de {len(cat.tipos())}: usa solo estos.)"
        if local
        else ""
    )
    lineas = "\n".join(linea_de_tipo(cat.obtener(t)) for t in tipos)
    return f"{REGLAS}\nCatálogo de nodos{resumen}:\n{lineas}\n"


def mensaje_usuario(
    mensaje: str,
    grafo: dict[str, Any],
    funcion: str = "editar",
    *,
    resultados: dict[str, Any] | None = None,
    errores_previos: list[str] | None = None,
    reglas: list[str] | None = None,
    historial: list[tuple[str, str]] | None = None,
) -> str:
    """El mensaje: qué se pide, el grafo actual (sin lo que es solo del lienzo) y, si los hay, los
    resultados (nunca del holdout) y los errores del intento anterior."""
    if funcion not in FUNCIONES:
        raise ValueError(f"función desconocida: {funcion!r}")
    limpio = {k: v for k, v in grafo.items() if k != "lienzo"}
    limpio["nodos"] = [
        {k: v for k, v in n.items() if k not in ("posicion", "nota")}
        for n in grafo.get("nodos", [])
    ]
    pide = {
        "editar": "Cambia el grafo como pide el usuario.",
        "explicar": "Explica lo que pide el usuario sobre el grafo. Sin operaciones.",
        "siguiente": "Sugiere el siguiente paso más útil para mejorar esta estrategia.",
        "auditar": (
            "Audita esta estrategia (plan de la fase 6, §5). Las reglas fijas de Forja ya han "
            "encontrado lo que va abajo: no lo repitas, complétalo. Da tu opinión sobre la "
            "lógica (condiciones que casi nunca se cumplen, entradas y salidas que se pisan), el "
            "riesgo, el sobreajuste y si la idea tiene sentido en ese mercado y timeframe. Ordena "
            "lo más grave primero, con qué harías en cada punto. Es una opinión, no una prueba. "
            "Sin operaciones."
        ),
        "informe": (
            "Redacta el informe de diseño de esta estrategia para guardarlo en PDF: qué hace y "
            "por qué, las decisiones que se tomaron en la conversación, cómo entra, cómo sale y "
            "cómo gestiona el riesgo, y qué falta probar en Forja (backtest, validación, "
            "paridad). Con títulos de sección (## Título) y frases cortas. Sin promesas de "
            "resultados. Sin operaciones."
        ),
    }[funcion]
    partes = []
    if historial:
        partes.append("Conversación hasta ahora (Chat Ingeniero):")
        for rol, texto in historial[-MAX_TURNOS:]:
            quien = "Usuario" if rol == "usuario" else "Copilot"
            corto = texto.strip()
            if len(corto) > MAX_TEXTO_TURNO:
                corto = corto[:MAX_TEXTO_TURNO] + "…"
            partes.append(f"{quien}: {corto}")
        partes.append("")
    partes += [
        f"Tarea: {pide}",
        f"Usuario: {mensaje.strip()}",
        "Grafo actual:",
        json.dumps(limpio, ensure_ascii=False, separators=(",", ":")),
    ]
    if resultados:
        partes += ["Resultados (fuera del holdout):", json.dumps(resultados, ensure_ascii=False)]
    if reglas is not None:
        partes += (
            ["Reglas fijas de Forja:", *(f"- {r}" for r in reglas)]
            if reglas
            else ["Reglas fijas de Forja: no han encontrado nada."]
        )
    if errores_previos:
        partes += [
            "Tu propuesta anterior no pasó la validación. Corrígela y devuelve todas las "
            "operaciones de nuevo, desde el grafo actual:",
            *(f"- {e}" for e in errores_previos),
        ]
    return "\n".join(partes)
