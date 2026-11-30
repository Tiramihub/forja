"""El generador de grafos spot con las salidas del autor (fase 23, parte B; ADR-0072).

Amplía el de la fase 15 (`core/banco/generador.py`, que solo monta la entrada para binarias) con el
bloque `salidas` del esquema de fichas 2: stop, objetivo (ROI escalonado), trailing en %, salida por
señal y salida por tiempo. Es determinista y no usa IA. **El grafo JSON es la única fuente de
verdad**: aquí solo se escribe el grafo. El generador de la fase 15 no cambia.

- **Reglas de freqtrade** (`docs/bots23/lectura-freqtrade.md`), puestas aquí, sin nodos nuevos: si
  la señal de entrada y la de salida coinciden en la misma barra, no se entra (entrada = entrada y
  no salida) y no se sale (salida = salida y no entrada). Una posición por orden.
- **Las proporciones** de la ficha van en fracción, como freqtrade (0,10 = 10 %); `salida.stop_pct`
  las pide en %.
- **Riesgo:** el 1 % por operación con stop (`riesgo.porcentaje`); sin stop, lote fijo con la
  excepción declarada.
"""

from __future__ import annotations

from typing import Any

from core.banco.ficha import Ficha, Salidas
from core.banco.generador import (
    EXCEPCION_SIN_STOP,
    LADOS,
    EvaluacionFicha,
    Lado,
    Montaje,
    _Constructor,
    _metadatos,
    _nombre_grafo,
)
from core.graph.catalogo import CATALOGO
from core.graph.hash import hash_logica
from core.graph.migrar import GrafoInvalido, cargar
from core.graph.tipos import TipoPuerto

# Convención 3 de la fase 23 (ADR-0071): sin temporalidad declarada, estas cinco.
TEMPORALIDADES_SPOT = ("M5", "M15", "H1", "H4", "D1")
TF_FORJA = ("M1", "M5", "M15", "M30", "H1", "H4", "D1")
RIESGO_PCT = 1.0
PCT_INALCANZABLE = 100.0  # ROI sin escalón en 0 minutos: nada hasta el primer escalón


def _params_roi(salidas: Salidas) -> dict[str, Any]:
    esc = salidas.objetivo.escalones
    p: dict[str, Any] = {"neto": "si" if salidas.objetivo.neto else "no"}
    resto = list(esc)
    if resto and resto[0].minutos == 0:
        p["pct_0"] = resto.pop(0).pct
    else:
        p["pct_0"] = PCT_INALCANZABLE
    for i in range(1, 6):
        if i <= len(resto):
            p[f"minutos_{i}"], p[f"pct_{i}"] = resto[i - 1].minutos, resto[i - 1].pct
        else:
            p[f"minutos_{i}"], p[f"pct_{i}"] = 0, 0.0
    return p


def _es_precio(c: _Constructor, ref: str | None) -> bool:
    """Si la referencia es un precio (lo que pide `salida.stop_nivel`), no una serie cualquiera."""
    if ref is None:
        return False
    id_, _, puerto = ref.partition(".")
    tipo = (
        "precio" if id_ == "precio" else next((n["tipo"] for n in c.nodos if n["id"] == id_), None)
    )
    if tipo == "precio":
        return True
    t = CATALOGO.buscar(tipo) if tipo else None
    return t is not None and t.salidas.get(puerto) is TipoPuerto.PRECIO


def temporalidades_spot(ficha: Ficha) -> list[str] | None:
    """La declarada, o las cinco de la convención 3; `None` si Forja no tiene esa temporalidad."""
    if ficha.temporalidad is None:
        return list(TEMPORALIDADES_SPOT)
    return [ficha.temporalidad] if ficha.temporalidad in TF_FORJA else None


def montar_lado_autor(ficha: Ficha, lado: Lado) -> Montaje:
    """El grafo spot de un lado de la ficha (esquema 2) con las salidas del autor, o lo que falta.
    Con varias temporalidades, el grafo lleva la primera y la campaña cambia `timeframe`."""
    m = Montaje(lado)
    salidas = ficha.salidas
    arbol = ficha.entrada_larga if lado == "largo" else ficha.entrada_corta
    if salidas is None:
        m.faltas.append("esquema:sin bloque salidas (esquema 1)")
        return m
    if arbol is None:
        m.faltas.append("lado:sin árbol de entrada")
        return m
    if salidas.otras:
        m.faltas.append("salidas:otras")
        return m
    tfs = temporalidades_spot(ficha)
    if not tfs:
        m.faltas.append(f"temporalidad:{ficha.temporalidad}")
        return m
    c = _Constructor(ficha, lado, tfs)
    entrada = c.condicion(arbol)
    sps = salidas.salida_por_senal
    salida_arbol = None
    if sps is not None:
        salida_arbol = sps.arbol_largo if lado == "largo" else sps.arbol_corto
    salida = c.condicion(salida_arbol) if salida_arbol is not None else None
    m.supuestos = c.supuestos
    st = salidas.stop
    nivel_stop = None
    if st.tipo == "nivel":
        op = st.nivel_largo if lado == "largo" else st.nivel_corto
        if op is None:
            m.faltas.append(f"stop:en un nivel sin el del lado {lado}")
            return m
        nivel_stop = c.operando(op)
        if nivel_stop is not None and not _es_precio(c, nivel_stop):
            c.falta("stop:el nivel no es un precio (precio o nivel.*)")
    if entrada is None or c.faltas or (salida_arbol is not None and salida is None):
        m.faltas = c.faltas or ["condicion:sin señal"]
        return m
    senal_entrada, senal_salida = entrada, salida
    if salida is not None:
        # Señales en conflicto en la misma barra (freqtrade): ni entra ni sale.
        no_sal = c.nodo("no", "logica.no", {"a": salida})
        senal_entrada = c.nodo("y", "logica.y", {"a": entrada, "b": no_sal})
        no_ent = c.nodo("no", "logica.no", {"a": entrada})
        senal_salida = c.nodo("y", "logica.y", {"a": salida, "b": no_ent})
    nodos = list(c.nodos)

    def salida_de(id_: str, tipo: str, extra: dict[str, str] | None = None, **params: Any) -> None:
        entradas = {"orden": "orden", **(extra or {})}
        n: dict[str, Any] = {"id": id_, "tipo": tipo, "entradas": entradas}
        if params:
            n["params"] = {k: {"valor": v} for k, v in params.items()}
        nodos.append(n)

    nodos.append({"id": "orden", "tipo": "orden.mercado", "entradas": {"senal": senal_entrada},
                  "params": {"direccion": {"valor": lado}}})  # fmt: skip
    ob, tr = salidas.objetivo, salidas.trailing
    if st.tipo == "pct":  # la ficha, en fracción; el nodo, en %
        salida_de("stop", "salida.stop_pct", pct=round(float(st.valor or 0) * 100.0, 10))
    elif st.tipo == "atr":
        salida_de("stop", "salida.stop_atr", multiplo=st.valor, periodo_atr=st.periodo_atr)
    elif st.tipo == "nivel" and nivel_stop is not None:
        salida_de("stop", "salida.stop_nivel", {f"nivel_{lado}": nivel_stop})
    if ob.tipo == "roi":
        ignora = sps is not None and sps.ignorar_roi_con_entrada
        mantener = {"mantener": entrada} if ignora else None
        salida_de("roi", "salida.roi", mantener, **_params_roi(salidas))
    elif ob.tipo == "atr":
        salida_de("objetivo", "salida.objetivo_atr", multiplo=ob.valor, periodo_atr=ob.periodo_atr)
    elif ob.tipo == "r":
        if st.tipo == "ninguno":
            m.faltas.append("objetivo:en R sin stop")
            return m
        salida_de("objetivo", "salida.objetivo_r", multiplo=ob.valor)
    if tr is not None:
        salida_de("trailing", "salida.trailing_pct", pct=tr.pct, activar_pct=tr.activar_pct,
                  solo_tras_activar="si" if tr.solo_tras_activar else "no")  # fmt: skip
    if senal_salida is not None and sps is not None:
        if sps.solo_con_beneficio:
            salida_de("sale", "salida.senal_con_beneficio", {"senal": senal_salida},
                      margen_pct=sps.margen_pct)  # fmt: skip
        else:
            salida_de("sale", "salida.senal_contraria", {"senal": senal_salida})
    if salidas.tiempo_barras:
        salida_de("fin", "salida.tiempo", modo="barras", barras=salidas.tiempo_barras)
    if st.tipo != "ninguno":
        salida_de("riesgo", "riesgo.porcentaje", riesgo_pct=RIESGO_PCT)
    else:
        salida_de("riesgo", "riesgo.lote_fijo", lotes=0.01)
    hay_stop = st.tipo != "ninguno" or tr is not None

    def datos(id_: str) -> dict[str, Any]:
        d: dict[str, Any] = {
            "schema_version": "1.1",
            "id": id_,
            "nombre": _nombre_grafo(ficha, lado),
            "timeframe": tfs[0],
            "nodos": nodos,
            "lienzo": {"notas": [{"id": "banco", "posicion": [0, 0],
                                  "texto": _metadatos(ficha, lado, tfs, c.supuestos)}]},
        }  # fmt: skip
        if not hay_stop:
            d["excepcion_sin_stop"] = EXCEPCION_SIN_STOP
        return d

    try:
        h = hash_logica(cargar(datos("autor")))
        final = datos(f"autor-{h[:16]}")
        grafo = cargar(final)
    except GrafoInvalido as e:
        m.faltas = [f"validacion:{x.codigo} {x.mensaje}" for x in e.errores]
        return m
    m.datos, m.grafo, m.hash = final, grafo, hash_logica(grafo)
    return m


def causas_spot(ficha: Ficha) -> list[str]:
    """Por qué no entra una ficha a montarse en spot con sus salidas (ADR-0072)."""
    out: list[str] = []
    for b in ficha.bloqueos_duros("spot"):
        if b.startswith("marca "):
            out.append(f"marca:{b.split()[1]}")
        elif "ambigüedades" in b:
            out.append("ambiguedad")
        elif "orden pendiente" in b:
            out.append("orden_pendiente")
        elif "sin árbol" in b:
            out.append("sin_arbol")
        elif "otras" in b:
            out.append("salidas:otras")
        else:  # pragma: no cover
            out.append(f"bloqueo:{b}")
    if ficha.salidas is None:
        out.append("esquema:1")
    if temporalidades_spot(ficha) is None:
        out.append(f"temporalidad:{ficha.temporalidad}")
    ms = ficha.montable_spot
    if ms.decision == "no":
        out.append("decision:no")
    elif ms.decision is None and ms.propuesta != "si":
        out.append(f"propuesta:{ms.propuesta}")
    return out


def evaluar_ficha_spot(ficha: Ficha) -> EvaluacionFicha:
    """El camino spot de la evaluación (ADR-0072): bloqueos de spot (la rejilla, la martingala y
    promediar a la baja sí bloquean), decisión o propuesta de `montable_spot`, y cada lado montado
    con sus salidas."""
    causas = causas_spot(ficha)
    ev = EvaluacionFicha(ficha.id, "fuera", causas=causas)
    if causas:
        ev.causa = causas[0]
        if causas == ["propuesta:duda"]:
            ev.estado = "duda"
        return ev
    ev.temporalidades = temporalidades_spot(ficha) or []
    for lado in LADOS:
        if (ficha.entrada_larga if lado == "largo" else ficha.entrada_corta) is not None:
            ev.lados[lado] = montar_lado_autor(ficha, lado)
    if any(x.montado for x in ev.lados.values()):
        ev.estado = "montable"
    else:
        ev.causa = "pieza_falta"
        ev.causas = ["pieza_falta"]
    return ev
