"""`forja fondeo`: una estrategia (o un EA) frente a las reglas de una cuenta fondeada (plan de la
fase 12, §2 y §4, ADR-0058).

1. Si es un .mq5 o .mq4, pasa antes por `importar-ea`.
2. La **validación completa** (la suite de 10 capas): elige la combinación y da el veredicto. Una
   estrategia rechazada no se simula: sin ventaja, la probabilidad de pasar no significa nada.
3. El **estudio prop firm** de la combinación elegida en su tramo de prueba (antes del holdout):
   ajusta el riesgo, confirma el mejor con el motor real y comprueba el fin de semana y las
   noticias sobre las operaciones.
4. El **criterio de fondeo**: apta si la validación es robusta o moderada (y no reducida), pasa
   todas las fases al menos el 40 % de las veces, rompe la regla diaria o la total como mucho el
   15 %, el coste esperado por pase queda por debajo del primer pago esperado y no incumple las
   reglas de fin de semana y noticias del perfil.

No abre el holdout: eso sigue siendo `forja examen`, aparte. Todo lo que mide queda en el registro
(lo anotan la validación y el estudio prop).
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from core.canonico import sha256_canonico
from core.data.almacen import Almacen
from core.data.ficha import FichaSimbolo
from core.flujos.propfirm import estudio_prop
from core.flujos.quantlab import _escribir, _limpio
from core.flujos.validar import validar_en_almacen
from core.graph.esquema import Grafo
from core.graph.hash import hash_logica
from core.graph.migrar import cargar_fichero
from core.propfirm import PerfilProp
from core.trials.registro import Registro
from core.validate.config import ConfigValidacion

P_PASAR_MIN = 0.40
P_ROMPER_MAX = 0.15
VEREDICTOS_VALIDOS = ("robusto", "moderado")

MOTIVOS = {
    "validacion": "la validación no la da por buena (ni robusta ni moderada)",
    "reducida": "la validación se hizo con la configuración reducida: solo orienta",
    "pasar": f"pasa todas las fases menos del {round(100 * P_PASAR_MIN)} % de las veces",
    "romper": f"rompe una regla de pérdida más del {round(100 * P_ROMPER_MAX)} % de las veces",
    "coste": "el coste esperado por pase no queda por debajo del primer pago esperado",
    "fin_de_semana": "deja operaciones abiertas el fin de semana y el perfil lo prohíbe",
    "noticias": "opera alrededor de las noticias y el perfil lo prohíbe",
    "operabilidad": "con el capital del perfil y los lotes de la ficha se pierde más del 10 % de "
    "las entradas (lote mínimo o margen): no operable",
}


class EANoImportable(ValueError):
    pass


@dataclass
class ResultadoFondeo:
    carpeta: Path
    datos: dict[str, Any]
    avisos: list[str] = field(default_factory=list)


def criterio(
    veredicto: str,
    reducida: bool,
    confirmado: dict[str, Any] | None,
    fin_de_semana: int,
    noticias: list[dict[str, Any]] | None,
    perfil: PerfilProp,
    operabilidad: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Apta o no, y por qué (las claves de `MOTIVOS`, en orden). Dos preguntas aparte (fase 14):
    `ventaja` (la validación, con lotes exactos) y `operable` (el estudio prop, con el capital del
    perfil y lotes reales; None si no se llegó a simular)."""
    motivos: list[str] = []
    if veredicto not in VEREDICTOS_VALIDOS:
        motivos.append("validacion")
    if reducida:
        motivos.append("reducida")
    if confirmado is not None:
        if confirmado["p_pasar"] < P_PASAR_MIN:
            motivos.append("pasar")
        romper = round(confirmado["p_violar"]["diaria"] + confirmado["p_violar"]["total"], 9)
        if romper > P_ROMPER_MAX:
            motivos.append("romper")
        coste = confirmado.get("coste_por_pase")
        if confirmado["pago_medio"] <= 0 or (
            coste is not None and coste >= confirmado["pago_medio"]
        ):
            motivos.append("coste")
    if perfil.fin_de_semana and fin_de_semana:
        motivos.append("fin_de_semana")
    if perfil.noticias and noticias:
        motivos.append("noticias")
    if operabilidad is not None and not operabilidad["operable"]:
        motivos.append("operabilidad")
    return {
        "apta": not motivos,
        "ventaja": veredicto in VEREDICTOS_VALIDOS,
        "operable": None if operabilidad is None else bool(operabilidad["operable"]),
        "motivos": motivos,
        "explicacion": [MOTIVOS[m] for m in motivos],
        "minimos": {"p_pasar": P_PASAR_MIN, "p_romper": P_ROMPER_MAX},
    }


def grafo_de(estrategia: Path, destino: Path) -> Path:
    """La ruta de un grafo: la misma si ya lo es; si es un EA, lo importa en `destino`."""
    if estrategia.suffix.lower() not in (".mq5", ".mq4"):
        return estrategia
    from core.mql.importar import importar_ea

    datos = estrategia.read_bytes()
    texto = (datos.decode("utf-16", errors="replace") if datos[:2] in (b"\xff\xfe", b"\xfe\xff")
             else datos.decode("utf-8", errors="replace"))  # fmt: skip
    r = importar_ea(texto, estrategia.stem)
    if r.grafo is None:
        detalle = "; ".join([*r.avisos, *(f"línea {x.numero}: {x.motivo}" for x in r.no_entendido)])
        raise EANoImportable(f"del EA no sale ningún grafo: {detalle[:400]}")
    destino.mkdir(parents=True, exist_ok=True)
    ruta = destino / f"{estrategia.stem}.json"
    ruta.write_text(r.grafo.model_dump_json(indent=2, exclude_none=True) + "\n", encoding="utf-8")
    return ruta


def fondeo(
    estrategia: Path,
    simbolo: str,
    perfil: PerfilProp,
    *,
    almacen: Almacen,
    registro: Registro,
    tf: str | None = None,
    config: ConfigValidacion | None = None,
    simulaciones: int = 5000,
    semilla: int = 0,
    procesos: int = 1,
    fichas: dict[str, FichaSimbolo] | None = None,
) -> ResultadoFondeo:
    cfg = config or ConfigValidacion()
    origen = Path(estrategia)
    ruta = grafo_de(origen, almacen.raiz / "fondeo" / "importados")  # fuera de resultados/
    v = validar_en_almacen(
        ruta, simbolo, tf, almacen=almacen, registro=registro, config=cfg, semilla=semilla,
        procesos=procesos, fichas=fichas,
    )  # fmt: skip
    elegido: Grafo = cargar_fichero(v.carpeta / "estrategia.json")
    avisos = list(v.avisos)
    prop = None
    if v.veredicto in VEREDICTOS_VALIDOS:
        prop = estudio_prop(
            elegido, simbolo, perfil, almacen=almacen, registro=registro, tf=tf,
            simulaciones=simulaciones, semilla=semilla,
        )  # fmt: skip
        avisos += prop.avisos
    else:
        avisos.append("La validación no la da por buena: no se simula el challenge.")
    pd = prop.datos if prop else {}
    crit = criterio(v.veredicto, cfg.reducida, pd.get("confirmado"), pd.get("fin_de_semana", 0),
                    pd.get("noticias"), perfil, pd.get("operabilidad"))  # fmt: skip
    clave = {
        "grafo": hash_logica(elegido),
        "simbolo": simbolo,
        "perfil": perfil.model_dump(),
        "validacion": v.carpeta.name,
        "semilla": semilla,
        "simulaciones": simulaciones,
    }
    carpeta = almacen.raiz / "resultados" / f"fondeo-{sha256_canonico(clave)[:16]}"
    carpeta.mkdir(parents=True, exist_ok=True)
    datos = _limpio(
        {
            "modo": "fondeo",
            "origen": origen.name,
            "estrategia": elegido.id,
            "simbolo": simbolo,
            "tf": elegido.timeframe if tf is None else tf,
            "perfil": perfil.model_dump(),
            "validacion": {
                "carpeta": v.carpeta.relative_to(almacen.raiz).as_posix(),
                "veredicto": v.veredicto,
                "reducida": cfg.reducida,
                "lotes": v.motor.lotes if v.motor else "reales",
                "descartes": v.informe.descartes,
            },
            "prop": (
                {
                    "carpeta": prop.carpeta.relative_to(almacen.raiz).as_posix(),
                    "confirmado": pd["confirmado"],
                    "dias": pd["dias"],
                    "dias_operados": pd["dias_operados"],
                    "operabilidad": pd["operabilidad"],
                    "fin_de_semana": pd["fin_de_semana"],
                    "noticias": len(pd["noticias"]) if pd.get("noticias") else 0,
                }
                if prop
                else None
            ),
            "criterio": crit,
            "avisos": avisos,
        }
    )
    _escribir(carpeta, "fondeo.json", datos)
    return ResultadoFondeo(carpeta, datos, avisos)
