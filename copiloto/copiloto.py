"""El Copilot: una petición en español → operaciones validadas sobre el grafo (plan de la fase 6,
§4; ADR-0049).

El modelo propone; Forja aplica sobre una copia y valida. Si algo falla, le devuelve los errores
para que lo corrija, hasta `intentos` veces. Lo que sale de aquí con operaciones siempre da un
grafo válido; si no lo consigue, sale sin operaciones y con los errores.
"""

import time
from dataclasses import dataclass, field
from typing import Any

from pydantic import ValidationError

from copiloto import contexto
from copiloto.operaciones import Operacion, OperacionInvalida, aplicar, esquema_operacion
from copiloto.proveedores import ConReserva, NoDisponible, Proveedor, Respuesta
from core.graph.catalogo import CATALOGO, Catalogo

INTENTOS = 3


def esquema_respuesta() -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "explicacion": {"type": "string"},
            "operaciones": {"type": "array", "items": esquema_operacion()},
        },
        "required": ["explicacion", "operaciones"],
        "additionalProperties": False,
    }


@dataclass
class Intento:
    proveedor: str
    modelo: str
    segundos: float
    respuesta: dict[str, Any]
    errores: list[str]


@dataclass
class Propuesta:
    explicacion: str
    operaciones: list[Operacion]
    grafo: dict[str, Any] | None  # con todas las operaciones (válido); None si no hay ninguna
    proveedor: str
    modelo: str
    intentos: list[Intento] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    errores: list[str] = field(default_factory=list)  # si no consiguió un grafo válido
    sistemas: list[str] = field(default_factory=list)  # los prompts de sistema usados (registro)

    @property
    def segundos(self) -> float:
        return sum(i.segundos for i in self.intentos)


def _leer(datos: dict[str, Any]) -> tuple[str, list[Operacion]]:
    explicacion = str(datos.get("explicacion", "")).strip()
    ops = [Operacion.model_validate(o) for o in datos.get("operaciones", [])]
    return explicacion, ops


def _revisar(
    grafo: dict[str, Any], datos: dict[str, Any], funcion: str, cat: Catalogo
) -> tuple[str, list[Operacion], dict[str, Any] | None, list[str]]:
    """Lee la respuesta y la aplica. Devuelve los errores que hay que contarle al modelo."""
    try:
        explicacion, ops = _leer(datos)
    except ValidationError as e:
        return "", [], None, [f"la respuesta no sigue el esquema: {e.errors()[0]['msg']}"]
    if funcion in contexto.SOLO_TEXTO:
        ops = []
    if not ops:
        if funcion == "editar" and not explicacion:
            return "", [], None, ["no hay ni operaciones ni explicación"]
        return explicacion, [], None, []
    try:
        a = aplicar(grafo, ops, cat)
    except OperacionInvalida as e:
        return explicacion, ops, None, [str(e)]
    if not a.valido:
        return explicacion, ops, None, [str(x) for x in a.errores]
    return explicacion, ops, a.datos, []


def proponer(
    grafo: dict[str, Any],
    mensaje: str,
    proveedor: Proveedor,
    *,
    funcion: str = "editar",
    resultados: dict[str, Any] | None = None,
    reglas: list[str] | None = None,
    historial: list[tuple[str, str]] | None = None,
    intentos: int = INTENTOS,
    cat: Catalogo = CATALOGO,
) -> Propuesta:
    """`grafo`: el del lienzo, en bruto (puede no tener nodos todavía, para una idea nueva).
    `resultados`: los del backtest o la validación, nunca del holdout."""
    esquema = esquema_respuesta()
    sistema = contexto.sistema(mensaje, grafo, cat)
    sistema_local = contexto.sistema(mensaje, grafo, cat, local=True)
    actual: Proveedor = proveedor
    hechos: list[Intento] = []
    avisos: list[str] = []
    errores: list[str] = []
    explicacion = ""
    usados: list[str] = []
    ultimo: Respuesta | None = None
    for _ in range(max(intentos, 1)):
        texto = contexto.mensaje_usuario(
            mensaje,
            grafo,
            funcion,
            resultados=resultados,
            errores_previos=errores or None,
            reglas=reglas,
            historial=historial,
        )
        inicio = time.monotonic()
        if isinstance(actual, ConReserva):
            r = actual.pedir(sistema, texto, esquema, sistema_reserva=sistema_local)
            if r.proveedor != actual.principal.nombre and actual.reserva is not None:
                actual = actual.reserva  # no vuelve a esperar a Claude Code en cada reintento
                sistema = sistema_local
        else:
            r = actual.pedir(sistema, texto, esquema)
        ultimo = r
        avisos += [a for a in r.avisos if a not in avisos]
        explicacion, ops, nuevo, errores = _revisar(grafo, r.datos, funcion, cat)
        hechos.append(
            Intento(
                r.proveedor, r.modelo, r.segundos or time.monotonic() - inicio, r.datos, errores
            )
        )
        if sistema not in usados:
            usados.append(sistema)
        if not errores:
            return Propuesta(
                explicacion, ops, nuevo, r.proveedor, r.modelo, hechos, avisos, [], usados
            )
    assert ultimo is not None
    return Propuesta(
        explicacion or "No he conseguido una propuesta que pase la validación.",
        [],
        None,
        ultimo.proveedor,
        ultimo.modelo,
        hechos,
        avisos,
        errores,
        usados,
    )


__all__ = ["INTENTOS", "Intento", "NoDisponible", "Propuesta", "esquema_respuesta", "proponer"]
