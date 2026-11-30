"""Generador MQL determinista (§11): grafo → representación intermedia → plantillas → `.mq5`.

El mismo grafo da el mismo código, byte a byte: no entra la hora, ni el orden del JSON, ni
nada que no salga del grafo. Sin IA en esta ruta. La cabecera lleva los hashes y el grafo
(en Base64, para que el fichero sea ASCII), y con eso se hace la vuelta completa.

Las plantillas están en `mql/templates/`: el esqueleto del EA y una por tipo de nodo.
"""

import base64
import textwrap
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
from jinja2 import Environment, FileSystemLoader, StrictUndefined

import core
from core.canonico import json_canonico
from core.graph.esquema import Grafo
from core.graph.hash import forma, hash_completo, hash_logica
from core.graph.migrar import cargar
from core.ia import ENTRENADOS
from core.indicators.catalogo import HA_MEMORIA
from core.mql.ir import ErrorExportacion, NodoIR, OrdenIR, construir

__all__ = ["ErrorExportacion", "generar", "grafo_de_mq"]

GENERADOR_VERSION = "0.2.0"
PLANTILLAS = Path(__file__).resolve().parents[2] / "mql" / "templates"
LENGUAJES = ("mql5", "mql4")
# Nodos con su paridad real con el Strategy Tester aún pendiente (aparcada: ADR-0072, decisión 3).
# La exportación los genera, pero avisa.
SIN_PARIDAD_REAL = frozenset({"salida.roi", "salida.trailing_pct", "salida.senal_con_beneficio"})


def aviso_paridad(grafo: Any) -> str | None:
    """El aviso de exportar un grafo con nodos sin paridad real todavía, o None."""
    sin = sorted({n.tipo for n in grafo.nodos} & SIN_PARIDAD_REAL)
    if not sin:
        return None
    return (
        f"aviso: {', '.join(sin)} aún no tienen paridad real con el Strategy Tester "
        "(aparcada hasta entrar en MT5, ADR-0072): el EA puede no reproducir el motor"
    )


# Solo las de ventana: una EMA o una SMMA necesitarían toda la historia del otro indicador.
MEDIAS_SOBRE_ARRAY = ("indicador.sma", "indicador.lwma")
INICIO_GRAFO = "// forja-grafo-inicio"
FIN_GRAFO = "// forja-grafo-fin"
# Lo que `iMA` y compañía entienden como precio aplicado.
APLICADOS = {
    "close": "PRICE_CLOSE",
    "open": "PRICE_OPEN",
    "high": "PRICE_HIGH",
    "low": "PRICE_LOW",
    "tipico": "PRICE_TYPICAL",
    "mediano": "PRICE_MEDIAN",
}


def plantillas_de_nodos(lenguaje: str = "mql5") -> frozenset[str]:
    """Los tipos de nodo que tienen plantilla."""
    carpeta = PLANTILLAS / lenguaje / "nodos"
    return frozenset(f.name.removesuffix(".j2") for f in carpeta.glob("*.j2"))


def _entorno() -> Environment:
    return Environment(
        loader=FileSystemLoader(PLANTILLAS),
        undefined=StrictUndefined,
        autoescape=False,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )


def _aplicado(n: NodoIR, nodos: dict[str, NodoIR]) -> str:
    """Lo que recibe un indicador nativo como precio: el aplicado, o el handle de otro indicador
    nativo de una sola salida (MT5 lo calcula desde su primer valor, como `desde_validos`)."""
    fuente, puerto = n.refs["serie"]
    if fuente == "precio" and puerto in APLICADOS:
        return APLICADOS[puerto]
    origen = nodos.get(fuente)
    if origen is not None and origen.tipo.startswith("indicador.") and len(origen.salidas) == 1:
        return f"h_{fuente}"
    raise ErrorExportacion(
        f"{n.id}: un indicador sobre {fuente}.{puerto} no tiene equivalente en MQL: solo sobre "
        "el precio o sobre un indicador de una sola salida"
    )


def _adaptar_a_mql4(n: NodoIR, ventanas: list[str]) -> None:
    """MQL4 no tiene handles. Una media sobre otro indicador usa `iMAOnArray` sobre su array, que
    necesita un periodo más de barras. La DEMA y la TEMA se calculan sobre el cierre."""
    if n.tipo in ("indicador.dema", "indicador.tema") and n.extra["aplicado"] != "PRICE_CLOSE":
        raise ErrorExportacion(f"{n.id}: en MQL4 la {n.tipo} solo va sobre el cierre")
    if not n.extra["aplicado"].startswith("h_"):
        return
    if n.tipo not in MEDIAS_SOBRE_ARRAY:
        raise ErrorExportacion(f"{n.id}: MQL4 no calcula {n.tipo} sobre otro indicador")
    n.extra["e"] = n.e["serie"]
    ventanas.append(n.p["periodo"])


# Los nodos que calculan el régimen con la plantilla de filtro.regimen.
REGIMEN = ("filtro.regimen", "guardian.pausa_regimen", "riesgo.kelly_regimen", "ia.smart_router")
# Los riesgos que leen el estado del Guardian: el balance máximo o los cierres de su orden.
KELLY = ("riesgo.kelly", "riesgo.kelly_regimen")
RIESGO_CON_GUARDIAN = ("riesgo.modo_recuperacion", *KELLY)


def _con_coma(grafo: Grafo, nodo: str) -> bool:
    """Si el Self-Healer pasa a coma en papel: «pf_coma» > 0 en el grafo (la regla G14 ya
    comprobó que la orden es a mercado con stop y objetivo)."""
    n = next(x for x in grafo.nodos if x.id == nodo)
    v = n.params.get("pf_coma")
    return v is not None and float(getattr(v, "valor", 0.0)) > 0.0


def constantes_regimen() -> dict[str, Any]:
    """Lo que la plantilla del régimen escribe tal cual: la configuración del clasificador y las
    constantes del Hurst móvil con todas sus cifras, para que el EA haga las mismas cuentas."""
    import math

    from core.metrics.hurst import rs_esperado
    from core.regime.clasificador import ESTADOS, ConfigRegimen, tamanos_hurst

    cfg = ConfigRegimen()
    tam = [int(b) for b in tamanos_hurst(cfg.ventana_hurst)]
    lx = np.log(np.asarray(tam, np.float64))
    return {
        **{k: repr(v) for k, v in asdict(cfg).items()},
        "estados": list(ESTADOS),
        "minimo_choque": str(math.ceil(cfg.choque_cuantil * cfg.ventana_choque)),
        "tamanos": ", ".join(str(b) for b in tam),
        "lx": ", ".join(repr(float(x)) for x in lx),
        "log_e": ", ".join(repr(float(np.log(rs_esperado(b)))) for b in tam),
    }


def constantes_ia(modelo: dict[str, Any]) -> dict[str, Any]:
    """El modelo congelado (ADR-0043) como listas de literales de MQL, con todas sus cifras. Los
    árboles van en arrays planos, con los hijos ya en índices globales."""

    def lista(xs: list[Any], entero: bool = False) -> str:
        return ", ".join(str(int(v)) if entero else repr(float(v)) for v in xs)

    if modelo["tipo"] == "lstm":
        import base64

        datos = base64.b64decode(modelo["onnx"])
        return {
            "bytes": ", ".join(str(b) for b in datos),
            "secuencia": int(modelo["secuencia"]),
            "rasgos": int(modelo["rasgos"]),
        }
    if modelo["tipo"] == "qlearning":
        return {
            "tramos": int(modelo["tramos"]),
            "cortes": [lista(cs) for cs in modelo["cortes"]],
            "q": lista([v for fila in modelo["q"] for v in fila]),
        }
    if modelo["tipo"] == "enjambre":
        return {
            "modelos": [{"tipo": sub["tipo"], **constantes_ia(sub)} for sub in modelo["modelos"]]
        }
    if modelo["tipo"] == "hmm":
        return {
            "k": int(modelo["estados"]),
            "pi": lista(modelo["pi"]),
            "a": lista([v for fila in modelo["a"] for v in fila]),
            "mu": lista([v for fila in modelo["mu"] for v in fila]),
            "var": lista([v for fila in modelo["var"] for v in fila]),
            "media": lista(modelo["media"]),
            "desv": lista(modelo["desv"]),
        }
    if modelo["tipo"] == "perceptron":
        return {
            "media": lista(modelo["media"]),
            "desv": lista(modelo["desv"]),
            "pesos": lista(modelo["pesos"]),
            "sesgo": repr(float(modelo["sesgo"])),
            "k": len(modelo["pesos"]),
        }
    rasgo: list[int] = []
    umbral: list[float] = []
    izq: list[int] = []
    der: list[int] = []
    valor: list[float] = []
    raiz: list[int] = []
    for a in modelo["arboles"]:
        base = len(rasgo)
        raiz.append(base)
        rasgo += a["rasgo"]
        umbral += a["umbral"]
        izq += [i + base if i >= 0 else -1 for i in a["izq"]]
        der += [i + base if i >= 0 else -1 for i in a["der"]]
        valor += a["valor"]
    return {
        "rasgo": lista(rasgo, True),
        "umbral": lista(umbral),
        "izq": lista(izq, True),
        "der": lista(der, True),
        "valor": lista(valor),
        "raiz": lista(raiz, True),
        "arboles": len(raiz),
    }


def grafo_de_mq(texto: str) -> Grafo:
    """La vuelta completa: el grafo que lleva dentro un EA generado por Forja."""
    lineas = texto.splitlines()
    if INICIO_GRAFO not in lineas or FIN_GRAFO not in lineas:
        raise ErrorExportacion("este fichero no lo generó Forja: no lleva el grafo")
    trozos = lineas[lineas.index(INICIO_GRAFO) + 1 : lineas.index(FIN_GRAFO)]
    return cargar(base64.b64decode("".join(t.removeprefix("// ") for t in trozos)).decode("utf-8"))


def generar(grafo: Grafo, lenguaje: str = "mql5", auxiliar: dict[str, Any] | None = None) -> str:
    """`auxiliar`, solo para las pruebas. En un gestor, el tester no tiene quién abra a mano:
    `magico`, `sentido` y `lotes` de una posición en la barra siguiente a la primera de cada día.
    En un EA, `{"traza": True}` añade lo que necesita la prueba de reinicio y lo limita a demo.
    """
    if lenguaje not in LENGUAJES:
        raise ErrorExportacion(f"{lenguaje}: el generador no lo escribe")
    ea = construir(grafo)
    if lenguaje == "mql4" and ea.gestion:
        raise ErrorExportacion("un gestor solo se exporta a MQL5, de momento")
    if lenguaje == "mql4" and any(o.sanador for o in ea.ordenes):
        raise ErrorExportacion("el Self-Healer solo se exporta a MQL5, de momento")
    if lenguaje == "mql4" and (ea.usa_roi or ea.usa_trailing_pct or ea.usa_beneficio):
        raise ErrorExportacion(
            "las salidas de freqtrade (ADR-0072): solo se exporta a MQL5, de momento"
        )
    if lenguaje == "mql4" and any(n.tipo == "ia.lstm" for n in ea.series):
        raise ErrorExportacion("el LSTM solo se exporta a MQL5: corre como ONNX (ADR-0047)")
    # Cada EA tiene sus números mágicos, sacados de su lógica: nada que dependa de la máquina.
    ea.magico = int(hash_logica(grafo)[:7], 16)
    env = _entorno()
    nodos = {n.id: n for n in ea.series}
    for n in ea.series:
        if n.tipo in REGIMEN:
            n.extra["regimen"] = constantes_regimen()
        if n.tipo in ENTRENADOS:
            n.extra["ia"] = constantes_ia(n.extra["modelo"])
        if n.tipo == "indicador.heikin_ashi":
            n.extra["memoria"] = HA_MEMORIA
        if "serie" in n.refs and n.tipo.startswith("indicador."):
            n.extra["aplicado"] = _aplicado(n, nodos)
            if lenguaje == "mql4":
                _adaptar_a_mql4(n, ea.ventanas)

    def macro(n: NodoIR, nombre: str) -> str:
        # MQL4 solo tiene plantilla propia donde difiere: lo demás es igual en los dos.
        propia = f"{lenguaje}/nodos/{n.tipo}.j2"
        comun = f"mql5/nodos/{n.tipo}.j2"
        modulo: Any = env.select_template([propia, comun]).module
        texto: str = getattr(modulo, nombre)(n)
        return texto.rstrip("\n")

    prop = next((o.prop for o in ea.ordenes if o.prop), None)
    ks = next((o.ks for o in ea.ordenes if o.ks), None)

    def guardia(o: OrdenIR) -> str:
        """Lo que añade el Guardian a la condición de entrada de una orden."""
        if not o.guardian and prop is None and ks is None:
            return ""
        bloqueo = []
        if prop is not None:  # los límites de prop firm valen para todas las órdenes
            bloqueo.append("GuardianPropBloquea()")
        if ks is not None:  # y el kill switch, para toda la cuenta
            bloqueo.append("GuardianKsBloquea()")
        if o.regimen:
            bloqueo.append(f"{o.regimen.salidas['senal']}[0] == 0.0")
        if o.spread:
            bloqueo.append(f"GuardianSpreadAnomalo({o.indice})")
        if o.anomalias:
            bloqueo.append(f"GuardianAnomalia({o.indice})")
        if o.noticias:
            bloqueo.append(f"GuardianNoticias({o.indice})")
        if o.sanador and o.sanador.e:
            bloqueo.append(f"GuardianDesactivada({o.indice})")
        return f" && !GuardianPausada({o.indice}, {' || '.join(bloqueo) or 'false'})"

    def lotes(o: OrdenIR) -> str:
        """El lote del riesgo de la orden; el Self-Healer lo recorta si está degradada."""
        texto = macro(o.riesgo, "lotes")
        if ks is not None:
            texto = f"({texto}) * GuardianKsFactor()"
        if o.sanador:
            f = o.sanador.p["factor_lote"]
            texto = f"(GuardianDegradada({o.indice}) ? GuardianRecorte({texto}, {f}) : {texto})"
        return texto

    env.globals["macro"] = macro
    env.globals["guardia"] = guardia
    env.globals["lotes"] = lotes
    canonico = json_canonico(forma(grafo, "completo"))
    grafo_b64 = base64.b64encode(canonico.encode("utf-8")).decode("ascii")
    esqueleto = "gestor" if ea.gestion else "ea"
    texto = env.get_template(f"{lenguaje}/{esqueleto}.j2").render(
        ea=ea,
        auxiliar=auxiliar,
        lenguaje=lenguaje,
        guardian=any(o.guardian or o.riesgo.tipo in RIESGO_CON_GUARDIAN for o in ea.ordenes),
        prop=prop,
        ks=ks,
        kelly=[o.indice for o in ea.ordenes if o.riesgo.tipo in KELLY],
        anillo=[o.indice for o in ea.ordenes if o.riesgo.tipo in KELLY or o.sanador],
        sanador=[o for o in ea.ordenes if o.sanador],
        coma=[o for o in ea.ordenes if o.sanador and _con_coma(grafo, o.sanador.id)],
        arrays=sorted(
            {
                *ea.fuentes,
                *(a for n in [*ea.series, *ea.auxiliares] for a in n.salidas.values()),
            }
        ),
        calculados=sorted(a for n in [*ea.series, *ea.auxiliares] for a in n.salidas.values()),
        diagnostico=[
            {"nombre": f"{n.id}.{puerto}", "array": a}
            for n in sorted(ea.series, key=lambda x: x.id)
            for puerto, a in sorted(n.salidas.items())
        ],
        forja_version=core.__version__,
        generador_version=GENERADOR_VERSION,
        hash_logica=hash_logica(grafo),
        hash_completo=hash_completo(grafo),
        inicio_grafo=INICIO_GRAFO,
        fin_grafo=FIN_GRAFO,
        grafo_lineas=textwrap.wrap(grafo_b64, 90),
    )
    if not texto.isascii():  # el grafo va en Base64: lo demás debe ser ASCII
        raise ErrorExportacion("el código generado no es ASCII: revisa las plantillas")
    return texto
