"""El Copilot (plan de la fase 6, §4): operaciones sobre el grafo, el contexto y el bucle de
reintentos con el validador. Con un proveedor falso que responde lo que se le guiona."""

import json
from pathlib import Path
from typing import Any

import pytest

from copiloto import contexto
from copiloto.copiloto import esquema_respuesta, proponer
from copiloto.operaciones import (
    Operacion,
    OperacionInvalida,
    aplicar,
    grafo_vacio,
)
from copiloto.proveedores import ConReserva, NoDisponible, Respuesta

REF = Path(__file__).resolve().parents[1] / "paridad" / "estrategias" / "01_cruce_ema.json"


def grafo() -> dict[str, Any]:
    datos: dict[str, Any] = json.loads(REF.read_text(encoding="utf-8"))
    return datos


def op(**kw: Any) -> Operacion:
    return Operacion.model_validate({"motivo": "prueba"} | kw)


def test_cambiar_un_parametro_conserva_su_rango() -> None:
    g = grafo()
    g["nodos"][0]["params"]["periodo"] = {"valor": 20, "min": 5, "max": 50, "paso": 5,
                                          "optimizable": True}  # fmt: skip
    a = aplicar(g, [op(op="cambiar_parametro", nodo="rapida", param="periodo", valor="10")])
    assert a.valido
    assert a.datos["nodos"][0]["params"]["periodo"] == {"valor": 10, "min": 5, "max": 50,
                                                        "paso": 5, "optimizable": True}  # fmt: skip
    assert g["nodos"][0]["params"]["periodo"]["valor"] == 20  # el original no cambia


def test_agregar_conectar_y_eliminar() -> None:
    ops = [
        op(op="agregar_nodo", nodo="filtro_rsi", tipo="indicador.rsi",
           entradas=[{"entrada": "serie", "origen": "precio.close"}],
           params=[{"param": "periodo", "valor": "14"}]),
        op(op="agregar_nodo", nodo="rsi_bajo", tipo="logica.comparar",
           entradas=[{"entrada": "a", "origen": "filtro_rsi"},
                     {"entrada": "b", "origen": "rapida"}]),
        op(op="eliminar", nodo="rsi_bajo"),
        op(op="eliminar", nodo="filtro_rsi"),
        op(op="cambiar_grafo", param="timeframe", valor="H4"),
    ]  # fmt: skip
    a = aplicar(grafo(), ops)
    assert a.valido, a.errores
    assert a.datos["timeframe"] == "H4" and len(a.datos["nodos"]) == 10


def test_lo_que_no_valida_sale_con_sus_errores() -> None:
    # Quitar el stop deja la orden sin stop (G09); el validador lo dice.
    a = aplicar(grafo(), [op(op="eliminar", nodo="stop_compra")])
    assert not a.valido and any(e.codigo == "G09" for e in a.errores)


@pytest.mark.parametrize(
    ("operacion", "mensaje"),
    [
        ({"op": "cambiar_parametro", "nodo": "nadie", "param": "periodo", "valor": "1"}, "nadie"),
        ({"op": "cambiar_parametro", "nodo": "rapida", "param": "longitud", "valor": "1"},
         "tiene: periodo"),
        ({"op": "cambiar_parametro", "nodo": "rapida", "param": "periodo", "valor": "abc"},
         "no es un número"),
        ({"op": "cambiar_parametro", "nodo": "rapida", "param": "periodo", "valor": "2.5"},
         "entero"),
        ({"op": "agregar_nodo", "nodo": "rapida", "tipo": "indicador.ema"}, "ya hay"),
        ({"op": "agregar_nodo", "nodo": "x", "tipo": "indicador.inventado"}, "no existe"),
        ({"op": "cambiar_grafo", "param": "id", "valor": "otro"}, "solo cambia"),
    ],
)  # fmt: skip
def test_operaciones_sin_sentido(operacion: dict[str, Any], mensaje: str) -> None:
    with pytest.raises(OperacionInvalida, match=mensaje):
        aplicar(grafo(), [op(**operacion)])


def test_contexto_completo_y_resumido() -> None:
    completo = contexto.sistema("", grafo())
    resumido = contexto.sistema("una estrategia con bandas de bollinger", grafo(), local=True)
    assert "indicador.bollinger" in completo and "guardian.kill_switch" in completo
    assert "indicador.bollinger" in resumido and "guardian.kill_switch" not in resumido
    assert "salida.stop_fijo" in resumido  # el grafo ya lo usa
    assert len(resumido) < len(completo) / 1.5
    texto = contexto.mensaje_usuario("hola", grafo() | {"lienzo": {"notas": []}})
    assert "lienzo" not in texto and "rapida" in texto


class Guion:
    """Un proveedor falso: devuelve una respuesta tras otra y guarda lo que le preguntan."""

    nombre = "claude_code"

    def __init__(self, *respuestas: dict[str, Any], falla: str | None = None) -> None:
        self.respuestas = list(respuestas)
        self.falla = falla
        self.mensajes: list[str] = []
        self.sistemas: list[str] = []

    def pedir(
        self, sistema: str, mensaje: str, esquema: dict[str, Any], *, web: bool = False
    ) -> Respuesta:
        if self.falla:
            raise NoDisponible(self.falla)
        self.mensajes.append(mensaje)
        self.sistemas.append(sistema)
        return Respuesta(self.respuestas.pop(0), self.nombre, "falso", 0.0)


CAMBIO = {"op": "cambiar_parametro", "nodo": "rapida", "param": "periodo", "valor": "10",
          "motivo": "más rápida"}  # fmt: skip
SIN_STOP = {"op": "eliminar", "nodo": "stop_compra", "motivo": "sobra"}


def test_una_propuesta_valida_a_la_primera() -> None:
    p = proponer(
        grafo(), "EMA rápida de 10", Guion({"explicacion": "Hecho.", "operaciones": [CAMBIO]})
    )
    assert p.grafo is not None and not p.errores and len(p.intentos) == 1
    assert p.grafo["nodos"][0]["params"]["periodo"]["valor"] == 10


def test_corrige_con_los_errores_del_validador() -> None:
    g = Guion(
        {"explicacion": "Quito el stop.", "operaciones": [SIN_STOP]},
        {"explicacion": "Mejor cambio la media.", "operaciones": [CAMBIO]},
    )
    p = proponer(grafo(), "simplifica", g)
    assert p.grafo is not None and len(p.intentos) == 2
    assert "G09" in g.mensajes[1] and "no pasó la validación" in g.mensajes[1]


def test_sin_grafo_valido_no_hay_operaciones() -> None:
    malo = {"explicacion": "Quito el stop.", "operaciones": [SIN_STOP]}
    p = proponer(grafo(), "quita el stop", Guion(malo, malo, malo))
    assert p.operaciones == [] and p.grafo is None and p.errores and len(p.intentos) == 3


def test_explicar_no_cambia_nada() -> None:
    explica = Guion({"explicacion": "Cruce de medias.", "operaciones": []})
    p = proponer(grafo(), "¿qué hace?", explica, funcion="explicar")
    assert p.explicacion == "Cruce de medias." and p.grafo is None and not p.errores


def test_una_idea_desde_cero() -> None:
    ops = [
        {"op": "agregar_nodo", "nodo": "rapida", "tipo": "indicador.ema", "motivo": "m",
         "entradas": [{"entrada": "serie", "origen": "precio.close"}],
         "params": [{"param": "periodo", "valor": "20"}]},
        {"op": "agregar_nodo", "nodo": "lenta", "tipo": "indicador.ema", "motivo": "m",
         "entradas": [{"entrada": "serie", "origen": "precio.close"}],
         "params": [{"param": "periodo", "valor": "50"}]},
        {"op": "agregar_nodo", "nodo": "sube", "tipo": "logica.cruza_arriba", "motivo": "m",
         "entradas": [{"entrada": "a", "origen": "rapida"}, {"entrada": "b", "origen": "lenta"}]},
        {"op": "agregar_nodo", "nodo": "compra", "tipo": "orden.mercado", "motivo": "m",
         "entradas": [{"entrada": "senal", "origen": "sube"}]},
        {"op": "agregar_nodo", "nodo": "stop", "tipo": "salida.stop_atr", "motivo": "m",
         "entradas": [{"entrada": "orden", "origen": "compra"}],
         "params": [{"param": "multiplo", "valor": "2"}]},
        {"op": "agregar_nodo", "nodo": "riesgo", "tipo": "riesgo.porcentaje", "motivo": "m",
         "entradas": [{"entrada": "orden", "origen": "compra"}],
         "params": [{"param": "riesgo_pct", "valor": "1"}]},
    ]  # fmt: skip
    p = proponer(
        grafo_vacio(), "cruce de medias", Guion({"explicacion": "Listo.", "operaciones": ops})
    )
    assert p.grafo is not None, p.errores
    assert len(p.grafo["nodos"]) == 6


def test_con_claude_code_caido_responde_el_local_con_su_catalogo_resumido() -> None:
    local = Guion({"explicacion": "Hecho.", "operaciones": [CAMBIO]})
    local.nombre = "ollama"
    p = proponer(grafo(), "EMA de 10", ConReserva(Guion(falla="sin cupo"), local))
    assert p.proveedor == "ollama" and p.grafo is not None
    assert "sin cupo" in p.avisos[0] and "Catálogo resumido" in local.sistemas[0]


def test_el_esquema_es_plano() -> None:
    texto = json.dumps(esquema_respuesta())
    assert "anyOf" not in texto and "oneOf" not in texto


def test_auditar_pasa_las_reglas_fijas_y_no_cambia_el_grafo() -> None:
    g = Guion({"explicacion": "Opinión.", "operaciones": [CAMBIO]})
    p = proponer(grafo(), "Audita", g, funcion="auditar", reglas=["riesgo_alto [compra] 3 %"])
    assert p.operaciones == [] and p.grafo is None and p.explicacion == "Opinión."
    assert "Reglas fijas de Forja:" in g.mensajes[0] and "riesgo_alto" in g.mensajes[0]
