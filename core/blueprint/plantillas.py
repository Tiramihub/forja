"""Biblioteca de plantillas y asistente de inicio (§6; plan de la Fase 4, §6).

- **Plantillas base:** las cinco de §6, cada una un `Blueprint`, así que su grafo sale del mismo
  constructor que el formulario. Más las estrategias de referencia de la paridad (al menos 20,
  ADR-0040), que ya pasan por el Strategy Tester de MT5.
- **Cada plantilla trae su reporte de validación** (respuesta 8 del plan): sobre series sintéticas
  (un paseo aleatorio y otro con deriva), con un registro aparte que no toca el del usuario. Los
  escribe `scripts/reportes_plantillas.py` en `core/blueprint/reportes/`. Enseñan lo frágiles que
  son: una plantilla no es una estrategia que funcione.
- **Asistente:** estilo, mercado y riesgo → una plantilla configurada. Si se sabe el Hurst del
  activo, elige una plantilla de su perfil; si no, la de cruce de medias.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from core.blueprint import NOMBRE_FAMILIA, Blueprint, Entrada, a_grafo
from core.graph.esquema import Grafo
from core.graph.huella import perfil_de
from core.graph.migrar import cargar_fichero
from core.graph.salud import Estilo

RAIZ = Path(__file__).resolve().parents[2]
REFERENCIA = RAIZ / "tests" / "paridad" / "estrategias"
FONDEO = RAIZ / "docs" / "fondeo" / "estrategias"  # las registradas de la fase 13
REPORTES = Path(__file__).resolve().parent / "reportes"

Riesgo = Literal["bajo", "medio", "alto"]
RIESGO_PCT: dict[str, float] = {"bajo": 0.5, "medio": 1.0, "alto": 2.0}
TIMEFRAME_DE: dict[str, str] = {"scalping": "M15", "intradia": "H1", "swing": "H4"}

DESCRIPCION: dict[str, str] = {
    "cruce_medias": "Compra cuando la media rápida cruza por encima de la lenta y vende al revés.",
    "ruptura_donchian": "Entra cuando el cierre rompe el máximo o el mínimo de N barras.",
    "reversion_rsi_bollinger": "Apuesta por la vuelta: RSI en extremo y cierre fuera de bandas.",
    "supertrend": "Sigue la tendencia del Supertrend y entra cuando gira.",
    "ruptura_sesion": "Órdenes stop en el máximo y el mínimo del día anterior, al abrir el día.",
}


def _base(familia: str, **cambios: Any) -> Blueprint:
    return Blueprint(nombre=NOMBRE_FAMILIA[familia], entrada=Entrada(familia=familia), **cambios)


BASE: dict[str, Blueprint] = {
    "cruce_medias": _base("cruce_medias"),
    "ruptura_donchian": _base("ruptura_donchian", objetivo_r=None, trailing_atr=3.0),
    "reversion_rsi_bollinger": _base("reversion_rsi_bollinger", objetivo_r=1.5),
    "supertrend": _base("supertrend", objetivo_r=None, trailing_atr=3.0),
    "ruptura_sesion": _base("ruptura_sesion", objetivo_r=1.5),
}


@dataclass(frozen=True)
class Plantilla:
    id: str
    nombre: str
    descripcion: str
    origen: Literal["base", "referencia", "fondeo"]
    perfil: str
    grafo: Grafo
    blueprint: Blueprint | None = None


def plantillas() -> list[Plantilla]:
    """Las 5 base, las de referencia y las de fondeo de la fase 13, en ese orden."""
    salida = []
    for clave, bp in BASE.items():
        g = a_grafo(bp)
        salida.append(Plantilla(f"base-{clave}", bp.nombre, DESCRIPCION[clave], "base",
                                perfil_de(g)[0], g, bp))  # fmt: skip
    for f in sorted(REFERENCIA.glob("*.json")):
        g = cargar_fichero(f)
        salida.append(
            Plantilla(
                f"ref-{f.stem}",
                g.nombre,
                "Estrategia de referencia de la paridad: el Strategy Tester de MT5 reproduce sus "
                "operaciones.",
                "referencia",
                perfil_de(g)[0],
                g,
            )
        )
    for f in sorted(FONDEO.glob("*.json")):
        if f.stem == "resultados":
            continue
        g = cargar_fichero(f)
        salida.append(Plantilla(f"fondeo-{f.stem}", g.nombre, descripcion_fondeo(f.stem),
                                "fondeo", perfil_de(g)[0], g))  # fmt: skip
    return salida


def descripcion_fondeo(nombre: str) -> str:
    """La idea de su ficha (`docs/fondeo/estrategias/<ficha>.md`) y, si ya se midió, su resultado
    (`resultados.json`, que escribe el cierre de la fase 13)."""
    ficha = nombre.removesuffix("-eeuu").removesuffix("-europa")
    texto = (FONDEO / f"{ficha}.md").read_text(encoding="utf-8") if (
        FONDEO / f"{ficha}.md").is_file() else ""  # fmt: skip
    idea = ""
    for parrafo in texto.split("\n\n"):
        if parrafo.startswith("**Idea y fuente:**"):
            idea = " ".join(parrafo.removeprefix("**Idea y fuente:**").split())
            idea = idea[:1].upper() + idea[1:]
            break
    descripcion = f"Registrada de antemano para el challenge (fase 13). {idea}".strip()
    resultados = FONDEO / "resultados.json"
    if resultados.is_file():
        r = json.loads(resultados.read_text(encoding="utf-8")).get(nombre)
        if r:
            descripcion += f" Resultado: {r}"
    return descripcion


def plantilla(id_: str) -> Plantilla:
    for p in plantillas():
        if p.id == id_:
            return p
    raise KeyError(f"no existe la plantilla {id_}")


def reporte(id_: str) -> dict[str, Any] | None:
    """El reporte de validación sintético de una plantilla, si ya se ha escrito."""
    f = REPORTES / f"{id_}.json"
    if not f.is_file():
        return None
    datos: dict[str, Any] = json.loads(f.read_text(encoding="utf-8"))
    return datos


# --- asistente de inicio ------------------------------------------------------------


@dataclass(frozen=True)
class Propuesta:
    plantilla: str
    blueprint: Blueprint
    grafo: Grafo
    motivo: str


def asistente(
    estilo: Estilo, simbolo: str, riesgo: Riesgo, *, perfil_activo: str | None = None
) -> Propuesta:
    """Una plantilla base configurada para ese estilo, mercado y riesgo. `perfil_activo` es el
    del Hurst del activo (tendencia, reversion o aleatorio), si se sabe."""
    if perfil_activo == "reversion":
        familia, motivo = "reversion_rsi_bollinger", "el activo tiende a revertir (Hurst < 0,5)"
    elif perfil_activo == "tendencia":
        familia = "ruptura_sesion" if estilo == "scalping" else "supertrend"
        motivo = "el activo tiende a seguir su movimiento (Hurst > 0,5)"
    else:
        familia = "cruce_medias"
        motivo = (
            "el activo se comporta casi como un paseo aleatorio: la plantilla más sencilla"
            if perfil_activo == "aleatorio"
            else "sin datos del activo: la plantilla más sencilla"
        )
    base = BASE[familia]
    tiempo = {"scalping": "fin_dia", "intradia": "fin_dia", "swing": "no"}[estilo]
    bp = base.model_copy(
        update={
            "nombre": f"{base.nombre} · {simbolo.upper()} {TIMEFRAME_DE[estilo]}",
            "simbolo": simbolo.upper(),
            "timeframe": TIMEFRAME_DE[estilo],
            "riesgo": "porcentaje",
            "riesgo_valor": RIESGO_PCT[riesgo],
            "tiempo": tiempo,
        }
    )
    bp = Blueprint.model_validate(bp.model_dump())  # vuelve a pasar las validaciones
    return Propuesta(f"base-{familia}", bp, a_grafo(bp), motivo)
