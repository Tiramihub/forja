"""El Bot Legendario (ADR-0022) y el Chat Ingeniero (plan de la fase 6, §6), con proveedores
falsos: la investigación con búsqueda, el grafo montado desde la idea y el historial."""

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from api.app import crear_app
from copiloto import contexto
from copiloto.copiloto import proponer
from copiloto.legendario import Preguntas, legendario
from copiloto.proveedores import ConReserva, NoDisponible, Respuesta
from tests.unit.test_copiloto import CAMBIO, Guion, grafo

PREGUNTAS = Preguntas(
    estilo="intradia", mercado="xauusd", tipo="tendencia", timeframe="H1", riesgo="moderado"
)
INFORME = {
    "titulo": "Cruce de medias con filtro",
    "idea": "Compra al cruce alcista de la EMA 20 sobre la 50.",
    "reglas": ["Entrada: cruce EMA 20/50", "Stop 2 ATR", "Riesgo 1 %"],
    "por_que": "La tendencia del oro en H1 persiste.",
    "indicadores": ["EMA 20", "EMA 50", "ATR 14"],
    "riesgos": ["Rangos laterales"],
    "fuentes": [{"titulo": "Blog", "url": "https://ejemplo.org/cruce", "aporta": "las reglas"}],
}
OPS = [
    {"op": "cambiar_grafo", "param": "nombre", "valor": "Cruce de medias", "motivo": "m"},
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


class ConWeb(Guion):
    """Como Guion, guardando si cada petición pidió buscar en internet."""

    def __init__(self, *respuestas: dict[str, Any], falla: str | None = None) -> None:
        super().__init__(*respuestas, falla=falla)
        self.web: list[bool] = []

    def pedir(
        self, sistema: str, mensaje: str, esquema: dict[str, Any], *, web: bool = False
    ) -> Respuesta:
        self.web.append(web)
        return super().pedir(sistema, mensaje, esquema, web=web)


def test_investiga_con_busqueda_y_monta_el_grafo() -> None:
    g = ConWeb(INFORME, {"explicacion": "Montado.", "operaciones": OPS})
    r = legendario(PREGUNTAS, g)
    assert g.web == [True, False]  # solo la investigación busca
    assert "XAUUSD en H1" in g.mensajes[0] and "1 % por operación" in g.mensajes[0]
    assert "Busca en internet" in g.sistemas[0]
    assert (
        "Cruce de medias con filtro" in g.mensajes[1]
        and "simbolo_por_defecto = XAUUSD" in (g.mensajes[1])
    )
    assert r.propuesta.grafo is not None and len(r.propuesta.grafo["nodos"]) == 6
    assert r.informe.fuentes[0].url == "https://ejemplo.org/cruce" and not r.avisos


def test_sin_claude_code_investiga_el_local_sin_fuentes() -> None:
    local = ConWeb(INFORME, {"explicacion": "Montado.", "operaciones": OPS})
    local.nombre = "ollama"
    r = legendario(PREGUNTAS, ConReserva(Guion(falla="sin cupo"), local))
    assert "No puedes buscar en internet" in local.sistemas[0]
    assert r.informe.fuentes == []  # sin búsqueda, cualquier URL sería inventada
    assert any("Sin fuentes" in a for a in r.avisos) and any("sin cupo" in a for a in r.avisos)


def test_un_informe_que_no_sigue_el_esquema() -> None:
    with pytest.raises(NoDisponible, match="esquema"):
        legendario(PREGUNTAS, Guion({"titulo": "x"}))


def test_chat_ingeniero_recuerda_la_conversacion() -> None:
    g = Guion({"explicacion": "Hecho.", "operaciones": [CAMBIO]})
    historial = [("usuario", "Quiero algo de tendencia"), ("copiloto", "Propongo medias " * 200)]
    proponer(grafo(), "Ahora más rápida", g, historial=historial)
    texto = g.mensajes[0]
    assert texto.index("Quiero algo de tendencia") < texto.index("Ahora más rápida")
    assert "…" in texto  # cada turno largo se recorta
    largo = [("usuario", f"turno {i}") for i in range(30)]
    texto = contexto.mensaje_usuario("x", grafo(), historial=largo)
    assert "turno 29" in texto and "turno 10" not in texto


def test_el_informe_es_solo_texto() -> None:
    informe = Guion({"explicacion": "## Qué hace\nCruza.", "operaciones": [CAMBIO]})
    p = proponer(grafo(), "", informe, funcion="informe")
    assert p.operaciones == [] and p.explicacion.startswith("## Qué hace")


def test_api_del_bot_legendario(tmp_path: Path) -> None:
    g = ConWeb(INFORME, {"explicacion": "Montado.", "operaciones": OPS})
    app = crear_app(tmp_path, tareas={}, ligeros=1, web=None, copiloto=lambda: g)
    with TestClient(app) as c:
        r = c.post("/api/copiloto/legendario", json=PREGUNTAS.model_dump())
        assert r.status_code == 200
        d = r.json()
        assert d["informe"]["titulo"] == "Cruce de medias con filtro"
        assert "no una prueba" in d["aviso_idea"] and len(d["grafo"]["nodos"]) == 6
        mal = PREGUNTAS.model_dump() | {"estilo": "eterno"}
        assert c.post("/api/copiloto/legendario", json=mal).status_code == 422
    [ruta] = list((tmp_path / "copiloto" / "conversaciones").glob("*/*.json"))
    assert '"funcion": "legendario"' in ruta.read_text(encoding="utf-8")


def test_las_fuentes_solo_enlazan_a_la_web() -> None:
    """Una página leída podría colar un `javascript:` como fuente: no se acepta."""
    malas = INFORME | {"fuentes": [
        {"titulo": "trampa", "url": "javascript:fetch('/api/proyectos')", "aporta": ""},
        {"titulo": "bien", "url": "https://ejemplo.org/x", "aporta": ""},
    ]}  # fmt: skip
    r = legendario(PREGUNTAS, ConWeb(malas, {"explicacion": "Montado.", "operaciones": OPS}))
    assert [f.url for f in r.informe.fuentes] == ["https://ejemplo.org/x"]
