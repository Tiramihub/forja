"""Los trabajos que la API pone en la cola (plan de la Fase 4, §2).

Cada trabajo es un comando del CLI: sus opciones se convierten en los mismos argumentos y pasan
por el mismo analizador y la misma función que `forja <comando>`. Así un trabajo lanzado desde la
web da la misma prueba, el mismo manifiesto y el mismo resultado que el comando, y la API no
repite ninguna regla.
"""

import argparse
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from typing import Any

from cli.config import raiz_almacen
from core.progreso import Progreso
from workers.cola import ErrorPeticion, Tarea

# Los argumentos posicionales de cada comando, en orden.
POSICIONALES: dict[str, tuple[str, ...]] = {
    "backtest": ("estrategia",),
    "optimizar": ("estrategia",),
    "autopro": ("estrategia",),
    "validar": ("estrategia",),
    "validar-lote": ("estrategias",),
    "examen": ("validacion",),
    "estres": ("estrategia",),
    "exportar": ("estrategia",),
    "paridad": ("estrategia",),
    "descargar": (),
    "quantlab": ("estrategia",),
    "inversa": ("estrategia",),
    "mercado": (),
    "escaner": (),
    "campana": (),
    "binarias": (),
    "binaria": ("estrategia",),
    "propfirm": ("estrategia",),
    "genoma": ("estrategia",),
    "multiregimen": (),
    "papel": ("sesion",),
    "portafolio": (),
    "vigilar": ("estrategia",),
}
# Los comandos que son una acción de otro (`forja datos descargar`).
PREFIJOS: dict[str, list[str]] = {"descargar": ["datos", "descargar"]}

# Pesados: de uno en uno (usan todos los núcleos, o el único terminal de MT5). Ligeros: dos a la
# vez (ADR-0035).
TAREAS: dict[str, Tarea] = {
    "backtest": Tarea("workers.tareas:backtest", pesada=False),
    "optimizar": Tarea("workers.tareas:optimizar", pesada=True),
    "autopro": Tarea("workers.tareas:autopro", pesada=True),
    "validar": Tarea("workers.tareas:validar", pesada=True),
    "validar-lote": Tarea("workers.tareas:validar_lote", pesada=True),
    "examen": Tarea("workers.tareas:examen", pesada=False),
    "estres": Tarea("workers.tareas:estres", pesada=True),
    "exportar": Tarea("workers.tareas:exportar", pesada=False),
    "paridad": Tarea("workers.tareas:paridad", pesada=True),
    "descargar": Tarea("workers.tareas:descargar", pesada=False, descarga=True),
    "quantlab": Tarea("workers.tareas:quantlab", pesada=False),
    "inversa": Tarea("workers.tareas:inversa", pesada=True),
    "mercado": Tarea("workers.tareas:mercado", pesada=False),
    "escaner": Tarea("workers.tareas:escaner", pesada=True),
    "campana": Tarea("workers.tareas:campana", pesada=True),
    "binarias": Tarea("workers.tareas:binarias", pesada=True),
    "binaria": Tarea("workers.tareas:binaria", pesada=False),
    "propfirm": Tarea("workers.tareas:propfirm", pesada=False),
    "genoma": Tarea("workers.tareas:genoma", pesada=True),
    "multiregimen": Tarea("workers.tareas:multiregimen", pesada=True),
    # Corre hasta el interruptor: ligera, para no ocupar un hueco de las optimizaciones.
    "papel": Tarea("workers.tareas:papel", pesada=False),
    "portafolio": Tarea("workers.tareas:portafolio", pesada=False),
    # Exporta las barras del bróker con el terminal: de uno en uno, como la paridad.
    "vigilar": Tarea("workers.tareas:vigilar", pesada=True),
}


def argumentos(comando: str, opciones: dict[str, Any]) -> list[str]:
    """`{"estrategia": "a.json", "data": "XAUUSD", "sin_costes": True}` →
    `["backtest", "a.json", "--data", "XAUUSD", "--sin-costes"]`."""
    posicionales = POSICIONALES.get(comando)
    if posicionales is None:
        raise ErrorPeticion(f"comando desconocido: {comando}")
    argv = list(PREFIJOS.get(comando, [comando]))
    for nombre in posicionales:
        if opciones.get(nombre) in (None, ""):
            raise ErrorPeticion(f"falta {nombre}")
        argv.append(str(opciones[nombre]))
    for nombre, valor in opciones.items():
        if nombre in posicionales or valor is None or valor is False:
            continue
        opcion = "--" + nombre.replace("_", "-")
        if isinstance(valor, list | tuple):  # una opción que se repite (--puerto a --puerto b)
            for v in valor:
                argv += [opcion, str(v)]
        else:
            argv += [opcion] if valor is True else [opcion, str(valor)]
    return argv


def opciones_de(argv: list[str]) -> tuple[str, dict[str, Any]]:
    """Lo contrario de `argumentos`: `["backtest", "a.json", "--data", "X"]` → `("backtest",
    {"estrategia": "a.json", "data": "X", ...})`, con los valores ya analizados. Sirve para
    repetir un resultado desde su manifiesto (`Manifiesto.argumentos()`)."""
    from cli.main import construir_parser

    if argv[:1] == ["forja"]:
        argv = argv[1:]
    if not argv or argv[0] not in POSICIONALES or argv[0] in PREFIJOS:
        raise ErrorPeticion(f"no se puede repetir desde la web: {' '.join(argv[:2])}")
    comando = argv[0]
    errores = StringIO()
    try:
        with redirect_stderr(errores):
            ns = construir_parser().parse_args(argv)
    except SystemExit as e:
        raise ErrorPeticion(errores.getvalue().strip() or "argumentos no válidos") from e
    opciones = {
        k: v
        for k, v in vars(ns).items()
        if k not in ("func", "comando") and v is not None and v is not False
    }
    return comando, opciones


def analizar(comando: str, opciones: dict[str, Any]) -> argparse.Namespace:
    """Los argumentos ya analizados, o `ErrorPeticion` con el mensaje del analizador."""
    from cli.main import construir_parser

    errores = StringIO()
    try:
        with redirect_stderr(errores):
            return construir_parser().parse_args(argumentos(comando, opciones))
    except SystemExit as e:
        mensaje = errores.getvalue().strip().splitlines()
        raise ErrorPeticion(mensaje[-1] if mensaje else "argumentos no válidos") from e


def _relativa(ruta: Path) -> str:
    try:
        return ruta.resolve().relative_to(raiz_almacen().resolve()).as_posix()
    except ValueError:
        return str(ruta)


def _carpeta(carpeta: Path) -> dict[str, str]:
    """Dónde leer el resultado: las pantallas leen los JSON que deja el comando."""
    d = {"carpeta": _relativa(carpeta)}
    if (carpeta / "reporte.html").is_file():
        d["reporte"] = _relativa(carpeta / "reporte.html")
    return d


def backtest(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.backtest import lanzar

    r = lanzar(analizar("backtest", opciones), progreso)
    return {
        "prueba_id": r.prueba_id,
        "carpeta": _relativa(r.carpeta),
        "reporte": _relativa(r.reporte),
        "avisos": r.avisos,
        "sin_costes": r.resultado.config.sin_costes,
    }


def _top(o: Any) -> list[dict[str, Any]]:
    return [
        {
            "valores": c.valores,
            "puntuacion": c.puntuacion,
            "clase": c.meseta.clase,
            "p10": c.meseta.p10,
            "pct_rentables": c.meseta.pct_rentables,
        }
        for c in o.resultado.top
    ]


def optimizar(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.optimizar import lanzar

    o, n = lanzar(analizar("optimizar", opciones), progreso)
    return {
        **_carpeta(o.carpeta),
        "evaluadas": o.resultado.evaluadas,
        "pruebas_familia": n,
        "top": _top(o),
        "avisos": o.avisos,
    }


def autopro(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.autopro import lanzar

    a, n = lanzar(analizar("autopro", opciones), progreso)
    o = a.optimizacion
    return {
        **_carpeta(o.carpeta),
        "evaluadas": o.resultado.evaluadas,
        "pruebas_familia": n,
        "exclusiones": sorted(a.exclusiones),
        "top": _top(o),
        "reproducible": a.reproducible,
        "verificaciones": [
            {"prueba_id": v.prueba_id, "detalle": v.detalle} for v in a.verificaciones
        ],
        "avisos": o.avisos,
    }


def validar(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.validar import lanzar_validar

    v = lanzar_validar(analizar("validar", opciones), progreso)
    inf = v.informe
    return {
        **_carpeta(v.carpeta),
        "veredicto": inf.veredicto,
        "explicacion": inf.explicacion,
        "capas": [
            {"nombre": c.nombre, "estado": c.estado, "explicacion": c.explicacion}
            for c in inf.capas
        ],
        "avisos": v.avisos,
    }


def validar_lote(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.validar import lanzar_lote

    lote = lanzar_lote(analizar("validar-lote", opciones), progreso)
    return {
        **_carpeta(lote.carpeta),
        "parejas": [
            {
                "estrategia": p.estrategia,
                "simbolo": p.simbolo,
                "veredicto": p.veredicto,
                "carpeta": p.carpeta,
                "error": p.error,
            }
            for p in lote.parejas
        ],
    }


def examen(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.validar import lanzar_examen

    ex = lanzar_examen(analizar("examen", opciones), progreso)
    r = ex.resultado
    return {
        **_carpeta(ex.carpeta),
        "aperturas": r.aperturas,
        "veredicto": r.veredicto,
        "explicacion": r.explicacion,
        "criterios": [
            {"nombre": c.nombre, "estado": c.estado, "explicacion": c.explicacion}
            for c in r.criterios
        ],
    }


def estres(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.estres import lanzar

    e = lanzar(analizar("estres", opciones), progreso)
    r = e.resultado
    return {
        **_carpeta(e.carpeta),
        "caminos": r.caminos,
        "horizonte_dias": r.horizonte_dias,
        "modelo": r.modelo,
        "avisos": e.avisos,
    }


def exportar(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.exportar import lanzar

    x = lanzar(analizar("exportar", opciones), progreso)
    return {
        "fichero": _relativa(x.fichero),
        "carpeta": _relativa(x.fichero.parent),
        "lenguaje": x.lenguaje,
        "compilado": None if x.compilado is None else _relativa(x.compilado),
    }


def paridad(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.paridad import lanzar

    p = lanzar(analizar("paridad", opciones), progreso)
    r = p.resultado
    return {
        **_carpeta(p.carpeta),
        "pasa": r.pasa,
        "pct_coincidencia": r.pct_coincidencia,
        "dif_neto_pct": r.dif_neto_pct,
        "primera_divergencia": r.primera_divergencia,
        "avisos": p.avisos,
    }


def descargar(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.datos import lanzar_descarga

    r = lanzar_descarga(analizar("descargar", opciones), progreso)
    return {
        "simbolo": r.simbolo,
        "fuente": r.fuente,
        "dataset_id": r.dataset_id,
        "ya_existia": r.ya_existia,
        "filas": r.filas,
        "desde": r.desde,
        "hasta": r.hasta,
        "corte": r.corte,
        "segundos": r.segundos,
        "alertas": r.alertas,
        "resumen": r.resumen,
    }


def quantlab(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.quantlab import lanzar_estudio

    r = lanzar_estudio(analizar("quantlab", opciones), progreso)
    e = r.datos["estudio"]
    return {
        "prueba_id": r.prueba_ids[0],
        "carpeta": _relativa(r.carpeta),
        "veredicto": e["veredicto"],
        "edge_score": e["edge_score"],
        "avisos": r.avisos,
    }


def inversa(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.quantlab import lanzar_inversa

    r = lanzar_inversa(analizar("inversa", opciones), progreso)
    return {
        "pruebas": len(r.prueba_ids),
        "carpeta": _relativa(r.carpeta),
        "mejores": r.datos["mejores"],
        "avisos": r.avisos,
    }


def mercado(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.quantlab import lanzar_mercado

    r = lanzar_mercado(analizar("mercado", opciones), progreso)
    return {
        "carpeta": _relativa(r.carpeta),
        "patrones": r.datos["patrones_mirados"],
        "estables_y_significativos": r.datos["estables_y_significativos"],
        "avisos": r.avisos,
    }


def escaner(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.quantlab import lanzar_escaner

    r = lanzar_escaner(analizar("escaner", opciones), progreso)
    best = [f["familia"] for f in r.datos["familias"] if f["marca"] == "best"]
    return {"carpeta": _relativa(r.carpeta), "best": best[0] if best else None, "avisos": r.avisos}


def campana(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.campana import lanzar_campana

    r = lanzar_campana(analizar("campana", opciones), progreso)
    return {"carpeta": _relativa(r.carpeta), "embudo": r.datos["embudo"], "avisos": r.avisos}


def binarias(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.binarias import lanzar_binarias

    r = lanzar_binarias(analizar("binarias", opciones), progreso)
    return {"carpeta": _relativa(r.carpeta), "embudo": r.datos["embudo"], "avisos": r.avisos}


def binaria(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.binarias import lanzar_binaria

    r = lanzar_binaria(analizar("binaria", opciones), progreso)
    return {"carpeta": _relativa(r.carpeta), "avisos": r.avisos}


def propfirm(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.propfirm import lanzar_propfirm

    r = lanzar_propfirm(analizar("propfirm", opciones), progreso)
    c = r.datos["confirmado"]
    return {
        "carpeta": _relativa(r.carpeta),
        "p_pasar": c["p_pasar"],
        "factor_riesgo": c["factor_riesgo"],
        "avisos": r.avisos,
    }


def genoma(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.genoma import lanzar_genoma

    r = lanzar_genoma(analizar("genoma", opciones), progreso)
    return {
        "carpeta": _relativa(r.carpeta),
        "evaluados": r.pruebas,
        "ganadores": [_relativa(g) for g in r.ganadores],
        "avisos": r.avisos,
    }


def multiregimen(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.multiregimen import lanzar_multiregimen

    r = lanzar_multiregimen(analizar("multiregimen", opciones), progreso)
    return {
        "carpeta": _relativa(r.carpeta),
        "estrategia": _relativa(r.estrategia) if r.estrategia else None,
        "avisos": r.avisos,
    }


def papel(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.papel import lanzar_papel

    return lanzar_papel(analizar("papel", opciones), progreso)


def portafolio(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.portafolio import lanzar_portafolio

    r = lanzar_portafolio(analizar("portafolio", opciones), progreso)
    return {
        "carpeta": _relativa(r.carpeta),
        "pesos": r.datos["pesos"],
        "sharpe": r.datos["metricas"]["conjunto"]["sharpe"],
        "avisos": r.avisos,
    }


def vigilar(opciones: dict[str, Any], progreso: Progreso) -> dict[str, Any]:
    from cli.vigilar import lanzar_vigilar

    v = lanzar_vigilar(analizar("vigilar", opciones), progreso)
    r = v.resultado
    return {
        "carpeta": _relativa(v.carpeta) if v.carpeta else None,
        "alerta": v.alerta,
        "coincidencia": r.pct_coincidencia,
        "avisos": v.avisos,
    }
