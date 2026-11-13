"""Los patrones de la campaña como grafos (plan de la fase 9, §5).

Cada patrón de la radiografía (`core/quantlab/mercado.py`) que se puede operar con la regla de
ejecución de Forja (señal al cierre de *t*, entrada en la apertura de *t + 1*) se escribe aquí con
nodos del catálogo. La campaña mide el retorno de la barra *t + 1* (de su apertura a su cierre)
donde la señal del grafo es cierta, y la estrategia entra en esa misma barra y sale una barra
después: lo que se mide es lo que se opera, sin una segunda copia de la lógica.

- Los grupos que se saben al abrir la barra (hora, día, mes, sesión) miran la **barra siguiente**
  con `filtro.calendario`.
- Los que se saben al cerrarla (rachas, momentum, volatilidad, rangos, velas, RSI, régimen) miran
  la barra de la señal.

**Lo que se deja fuera.** Los gaps se saben en la apertura de la misma barra que miden, así que
con la entrada en *t + 1* no se pueden operar. Las divergencias del RSI necesitan el mínimo móvil de
una serie, que el catálogo no tiene: quedan para cuando lo tenga.
"""

from dataclasses import dataclass, field
from typing import Any

from core.data.remuestreo import TF_NS
from core.graph.esquema import Grafo
from core.graph.migrar import cargar
from core.regime.clasificador import ESTADOS

# Entra en la huella de la campaña: si cambian los patrones, es otra campaña.
# 2: retornos sobre el precio medio (ADR-0056).
VERSION = "2"
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
SECCIONES = (
    "hora", "dia_semana", "calendario", "sesiones", "rachas", "momentum", "volatilidad", "rangos",
    "velas", "senales", "regimenes",
)  # fmt: skip
P_O, P_H, P_L, P_C = "precio.open", "precio.high", "precio.low", "precio.close"


@dataclass(frozen=True)
class PatronCampana:
    seccion: str
    nombre: str
    nodos: tuple[dict[str, Any], ...] = field(compare=False)  # el último se llama «senal»

    @property
    def clave(self) -> str:
        return f"{self.seccion}:{self.nombre}"


def _v(x: Any) -> dict[str, Any]:
    return {"valor": x}


def _n(
    id_: str, tipo: str, entradas: dict[str, str] | None = None, **params: Any
) -> dict[str, Any]:
    nodo: dict[str, Any] = {
        "id": id_, "tipo": tipo, "params": {k: _v(v) for k, v in params.items()}
    }  # fmt: skip
    if entradas:
        nodo["entradas"] = entradas
    return nodo


def _cal(campo: str, desde: int, hasta: int, id_: str = "senal") -> dict[str, Any]:
    return _n(id_, "filtro.calendario", campo=campo, desde=desde, hasta=hasta, barra="siguiente")


def _cmp(id_: str, a: str, op: str, b: str) -> dict[str, Any]:
    return _n(id_, "logica.comparar", {"a": a, "b": b}, operador=op)


def _cte(id_: str, valor: float) -> dict[str, Any]:
    return _n(id_, "matematica.constante", valor=valor)


def _y(id_: str, a: str, b: str) -> dict[str, Any]:
    return _n(id_, "logica.y", {"a": a, "b": b})


def _racha(k: int, op: str) -> tuple[dict[str, Any], ...]:
    """Las `k` últimas barras, esta incluida, cerraron por encima (o por debajo) de su apertura."""
    nodos: list[dict[str, Any]] = [_cmp("b0", P_C, op, P_O)]
    for j in range(1, k):
        nodos.append(_n(f"c{j}", "logica.hace_n", {"serie": P_C}, barras=j))
        nodos.append(_n(f"o{j}", "logica.hace_n", {"serie": P_O}, barras=j))
        nodos.append(_cmp(f"b{j}", f"c{j}", op, f"o{j}"))
    previo = "b0"
    for j in range(1, k):
        nodos.append(_y("senal" if j == k - 1 else f"y{j}", previo, f"b{j}"))
        previo = f"y{j}"
    return tuple(nodos)


def _retorno() -> list[dict[str, Any]]:
    """El retorno de la barra, de su apertura a su cierre: (c - o) / o."""
    return [
        _n("cuerpo", "matematica.operacion", {"a": P_C, "b": P_O}, operacion="resta"),
        _n("ret", "matematica.operacion", {"a": "cuerpo", "b": P_O}, operacion="division"),
    ]


def _grande(op: str) -> tuple[dict[str, Any], ...]:
    """Más de 2 desviaciones de los 100 retornos anteriores (sin el de la barra)."""
    return tuple(
        [
            *_retorno(),
            _n("desv", "indicador.desviacion", {"serie": "ret"}, periodo=100),
            _n("previa", "logica.hace_n", {"serie": "desv"}, barras=1),
            _cte("dos", 2.0 if op == ">" else -2.0),
            _n("umbral", "matematica.operacion", {"a": "previa", "b": "dos"}, operacion="producto"),
            _cmp("senal", "ret", op, "umbral"),
        ]
    )


def _rango_rel(op: str, valor: float) -> tuple[dict[str, Any], ...]:
    return (
        _n("rango", "matematica.operacion", {"a": P_H, "b": P_L}, operacion="resta"),
        _n("atr", "indicador.atr", periodo=14),
        _n("rel", "matematica.operacion", {"a": "rango", "b": "atr"}, operacion="division"),
        _cte("k", valor),
        _cmp("senal", "rel", op, "k"),
    )


def _vela(cual: str) -> tuple[dict[str, Any], ...]:
    rango = _n("rango", "matematica.operacion", {"a": P_H, "b": P_L}, operacion="resta")
    if cual == "doji":
        return (
            rango,
            _n("cuerpo", "matematica.operacion", {"a": P_C, "b": P_O}, operacion="resta"),
            _n("abs", "matematica.absoluto", {"serie": "cuerpo"}),
            _n("rel", "matematica.operacion", {"a": "abs", "b": "rango"}, operacion="division"),
            _cte("k", 0.1),
            _cmp("senal", "rel", "<", "k"),
        )
    if cual == "martillo":
        return (
            rango,
            _n("bajo", "matematica.min_max", {"a": P_O, "b": P_C}, operacion="min"),
            _n("mecha", "matematica.operacion", {"a": "bajo", "b": P_L}, operacion="resta"),
            _n("rel", "matematica.operacion", {"a": "mecha", "b": "rango"}, operacion="division"),
            _cte("k", 0.6),
            _cmp("senal", "rel", ">", "k"),
        )
    if cual == "estrella":
        return (
            rango,
            _n("alto", "matematica.min_max", {"a": P_O, "b": P_C}, operacion="max"),
            _n("mecha", "matematica.operacion", {"a": P_H, "b": "alto"}, operacion="resta"),
            _n("rel", "matematica.operacion", {"a": "mecha", "b": "rango"}, operacion="division"),
            _cte("k", 0.6),
            _cmp("senal", "rel", ">", "k"),
        )
    # Envolvente alcista: sube, cierra sobre la apertura anterior, abre bajo el cierre anterior y
    # la anterior no subió.
    return (
        _cmp("sube", P_C, ">", P_O),
        _n("o1", "logica.hace_n", {"serie": P_O}, barras=1),
        _n("c1", "logica.hace_n", {"serie": P_C}, barras=1),
        _cmp("sobre", P_C, ">", "o1"),
        _cmp("bajo", P_O, "<", "c1"),
        _cmp("no_subio", "c1", "<=", "o1"),
        _y("y1", "sube", "sobre"),
        _y("y2", "bajo", "no_subio"),
        _y("senal", "y1", "y2"),
    )


def patrones(tf: str = "H1") -> list[PatronCampana]:
    """Los patrones operables, en el orden de la radiografía. Las horas van de un periodo en uno:
    en H4 solo hay seis."""
    paso_h = max(1, TF_NS[tf] // (3600 * 10**9))
    p: list[PatronCampana] = []

    def add(seccion: str, nombre: str, nodos: tuple[dict[str, Any], ...]) -> None:
        p.append(PatronCampana(seccion, nombre, nodos))

    if paso_h < 24:
        for h in range(0, 24, paso_h):
            add("hora", f"{h:02d}:00", (_cal("hora", h, h),))
    for d in range(7):
        add("dia_semana", DIAS[d], (_cal("dia_semana", d, d),))
    for k in range(12):
        add("calendario", MESES[k], (_cal("mes", k + 1, k + 1),))
    add("calendario", "primeros 5 días del mes", (_cal("dia_mes", 1, 5),))
    add("calendario", "últimos 5 días del mes", (_cal("dia_mes", 26, 31),))
    if paso_h < 24:
        for nombre, desde, hasta in (("Asia (00-08)", 0, 7), ("Londres (08-13)", 8, 12),
                                     ("Solape y Nueva York (13-21)", 13, 20),
                                     ("Cierre (21-24)", 21, 23)):  # fmt: skip
            add("sesiones", nombre, (_cal("hora", desde, hasta),))
    for k in (3, 5):
        add("rachas", f"tras {k} barras al alza", _racha(k, ">"))
        add("rachas", f"tras {k} barras a la baja", _racha(k, "<"))
    add("momentum", "tras una barra al alza", (_cmp("senal", P_C, ">", P_O),))
    add("momentum", "tras una barra grande al alza", _grande(">"))
    add("momentum", "tras una barra grande a la baja", _grande("<"))
    pct = _n("pct", "indicador.percentil_atr", periodo_atr=14, ventana=101)
    add("volatilidad", "volatilidad baja (ATR en el 20 % inferior)",
        (pct, _cte("k", 20.0), _cmp("senal", "pct", "<=", "k")))  # fmt: skip
    add("volatilidad", "volatilidad alta (ATR en el 20 % superior)",
        (pct, _cte("k", 80.0), _cmp("senal", "pct", ">=", "k")))  # fmt: skip
    add("rangos", "barra estrecha (< 0,5 ATR)", _rango_rel("<", 0.5))
    add("rangos", "barra ancha (> 2 ATR)", _rango_rel(">", 2.0))
    add("velas", "doji (cuerpo < 10 %)", _vela("doji"))
    add("velas", "martillo (mecha inferior > 60 %)", _vela("martillo"))
    add("velas", "estrella fugaz (mecha superior > 60 %)", _vela("estrella"))
    add("velas", "envolvente alcista", _vela("envolvente"))
    rsi = _n("rsi", "indicador.rsi", {"serie": P_C}, periodo=14)
    add("senales", "RSI < 30", (rsi, _cte("k", 30.0), _cmp("senal", "rsi", "<", "k")))
    add("senales", "RSI > 70", (rsi, _cte("k", 70.0), _cmp("senal", "rsi", ">", "k")))
    for e in ESTADOS:
        params = {x: _v("operar" if x == e else "excluir") for x in ESTADOS}
        add("regimenes", e, ({"id": "senal", "tipo": "filtro.regimen", "params": params},))
    return p


def juntar(pats: list[PatronCampana]) -> PatronCampana:
    """Varios patrones a la vez (Y): los nodos de cada uno con su prefijo, y su `senal` final la de
    todos. Las parejas de la campaña binaria (fase 10) se abren así en el lienzo."""
    if len(pats) == 1:
        return pats[0]
    nodos: list[dict[str, Any]] = []
    finales = []
    for k, p in enumerate(pats):
        pre = f"p{k + 1}_"
        ids = {n["id"] for n in p.nodos}

        def ren(ref: str, pre: str = pre, ids: set[str] = ids) -> str:
            base = ref.partition(".")[0]
            return pre + ref if base in ids else ref

        for n in p.nodos:
            nuevo = {**n, "id": pre + n["id"]}
            if "entradas" in n:
                nuevo["entradas"] = {k2: ren(v) for k2, v in n["entradas"].items()}
            nodos.append(nuevo)
        finales.append(pre + "senal")
    previo = finales[0]
    for k, f in enumerate(finales[1:], 1):
        nombre = "senal" if k == len(finales) - 1 else f"y{k}"
        nodos.append(_y(nombre, previo, f))
        previo = nombre
    return PatronCampana(
        " + ".join(p.seccion for p in pats), " + ".join(p.nombre for p in pats), tuple(nodos)
    )


def grafo(
    pat: PatronCampana,
    lado: str,
    tf: str,
    *,
    stop_atr: float = 2.0,
    simbolo: str | None = None,
    horizonte: int = 1,
) -> Grafo:
    """La estrategia mínima de un patrón: entra en la barra siguiente a la señal, en la dirección
    de la ventaja, y la mantiene mientras la barra siguiente siga en el grupo; sale en la apertura
    de la primera que no lo está. Es la salida por tiempo al horizonte medido (una barra), renovada
    mientras dura el grupo: así opera cada barra que mide la radiografía, y en un grupo de barras
    seguidas (todo un martes) paga un solo coste. Stop de `stop_atr` ATR (regla G09) y 0,01 lotes.
    Los parámetros van congelados: nada que optimizar.

    Con `horizonte` > 1 (fase 12) sale por tiempo, `horizonte` barras después de entrar, como el
    retorno medido."""
    base = [
        _n("orden", "orden.mercado", {"senal": "senal"}, direccion=lado),
        _n("riesgo", "riesgo.lote_fijo", {"orden": "orden"}, lotes=0.01),
        _n("stop", "salida.stop_atr", {"orden": "orden"}, multiplo=stop_atr),
    ]
    if horizonte > 1:
        cola = [*base, _n("salida", "salida.tiempo", {"orden": "orden"}, modo="barras",
                          barras=horizonte)]  # fmt: skip
    else:  # el mismo orden de nodos que en la fase 9: la misma estrategia, la misma identidad
        cola = [
            _n("fuera", "logica.no", {"a": "senal"}),
            *base,
            _n("salida", "salida.senal_contraria", {"orden": "orden", "senal": "fuera"}),
        ]
    nodos = [dict(n) for n in pat.nodos] + cola
    sufijo = f"-h{horizonte}" if horizonte > 1 else ""
    texto = f"{lado}, a {horizonte} barras" if horizonte > 1 else lado
    datos: dict[str, Any] = {
        "schema_version": "1.1",
        "id": f"campana-{pat.seccion.replace(' + ', '-')}-{lado}{sufijo}",
        "nombre": f"Campaña: {pat.nombre} ({texto})",
        "timeframe": tf,
        "nodos": nodos,
    }
    if simbolo:
        datos["simbolo_por_defecto"] = simbolo
    return cargar(datos)
