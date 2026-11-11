"""Operaciones sobre el grafo: las del Copilot (spec §6; plan de la fase 6, §4) y las mutaciones de
GenomeLab (plan de la fase 7, §1). Viven en `core/` porque no dependen de la IA.

El modelo nunca escribe el grafo: propone una lista de operaciones con un esquema fijo. Forja las
aplica sobre una copia y la pasa por el validador de `core/`. Lo que llega al lienzo siempre es un
grafo válido, y cada operación se puede aceptar o no por separado.

Los valores van siempre como texto (`"14"`, `"2.5"`, `"cierre"`): así el esquema es el mismo para
Claude Code y para Ollama, y aquí se convierten al tipo que dice el catálogo.
"""

import copy
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from core.graph.catalogo import CATALOGO, Catalogo
from core.graph.validar import ErrorGrafo, validar_datos

TipoOperacion = Literal[
    "agregar_nodo", "conectar", "cambiar_parametro", "eliminar", "cambiar_grafo"
]
CAMPOS_DEL_GRAFO = ("nombre", "timeframe", "simbolo_por_defecto")


class Conexion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    entrada: str
    origen: str  # "ema_rapida", "bollinger.superior" o una fuente: "precio.close"


class Valor(BaseModel):
    model_config = ConfigDict(extra="forbid")
    param: str
    valor: str


class Operacion(BaseModel):
    """Una edición. Qué campos usa cada una:

    - `agregar_nodo`: `nodo` (id nuevo), `tipo`, `entradas` y `params` (lo que falte, por defecto).
    - `conectar`: `nodo`, `entrada` y `origen` (también cambia un cable que ya estaba).
    - `cambiar_parametro`: `nodo`, `param` y `valor`.
    - `eliminar`: `nodo` (y los cables que salían de él).
    - `cambiar_grafo`: `param` (nombre, timeframe o simbolo_por_defecto) y `valor`.
    """

    model_config = ConfigDict(extra="forbid")
    op: TipoOperacion
    nodo: str = ""
    tipo: str = ""
    entrada: str = ""
    origen: str = ""
    param: str = ""
    valor: str = ""
    entradas: list[Conexion] = Field(default_factory=list)
    params: list[Valor] = Field(default_factory=list)
    motivo: str = ""  # por qué, en una frase: se ve en el lienzo junto a la diferencia


class OperacionInvalida(ValueError):
    def __init__(self, indice: int, mensaje: str) -> None:
        super().__init__(f"operación {indice + 1}: {mensaje}")
        self.indice = indice


def esquema_operacion() -> dict[str, Any]:
    """El esquema JSON de una operación, plano (sin anyOf) para que lo siga también Ollama."""
    texto = {"type": "string"}
    return {
        "type": "object",
        "properties": {
            "op": {"type": "string", "enum": list(TipoOperacion.__args__)},  # type: ignore[attr-defined]
            "nodo": texto,
            "tipo": texto,
            "entrada": texto,
            "origen": texto,
            "param": texto,
            "valor": texto,
            "entradas": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"entrada": texto, "origen": texto},
                    "required": ["entrada", "origen"],
                    "additionalProperties": False,
                },
            },
            "params": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"param": texto, "valor": texto},
                    "required": ["param", "valor"],
                    "additionalProperties": False,
                },
            },
            "motivo": texto,
        },
        "required": ["op", "motivo"],
        "additionalProperties": False,
    }


def _convertir(valor: str, tipo_param: str, nombre: str) -> int | float | str:
    v = valor.strip()
    if tipo_param == "opcion":
        return v
    try:
        x = float(v.replace(",", "."))
    except ValueError as e:
        raise ValueError(f"{nombre}={valor!r} no es un número") from e
    if tipo_param == "int":
        if not x.is_integer():
            raise ValueError(f"{nombre}={valor!r} tiene que ser un número entero")
        return int(x)
    return int(x) if x.is_integer() and "." not in v and "," not in v else x


def _param(datos: dict[str, Any], tipo: str, nombre: str, valor: str, cat: Catalogo) -> None:
    t = cat.buscar(tipo)
    if t is None:
        raise ValueError(f"el tipo {tipo!r} no existe en el catálogo")
    espec = t.params.get(nombre)
    if espec is None:
        validos = ", ".join(t.params) or "ninguno"
        raise ValueError(f"{tipo} no tiene el parámetro {nombre!r} (tiene: {validos})")
    actual = datos.get(nombre)
    nuevo = _convertir(valor, espec.tipo, nombre)
    if isinstance(actual, dict):
        datos[nombre] = actual | {"valor": nuevo}  # conserva min, max, paso y optimizable
    else:
        datos[nombre] = {"valor": nuevo}


def _por_defecto(tipo: str, cat: Catalogo) -> dict[str, Any]:
    t = cat.obtener(tipo)
    return {k: {"valor": e.por_defecto} for k, e in t.params.items() if e.por_defecto is not None}


def aplicar_una(datos: dict[str, Any], op: Operacion, cat: Catalogo = CATALOGO) -> None:
    """Aplica una operación sobre el grafo en bruto (dict), en el sitio. Lanza ValueError si la
    operación no tiene sentido; si el grafo queda mal, eso lo dice luego el validador."""
    nodos: list[dict[str, Any]] = datos.setdefault("nodos", [])
    por_id = {n["id"]: n for n in nodos}

    def nodo(id_: str) -> dict[str, Any]:
        if id_ not in por_id:
            raise ValueError(f"no hay ningún nodo {id_!r}")
        return por_id[id_]

    if op.op == "agregar_nodo":
        if not op.nodo or not op.tipo:
            raise ValueError("agregar_nodo necesita nodo (el id) y tipo")
        if op.nodo in por_id:
            raise ValueError(f"ya hay un nodo {op.nodo!r}")
        if cat.buscar(op.tipo) is None:
            raise ValueError(f"el tipo {op.tipo!r} no existe en el catálogo")
        params = _por_defecto(op.tipo, cat)
        for p in op.params:
            _param(params, op.tipo, p.param, p.valor, cat)
        nuevo: dict[str, Any] = {"id": op.nodo, "tipo": op.tipo}
        if op.entradas:
            nuevo["entradas"] = {c.entrada: c.origen for c in op.entradas}
        if params:
            nuevo["params"] = params
        nodos.append(nuevo)
    elif op.op == "conectar":
        if not op.nodo or not op.entrada or not op.origen:
            raise ValueError("conectar necesita nodo, entrada y origen")
        nodo(op.nodo).setdefault("entradas", {})[op.entrada] = op.origen
    elif op.op == "cambiar_parametro":
        if not op.param:
            raise ValueError("cambiar_parametro necesita param")
        n = nodo(op.nodo)
        _param(n.setdefault("params", {}), n["tipo"], op.param, op.valor, cat)
    elif op.op == "eliminar":
        nodo(op.nodo)
        datos["nodos"] = [n for n in nodos if n["id"] != op.nodo]
        for n in datos["nodos"]:
            ent = n.get("entradas", {})
            for k in [k for k, v in ent.items() if v.split(".")[0] == op.nodo]:
                del ent[k]
        lienzo = datos.get("lienzo")
        if isinstance(lienzo, dict):
            grupos = []
            for g in lienzo.get("grupos", []):
                g["nodos"] = [x for x in g["nodos"] if x != op.nodo]
                if g["nodos"]:
                    grupos.append(g)
            lienzo["grupos"] = grupos
    else:  # cambiar_grafo
        if op.param not in CAMPOS_DEL_GRAFO:
            raise ValueError(f"cambiar_grafo solo cambia {', '.join(CAMPOS_DEL_GRAFO)}")
        datos[op.param] = op.valor.strip() or None


@dataclass
class Aplicado:
    datos: dict[str, Any]  # el grafo en bruto con las operaciones
    errores: list[ErrorGrafo]  # los del validador (vacío: válido)

    @property
    def valido(self) -> bool:
        return not self.errores


def aplicar(grafo: dict[str, Any], ops: list[Operacion], cat: Catalogo = CATALOGO) -> Aplicado:
    """Todas las operaciones, en orden, sobre una copia; luego el validador entero."""
    datos = copy.deepcopy(grafo)
    for i, op in enumerate(ops):
        try:
            aplicar_una(datos, op, cat)
        except ValueError as e:
            raise OperacionInvalida(i, str(e)) from e
    return Aplicado(datos, validar_datos(datos, cat))


def grafo_vacio(
    id_: str = "nueva", nombre: str = "Estrategia nueva", tf: str = "H1"
) -> dict[str, Any]:
    """El punto de partida de una idea sin grafo: sin nodos (solo valida al añadirlos)."""
    return {"schema_version": "1.1", "id": id_, "nombre": nombre, "timeframe": tf, "nodos": []}
