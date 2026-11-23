"""El flujo de la campaña spot de la fase 17 (plan §5 a §7, ADR-0063), con la forma de la campaña
de la fase 15 (`core/flujos/banco_campana.py`): una matriz fijada antes de medir, tiempos, calibrar,
medir, informe, todo reanudable y determinista, con trabajadores en paralelo (uno por activo).

Pasos, cada uno lee de la matriz y de lo que dejó el anterior (sellos de `core/banco/campana_spot`):

1. **`matriz`**: las 416 combinaciones, los tramos, el inicio fiable, lo «ya mirado» y los
   parámetros
   del registro previo, con su hash (`docs/spot/matriz.json`). No mide nada. Se commitea antes de
   medir y no se puede sobrescribir con otra distinta.
2. **`tiempos`**: 20 combinaciones elegidas con semilla en el tramo de descubrimiento, con todo lo
   que mide una combinación (regla, sin costes, diferencial ×1,5, dos referencias), y la
   extrapolación a 416. Todas como no selección.
3. **`calibrar`** (paso 9 del plan): sobre el descubrimiento partido (nunca la confirmación), el
   nulo con la señal barajada sobre el grafo real y el efecto plantado. Todo como no selección.
4. **`descubrir`**: las 416 en el descubrimiento (cuentan como selección), filtros del §3,
   Benjamini-Hochberg, propuesta de cartera del §4 e informe para que Adrián elija.
5. **`elegir`**: la lista de Adrián (o la propuesta), validada con avisos, en un fichero sellado.
   Tiene que quedar en un commit antes de confirmar.
6. **`confirmar`**: una sola vez. La cartera elegida como **una** prueba del registro con sus
   miembros enlazados, el contraste por bloques con y sin las «ya mirada», la cuenta única con
   `forja fondeo` (perfil de P0b) y las puertas P1-a y P1-b.
7. **`escribir_informe`**: lo junta todo, con una sola nota «Resultados sobre datos pasados».

**El holdout no se abre.** Cada tramo termina antes del corte del holdout del activo (que se lee con
`asegurar_corte`) y el `Contexto` se niega a ver nada posterior (ADR-0003).

Los trabajadores guardan cada combinación en un fichero (`.npz` las ligeras, `.pkl` la medida
completa de la confirmación, que son ficheros propios que nunca se leen de fuera) en
`resultados/spot-<huella>/` del almacén: si se corta, vuelve a empezar por lo que falta. El registro
de pruebas aguanta varios procesos y repetir una prueba exacta no suma.
"""

import importlib.util
import json
import pickle
import time
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from core.banco import campana_d1 as cd
from core.banco import campana_spot as cb
from core.banco import cartera_spot as cs
from core.banco.campana import escribir_json, leer_json
from core.banco.campana_spot import ErrorSpot, Ligera
from core.banco.contraste_cartera import (
    ComponenteSintetico,
    ResultadoCadena,
    cadena,
    calibrar_con_ventaja,
    calibrar_sin_ventaja,
)
from core.banco.cuenta_cartera import ParametrosCuenta, simular_cuenta
from core.banco.generador_spot import ACTIVOS, GrafoSpot  # ACTIVOS: los de la fase 17
from core.banco.medida_spot import (
    MedidaSpot,
    con_factor,
    config_spot,
    medir_combinacion,
    parametros_cuenta,
    sin_swap,
)
from core.canonico import sha256_canonico
from core.data.almacen import Almacen
from core.data.ficha import FichaSimbolo, fichas_ejemplo
from core.data.formato import ts_a_iso
from core.data.remuestreo import TF_NS
from core.data.tiempo import Calendario
from core.flujos.backtest import a_ns, asegurar_corte, elegir_dataset, serie_conversion
from core.flujos.fondeo import criterio
from core.flujos.propfirm import operabilidad
from core.graph.hash import hash_familia
from core.progreso import Progreso, avisar
from core.propfirm import PerfilProp, simular
from core.propfirm.empresa import cargar_empresa, perfil_prop
from core.trials.registro import Prueba, Registro
from core.validate.contexto import Contexto
from core.validate.particion import recortar

RAIZ_REPO = Path(__file__).resolve().parents[2]
CARPETA_DOCS = RAIZ_REPO / "docs" / "spot"
RUTA_MATRIZ = CARPETA_DOCS / "matriz.json"
RUTA_TIEMPOS = CARPETA_DOCS / "tiempos.json"
RUTA_CALIBRACION = CARPETA_DOCS / "calibracion.json"
RUTA_DESCUBRIMIENTO = CARPETA_DOCS / "descubrimiento.json"
RUTA_DESCUBRIMIENTO_MD = CARPETA_DOCS / "descubrimiento.md"
RUTA_ELECCION = CARPETA_DOCS / "eleccion.json"
RUTA_CONFIRMACION = CARPETA_DOCS / "confirmacion.json"
RUTA_INFORME = CARPETA_DOCS / "campana-spot.md"
NOTA = cb.NOTA

# La fase 18 (`docs/spot18/`) lleva los mismos ficheros: lo que cambia entre fases sale de la matriz
# (`fase`, `parametros.temporalidad`, `bloque`, `coste_max`...), no de constantes de este módulo.
CARPETA_DOCS18 = RAIZ_REPO / "docs" / "spot18"
RUTAS: dict[int, dict[str, Path]] = {
    17: {
        "matriz": RUTA_MATRIZ, "tiempos": RUTA_TIEMPOS, "calibracion": RUTA_CALIBRACION,
        "descubrimiento": RUTA_DESCUBRIMIENTO, "descubrimiento_md": RUTA_DESCUBRIMIENTO_MD,
        "eleccion": RUTA_ELECCION, "confirmacion": RUTA_CONFIRMACION, "informe": RUTA_INFORME,
    },
    18: {
        "matriz": CARPETA_DOCS18 / "matriz.json", "tiempos": CARPETA_DOCS18 / "tiempos.json",
        "calibracion": CARPETA_DOCS18 / "calibracion.json",
        "descubrimiento": CARPETA_DOCS18 / "descubrimiento.json",
        "descubrimiento_md": CARPETA_DOCS18 / "descubrimiento.md",
        "eleccion": CARPETA_DOCS18 / "eleccion.json",
        "confirmacion": CARPETA_DOCS18 / "confirmacion.json",
        "informe": CARPETA_DOCS18 / "campana-spot-d1.md",
    },
}  # fmt: skip


# --- Preparación común ----------------------------------------------------------------------------


def leer_matriz(ruta: Path) -> dict[str, Any]:
    """La matriz leída y verificada (sello y grafos del generador)."""
    mz = leer_json(Path(ruta))
    if mz is None:
        raise ErrorSpot(
            f"no existe la matriz {ruta}: se fija antes de medir (`spot-campana matriz`)"
        )
    if cd.fase_de(mz) == 18:
        cd.verificar_matriz_d1(mz)
    else:
        cb.verificar_matriz(mz)
    return dict(mz)


def grafo_de(mz: dict[str, Any], c: dict[str, Any]) -> GrafoSpot:
    """El grafo de una combinación de la matriz, de la campaña que sea."""
    return cd.grafo_de_d1(mz, c) if cd.fase_de(mz) == 18 else cb.grafo_de(mz, c)


def _d1(mz: dict[str, Any]) -> bool:
    return bool(mz.get("parametros", {}).get("medida", {}).get("d1", False))


def _signo_permutacion(mz: dict[str, Any]) -> bool:
    """`parametros.medida.referencia_signo == "permutacion"`: la referencia de H1–H5 reparte al azar
    los signos de la propia regla (conserva su proporción de largos y cortos) en vez de sortearlos
    al 50 %. Con `True` (lo de antes) es la moneda al 50 %."""
    return bool(mz.get("parametros", {}).get("medida", {}).get("referencia_signo") == "permutacion")


def _manifiesto(mz: dict[str, Any]) -> str:
    return "docs/spot18/matriz.json" if cd.fase_de(mz) == 18 else "docs/spot/matriz.json"


def carpeta_de(almacen: Almacen, mz: dict[str, Any]) -> Path:
    return almacen.raiz / "resultados" / f"spot-{mz['hash'][:16]}"


def _ns(iso: str) -> int:
    return int(a_ns(iso))


def _ruta_ligera(carpeta: Path, tipo: str, activo: str, idx: int, extra: str = "") -> Path:
    return carpeta / tipo / activo / f"{idx:03d}{extra}.npz"


def _semilla(mz: dict[str, Any], *partes: object) -> int:
    return cb.semilla_de(mz["parametros"]["semilla"], *partes)


def version_medida(mz: dict[str, Any]) -> int:
    """La versión del método de medida de una matriz (sin la clave `medida`, la 1: la referencia
    de antes del 2026-11-23, sin comisión ni swap)."""
    return int(mz.get("parametros", {}).get("medida", {}).get("version", 1))


def referencia_con_costes(mz: dict[str, Any]) -> bool:
    return bool(mz.get("parametros", {}).get("medida", {}).get("referencia_con_costes", False))


def contexto_activo(
    almacen: Almacen, registro: Registro, simbolo: str, mz: dict[str, Any], grafo: GrafoSpot
) -> Contexto:
    """El contexto de un activo con **su dataset de la matriz** y sus datos hasta el corte del
    holdout (que se lee con `asegurar_corte`: si no coincide con el de la matriz, se para)."""
    t = mz["tramos"][simbolo]
    ficha = fichas_ejemplo().get(simbolo)
    if ficha is None:
        raise ErrorSpot(f"{simbolo}: no hay ficha de símbolo")
    tf_base = t["tf_base"]
    tabla = almacen.leer(t["dataset_id"], simbolo, tf_base)
    ts = tabla.column("ts").to_numpy()
    corte = asegurar_corte(registro, simbolo, tf_base, ts)
    if corte != t["confirmacion"]["hasta"]:
        raise ErrorSpot(
            f"{simbolo}: el corte del holdout ({corte}) no es el de la matriz "
            f"({t['confirmacion']['hasta']})"
        )
    corte_ns = _ns(corte)
    return Contexto(
        grafo=grafo.grafo,
        tabla=recortar(tabla, int(ts[0]), corte_ns, TF_NS[tf_base]),
        simbolo=simbolo,
        ficha=ficha,
        tf_base=tf_base,
        tf=cd.temporalidad(mz),
        registro=registro,
        raiz=almacen.raiz,
        corte_ns=corte_ns,
        dataset_id=t["dataset_id"],
        motor=config_spot(),
        manifiesto_ruta=_manifiesto(mz),
        conversion=serie_conversion(almacen, ficha),
    )


# --- Lo que se ejecuta en cada proceso ------------------------------------------------------------


@dataclass
class Tarea:
    """Todo lo que necesita un proceso para trabajar un activo (solo cosas que se envían a otro
    proceso). Cada item: `id`, `tipo` («descubrimiento», «tiempos», «confirmacion»,
    «calibracion»), `salida` (el fichero; vacío si no se guarda) y, en la calibración, `segmento`
    («d» o «c») y `semilla`."""

    raiz_almacen: str
    simbolo: str
    mz: dict[str, Any]
    items: list[dict[str, Any]] = field(default_factory=list)


def _tramo_de(mz: dict[str, Any], simbolo: str, it: dict[str, Any]) -> tuple[int, int, str, bool]:
    t = mz["tramos"][simbolo]
    tipo = it["tipo"]
    if tipo in ("descubrimiento", "tiempos"):
        r = t["descubrimiento"]
        return _ns(r["desde"]), _ns(r["hasta"]), "is", tipo == "descubrimiento"
    if tipo in ("confirmacion", "confirmacion_sin_swap"):
        r = t["confirmacion"]
        return _ns(r["desde"]), _ns(r["hasta"]), "oos", False
    r = t["calibracion"]["descubrimiento" if it["segmento"] == "d" else "confirmacion"]
    return _ns(r["desde"]), _ns(r["hasta"]), "simulado", False


def _medir(ctx: Contexto, g: GrafoSpot, mz: dict[str, Any], it: dict[str, Any]) -> MedidaSpot:
    desde, hasta, tramo, seleccion = _tramo_de(mz, g.simbolo, it)
    if hasta > ctx.corte_ns:  # nunca el holdout (ADR-0003)
        raise ErrorSpot(f"{g.clave}: el tramo pasa del corte del holdout")
    p = mz["parametros"]
    con_costes = referencia_con_costes(mz)
    if it["tipo"] == "calibracion":
        c = p["calibracion"]
        d = it["segmento"] == "d"
        return medir_combinacion(
            ctx, g, desde, hasta, tramo=tramo, seleccion=False, semilla=it["semilla"],
            sorteos=c["sorteos"], remuestreos=c["remuestreos_combo"], con_spread_x15=False,
            con_referencias=not d, con_sin_costes=False, barajar=it["semilla"],
            referencia_con_costes=con_costes, d1=_d1(mz), permutacion=_signo_permutacion(mz),
        )  # fmt: skip
    if it["tipo"] == "confirmacion_sin_swap":  # el mismo tramo con el swap de la ficha a cero
        ctx = sin_swap(ctx)
    return medir_combinacion(
        ctx, g, desde, hasta, tramo=tramo, seleccion=seleccion,
        semilla=cb.semilla_de(p["semilla"], "medida", g.clave), sorteos=p["sorteos"],
        remuestreos=p["remuestreos"], referencia_con_costes=con_costes, d1=_d1(mz),
        permutacion=_signo_permutacion(mz),
    )  # fmt: skip


def trabajar(t: Tarea) -> dict[str, Any]:
    """Las medidas pendientes de un activo. Devuelve el tiempo de montar el contexto y el de cada
    medida (los que no se hicieron porque ya estaban no aparecen)."""
    almacen = Almacen(Path(t.raiz_almacen))
    por_id = {c["id"]: c for c in t.mz["combinaciones"]}
    t0 = time.perf_counter()
    medidas: list[dict[str, Any]] = []
    with Registro(almacen.raiz / "forja.sqlite") as registro:
        g0 = grafo_de(t.mz, por_id[t.items[0]["id"]])
        ctx = contexto_activo(almacen, registro, t.simbolo, t.mz, g0)
        contexto_s = time.perf_counter() - t0
        for it in t.items:
            salida = Path(it["salida"]) if it.get("salida") else None
            if salida is not None and salida.exists():
                continue
            g = grafo_de(t.mz, por_id[it["id"]])
            t1 = time.perf_counter()
            m = _medir(ctx, g, t.mz, it)
            segundos = time.perf_counter() - t1
            if salida is not None:
                if salida.suffix == ".pkl":
                    tmp = salida.with_name(salida.name + ".tmp")
                    salida.parent.mkdir(parents=True, exist_ok=True)
                    tmp.write_bytes(pickle.dumps(m, protocol=pickle.HIGHEST_PROTOCOL))
                    tmp.replace(salida)
                else:
                    cb.guardar_ligera(salida, cb.ligera_de(m))
            medidas.append({"id": it["id"], "tipo": it["tipo"], "segundos": segundos})
    return {"simbolo": t.simbolo, "contexto_s": contexto_s, "medidas": medidas}


def _ejecutar(tareas: list[Tarea], workers: int, progreso: Progreso | None = None,
              etapa: str = "medir") -> list[dict[str, Any]]:  # fmt: skip
    """Las tareas, de una en una o en procesos aparte (uno por activo)."""
    tareas = [t for t in tareas if t.items]
    if not tareas:
        return []
    out: list[dict[str, Any]] = []
    if workers <= 1 or len(tareas) == 1:
        for i, t in enumerate(tareas):
            avisar(progreso, etapa, i + 1, len(tareas), t.simbolo)
            out.append(trabajar(t))
        return out
    with ProcessPoolExecutor(max_workers=min(workers, len(tareas))) as pool:
        for i, r in enumerate(pool.map(trabajar, tareas)):
            avisar(progreso, etapa, i + 1, len(tareas), r["simbolo"])
            out.append(r)
    return out


def _tareas(almacen: Almacen, mz: dict[str, Any], items: list[dict[str, Any]]) -> list[Tarea]:
    por_activo: dict[str, list[dict[str, Any]]] = {}
    for it in items:
        por_activo.setdefault(it["activo"], []).append(it)
    return [Tarea(str(almacen.raiz), a, mz, por_activo[a]) for a in sorted(por_activo)]


def _indices(mz: dict[str, Any]) -> dict[str, int]:
    return {c["id"]: i for i, c in enumerate(mz["combinaciones"])}


# --- 1. La matriz ---------------------------------------------------------------------------------


def matriz(
    *,
    almacen: Almacen,
    registro: Registro,
    salida: Path,
    activos: list[str] | None = None,
    inicios: dict[str, str] | None = None,
    parametros: dict[str, Any] | None = None,
    entradas: list[str] | None = None,
    confirmacion_desde: str = cb.CONFIRMACION_DESDE,
    rehacer: bool = False,
    avisos: list[str] | None = None,
) -> dict[str, Any]:
    """Escribe la matriz y la devuelve. Lee del almacén solo el dataset, el timeframe base y el
    corte del holdout de cada activo (`asegurar_corte`, que lo fija si aún no hay): no mide nada.
    Si ya hay otra matriz distinta en `salida`, se niega: la matriz se fija una vez.

    **Una sola excepción:** que la de `salida` sea de una versión anterior del método de medida
    (`parametros.medida.version`) y la nueva solo se distinga en eso. Entonces, con `rehacer`, la
    anterior y lo que dejó (tiempos, calibración) se guardan en `anteriores/` junto a la matriz y
    se escribe la nueva, con otra huella; en `avisos` queda el texto para quien llama. No se
    rehace si ya se midió el descubrimiento, se eligió o se confirmó con el método anterior."""
    pedidos = {x.upper() for x in activos} if activos else None
    nombres = [a for a in ACTIVOS if pedidos is None or a in pedidos]
    info: dict[str, dict[str, Any]] = {}
    for s in nombres:
        if s not in fichas_ejemplo():
            raise ErrorSpot(f"{s}: no hay ficha de símbolo")
        ds = elegir_dataset(almacen, s, None)
        tf_base = almacen.tf_base(ds, s)
        ts = almacen.leer(ds.dataset_id, s, tf_base).column("ts").to_numpy()
        info[s] = {
            "inicio": (inicios or {}).get(s) or cb.INICIOS_DEFECTO[s],
            "dataset_id": ds.dataset_id,
            "tf_base": tf_base,
            "corte": asegurar_corte(registro, s, tf_base, ts),
            "primer_ts": ts_a_iso(int(ts[0])),
        }
    mz = cb.construir_matriz(
        activos=info, parametros=cb.con_parametros(parametros),
        confirmacion_desde=confirmacion_desde, entradas=entradas,
    )  # fmt: skip
    previa = leer_json(Path(salida))
    if previa is not None and previa.get("hash") != mz["hash"]:
        _rehacer_o_negarse(previa, mz, Path(salida), rehacer, avisos)
    escribir_json(Path(salida), mz)
    return dict(mz)


def _sin_medida(mz: dict[str, Any]) -> dict[str, Any]:
    """La matriz sin su sello ni la clave `medida`: lo que tiene que coincidir para que la nueva
    sea «la misma, con otra versión del método»."""
    d = {k: v for k, v in mz.items() if k != "hash"}
    d["parametros"] = {k: v for k, v in mz.get("parametros", {}).items() if k != "medida"}
    return d


def _rehacer_o_negarse(
    previa: dict[str, Any], nueva: dict[str, Any], salida: Path, rehacer: bool,
    avisos: list[str] | None,
) -> None:  # fmt: skip
    vieja_v, nueva_v = version_medida(previa), version_medida(nueva)
    ruta = f"{salida} ({str(previa.get('hash'))[:16]})"
    if nueva_v <= vieja_v or _sin_medida(previa) != _sin_medida(nueva):
        raise ErrorSpot(
            f"ya hay otra matriz fijada en {ruta}: la matriz se fija antes de medir y no se "
            "cambia (solo se rehace cuando cambia la versión del método de medida y nada más)"
        )
    if not rehacer:
        raise ErrorSpot(
            f"la matriz fijada en {ruta} es de la versión {vieja_v} del método de medida y la de "
            f"hoy es la {nueva_v} (la referencia paga la comisión y el swap de su regla): para "
            "rehacerla, `--rehacer`. Se guarda la anterior en `anteriores/` y las medidas de una "
            "y otra no se mezclan (huella distinta)"
        )
    medidos = [n for n in ("descubrimiento", "eleccion", "confirmacion")
               if (salida.parent / f"{n}.json").exists()]  # fmt: skip
    if medidos:
        raise ErrorSpot(
            f"no se rehace la matriz: ya hay {', '.join(medidos)} del método anterior (versión "
            f"{vieja_v}), y la selección y la confirmación no se repiten con otra medida"
        )
    destino = salida.parent / "anteriores"
    destino.mkdir(parents=True, exist_ok=True)
    h = str(previa["hash"])[:16]
    guardados: list[str] = []
    for nombre in (salida.name, "tiempos.json", "calibracion.json"):
        origen = salida.parent / nombre
        d = leer_json(origen)
        if d is None or (nombre != salida.name and d.get("huella_matriz") != previa["hash"]):
            continue
        copia = destino / f"{origen.stem}-v{vieja_v}-{h}{origen.suffix}"
        copia.write_bytes(origen.read_bytes())
        if nombre != salida.name:
            origen.unlink()
        guardados.append(copia.name)
    if avisos is not None:
        avisos.append(
            f"matriz rehecha: versión {vieja_v} -> {nueva_v} del método de medida (la referencia "
            f"paga la comisión y el swap medios de su regla). Anterior ({h}) guardada en "
            f"{destino}: {', '.join(guardados)}. Las medidas de la anterior no se usan. "
            "Si la calibración de la anterior falló, la repetición (`calibrar --repeticion`, "
            "semillas nuevas de la matriz) es la que permite el plan"
        )


# --- 2. Tiempos -----------------------------------------------------------------------------------


def tiempos(
    *,
    almacen: Almacen,
    matriz_ruta: Path,
    salida: Path,
    workers: int = 1,
    progreso: Progreso | None = None,
) -> dict[str, Any]:
    """Mide `n` combinaciones elegidas con semilla (tramo de descubrimiento, con todo lo que mide
    una combinación) y extrapola a la campaña entera. Todo como no selección: son las mismas
    pruebas que luego repite `descubrir` (misma semilla), y esa las pasa a selección sin sumarlas
    dos veces."""
    mz = leer_matriz(matriz_ruta)
    tp = mz["parametros"]["tiempos"]
    ids = sorted(c["id"] for c in mz["combinaciones"] if not c.get("sin_descubrimiento"))
    n = min(int(tp["n"]), len(ids))
    elegidas = sorted(
        ids[i] for i in np.random.default_rng(tp["semilla"]).choice(len(ids), n, replace=False)
    )
    por_id = {c["id"]: c for c in mz["combinaciones"]}
    items = [
        {"id": i, "activo": por_id[i]["activo"], "tipo": "tiempos", "salida": ""} for i in elegidas
    ]
    res = _ejecutar(_tareas(almacen, mz, items), workers, progreso, "tiempos")
    seg = [m["segundos"] for r in res for m in r["medidas"]]
    ctx = [r["contexto_s"] for r in res]
    media = float(np.mean(seg))
    ctx_medio = float(np.mean(ctx))
    total = len(ids)
    n_activos = len(mz["tramos"])
    sec = n_activos * ctx_medio + total * media
    cal = mz["parametros"]["calibracion"]
    datos = {
        "huella_matriz": mz["hash"],
        "semilla": tp["semilla"],
        "muestra": elegidas,
        "combinaciones_medidas": len(seg),
        "segundos_por_combinacion": {
            "media": media,
            "mediana": float(np.median(seg)),
            "maxima": float(np.max(seg)),
            "minima": float(np.min(seg)),
        },
        "segundos_contexto_por_activo": ctx_medio,
        "descubrimiento_estimado_s": {
            "secuencial": sec,
            **{
                f"{w}_trabajadores": n_activos * ctx_medio / min(w, n_activos)
                + total * media / min(w, n_activos)
                for w in (2, 4, 8)
            },
        },
        "calibracion_estimada_s": cal["semillas"] * (cal.get("n_combos") or total) * media,
        "confirmacion_estimada_s": 10 * media,
        "nota": "Cada combinación mide la regla, sin costes, el diferencial ×1,5 y 2 referencias.",
    }
    escribir_json(Path(salida), datos)
    return dict(leer_json(Path(salida)))


# --- 3. Calibración -------------------------------------------------------------------------------


def _muestra_calibracion(mz: dict[str, Any]) -> list[dict[str, Any]]:
    cal = mz["parametros"]["calibracion"]
    ids = sorted(c["id"] for c in mz["combinaciones"])
    n = min(int(cal["n_combos"]), len(ids))
    pos = np.random.default_rng(cal["semilla_muestra"]).choice(len(ids), n, replace=False)
    por_id = {c["id"]: c for c in mz["combinaciones"]}
    return [por_id[ids[i]] for i in sorted(pos)]


def _fabrica(
    carpeta: Path, mz: dict[str, Any], muestra: list[dict[str, Any]]
) -> Callable[[int], list[ComponenteSintetico]]:
    """El universo sin ventaja de una semilla con datos reales: cada combinación de la muestra con
    la señal barajada, su serie del descubrimiento partido (primera parte) y la de la
    «confirmación» (segunda parte) con su referencia al azar. Una combinación sin variación en el
    «descubrimiento» no se puede dimensionar y no entra."""
    idx = _indices(mz)

    def fabrica(semilla: int) -> list[ComponenteSintetico]:
        out: list[ComponenteSintetico] = []
        for c in muestra:
            i = idx[c["id"]]
            d = cb.leer_ligera(
                _ruta_ligera(carpeta / "calibracion" / str(semilla), "", c["activo"], i, "-d")
            )
            k = cb.leer_ligera(
                _ruta_ligera(carpeta / "calibracion" / str(semilla), "", c["activo"], i, "-c")
            )
            if float(np.std(d.rend)) == 0.0:
                continue
            out.append(
                ComponenteSintetico(
                    d.candidata(ya_mirada=c["ya_mirada"]), k.dias, k.rend, k.referencia("azar")
                )
            )
        return out

    return fabrica


def calibrar(
    *,
    almacen: Almacen,
    matriz_ruta: Path,
    salida: Path,
    workers: int = 1,
    repeticion: bool = False,
    progreso: Progreso | None = None,
) -> dict[str, Any]:
    """El paso 9 del plan, solo sobre el descubrimiento partido: el nulo (señal barajada en el
    grafo real, `medir_combinacion(barajar=...)`) con `calibrar_sin_ventaja` y el efecto plantado
    (`plantar_efecto`) con `calibrar_con_ventaja`. Escribe la tabla en `salida`. Todo como no
    selección. Con `repeticion`, las 200 semillas nuevas fijadas en la matriz (solo si la primera
    vuelta falló y no se repitió ya). Con una matriz de la fase 18, `calibrar_d1`: por cartera."""
    mz = leer_matriz(matriz_ruta)
    if cd.fase_de(mz) == 18:
        from core.flujos import spot_d1

        return spot_d1.calibrar_d1(
            almacen=almacen, mz=mz, salida=salida, workers=workers, repeticion=repeticion,
            progreso=progreso,
        )  # fmt: skip
    cal = mz["parametros"]["calibracion"]
    previo = leer_json(Path(salida)) or {}
    intentos: list[dict[str, Any]] = list(previo.get("intentos", []))
    if previo and previo.get("huella_matriz") != mz["hash"]:
        raise ErrorSpot("la calibración escrita es de otra matriz")
    if not previo:
        heredado = _intento_heredado(Path(salida).parent / "anteriores", mz)
        if heredado is not None:
            intentos = [heredado]
    if repeticion:
        if len(intentos) != 1 or intentos[0]["sin_ventaja"]["pasa"]:
            raise ErrorSpot("la repetición solo vale una vez, tras una primera vuelta que falló")
    elif intentos:
        if intentos[0].get("heredado"):
            raise ErrorSpot(
                "la primera vuelta ya se hizo con el método anterior (y falló): lo que permite el "
                "plan es la repetición, con las semillas nuevas de la matriz (`--repeticion`)"
            )
        raise ErrorSpot("la calibración ya está hecha (la repetición es `--repeticion`)")
    base = cal["semilla_base_repeticion"] if repeticion else cal["semilla_base"]
    semillas = [base + k for k in range(int(cal["semillas"]))]
    muestra = _muestra_calibracion(mz)
    carpeta = carpeta_de(almacen, mz)
    idx = _indices(mz)
    items = []
    for s in semillas:
        for c in muestra:
            for seg in ("d", "c"):
                ruta = _ruta_ligera(
                    carpeta / "calibracion" / str(s), "", c["activo"], idx[c["id"]], f"-{seg}"
                )
                if not ruta.exists():
                    items.append(
                        {"id": c["id"], "activo": c["activo"], "tipo": "calibracion",
                         "segmento": seg, "salida": str(ruta),
                         "semilla": cb.semilla_de(s, "barajada", c["id"], seg)}
                    )  # fmt: skip
    _ejecutar(_tareas(almacen, mz, items), workers, progreso, "calibracion")
    fab = _fabrica(carpeta, mz, muestra)
    vol = float(mz["parametros"]["vol_objetivo"])
    sin = calibrar_sin_ventaja(
        semillas=semillas, remuestreos=cal["remuestreos"], vol_objetivo=vol, fabrica=fab
    )
    con = calibrar_con_ventaja(
        cal["efectos"], semillas=semillas, remuestreos=cal["remuestreos"],
        n_plantadas=cal["n_plantadas"], vol_objetivo=vol, fabrica=fab,
    )  # fmt: skip
    intento = {
        "repeticion": repeticion,
        "metodo": {
            "version": version_medida(mz), "referencia_con_costes": referencia_con_costes(mz)
        },
        "semilla_base": base,
        "semillas": len(semillas),
        "sin_ventaja": {
            "pasa": bool(sin.pasa), "ks_p": float(sin.ks_p), "sin_cartera": int(sin.sin_cartera),
            "p": [float(x) for x in sin.p],
        },
        "con_ventaja": [
            {
                "efecto": f.efecto, "elegidas_medias": f.elegidas_medias,
                "plantadas_elegidas_medias": f.plantadas_elegidas_medias,
                "sharpe_medio": f.sharpe_medio, "p_mediana": f.p_mediana, "detecta": f.detecta,
            }
            for f in con
        ],
    }  # fmt: skip
    intentos.append(intento)
    if intento["sin_ventaja"]["pasa"]:
        estado = "pasa"
    else:
        estado = "falla_se_repite_una_vez" if not repeticion else "falla_dos_veces_se_para"
    datos = {
        "huella_matriz": mz["hash"],
        "parametros": cal,
        "muestra": [c["id"] for c in muestra],
        "intentos": intentos,
        "estado": estado,
        "que_valida": "el contraste por bloques y la selección mecánica (hasta el p final de la "
        "cadena); no el filtro de BH del §3, que solo le quita candidatas",
    }
    escribir_json(Path(salida), datos)
    return dict(leer_json(Path(salida)))


def _intento_heredado(carpeta: Path, mz: dict[str, Any]) -> dict[str, Any] | None:
    """El primer intento fallido de una calibración de una versión anterior del método de medida,
    guardada en `anteriores/` al rehacer la matriz: cuenta como la primera vuelta del plan §6, de
    modo que lo que sigue es la repetición con las semillas nuevas (y, si falla, se para)."""
    for ruta in sorted(carpeta.glob("calibracion-v*.json")):
        d = leer_json(ruta)
        its = (d or {}).get("intentos", [])
        if d is None or d.get("huella_matriz") == mz["hash"] or len(its) != 1:
            continue
        v = int(d.get("metodo", {}).get("version", 1))
        if its[0].get("repeticion") or its[0]["sin_ventaja"]["pasa"] or v >= version_medida(mz):
            continue
        return {**its[0], "heredado": {"huella_matriz": d["huella_matriz"], "version_medida": v}}
    return None


# --- 4. Descubrimiento ----------------------------------------------------------------------------


def leer_descubrimiento(ruta: Path, mz: dict[str, Any]) -> dict[str, Any]:
    d = leer_json(Path(ruta))
    if d is None:
        raise ErrorSpot(f"no existe el descubrimiento {ruta}: `spot-campana descubrir`")
    cb.comprobar_sello(d, "el descubrimiento")
    if d["huella_matriz"] != mz["hash"]:
        raise ErrorSpot("el descubrimiento es de otra matriz")
    return dict(d)


def descubrir(
    *,
    almacen: Almacen,
    matriz_ruta: Path,
    salida: Path = RUTA_DESCUBRIMIENTO,
    salida_md: Path = RUTA_DESCUBRIMIENTO_MD,
    workers: int = 1,
    progreso: Progreso | None = None,
) -> dict[str, Any]:
    """Mide las 416 en el tramo de descubrimiento (cuentan como selección) y escribe el informe
    con todas las combinaciones, las candidatas, la marca «ya mirada» y la cartera propuesta.
    Reanudable por combinación. Con una matriz de la fase 18 (siete carteras en D1):
    `descubrir_d1`."""
    mz = leer_matriz(matriz_ruta)
    if cd.fase_de(mz) == 18:
        from core.flujos import spot_d1

        return spot_d1.descubrir_d1(
            almacen=almacen, mz=mz, salida=salida, salida_md=salida_md, workers=workers,
            progreso=progreso,
        )  # fmt: skip
    carpeta = carpeta_de(almacen, mz)
    idx = _indices(mz)
    items = [
        {"id": c["id"], "activo": c["activo"], "tipo": "descubrimiento",
         "salida": str(_ruta_ligera(carpeta, "descubrimiento", c["activo"], idx[c["id"]]))}
        for c in mz["combinaciones"]
    ]  # fmt: skip
    pend = [it for it in items if not Path(it["salida"]).exists()]
    _ejecutar(_tareas(almacen, mz, pend), workers, progreso, "descubrimiento")
    ligeras = {it["id"]: cb.leer_ligera(Path(it["salida"])) for it in items}
    desc, _ = cb.resumen_descubrimiento(mz, ligeras)
    previo = leer_json(Path(salida))
    if previo is not None and previo.get("hash") != desc["hash"]:
        raise ErrorSpot(
            "ya hay otro descubrimiento escrito y no coincide con lo medido: ¿cambió algo?"
        )
    escribir_json(Path(salida), desc)
    Path(salida_md).parent.mkdir(parents=True, exist_ok=True)
    Path(salida_md).write_text(cb.informe_descubrimiento_md(desc, mz), encoding="utf-8")
    return dict(leer_json(Path(salida)))


# --- 5. Elección ----------------------------------------------------------------------------------


def elegir(
    *,
    almacen: Almacen,
    matriz_ruta: Path,
    componentes: list[str],
    descubrimiento_ruta: Path = RUTA_DESCUBRIMIENTO,
    salida: Path = RUTA_ELECCION,
    confirmacion_ruta: Path = RUTA_CONFIRMACION,
) -> dict[str, Any]:
    """La elección de Adrián: una lista de ids, o «propuesta» (la mecánica del §4) o
    «propuesta-sin-ya-miradas». La valida (solo avisos) y escribe el fichero sellado. Después de
    la confirmación ya no se puede cambiar: la nueva cartera sería descriptiva. Con una matriz de la
    fase 18, `elegir_d1`: una sola hipótesis o «ninguna»."""
    mz = leer_matriz(matriz_ruta)
    desc = leer_descubrimiento(descubrimiento_ruta, mz)
    if cd.fase_de(mz) == 18:
        from core.flujos import spot_d1

        return spot_d1.elegir_d1(
            almacen=almacen, mz=mz, desc=desc, componentes=componentes, salida=salida,
            confirmacion_ruta=confirmacion_ruta,
        )  # fmt: skip
    carpeta = carpeta_de(almacen, mz)
    if (carpeta / "confirmacion-1").exists() or Path(confirmacion_ruta).exists():
        raise ErrorSpot(
            "la cartera ya se confirmó: una cartera nueva es descriptiva (para confirmarla hace "
            "falta otro tramo, el holdout, con permiso de Adrián)"
        )
    origen = "manual"
    if len(componentes) == 1 and componentes[0] in ("propuesta", "propuesta-sin-ya-miradas"):
        origen = componentes[0]
        clave = "propuesta" if origen == "propuesta" else "propuesta_sin_ya_miradas"
        componentes = list(desc[clave]["ids"])
        if not componentes:
            raise ErrorSpot("la propuesta mecánica está vacía: no hay candidatas")
    filas = {f["id"]: f for f in desc["filas"]}
    idx = _indices(mz)
    elegidas = []
    for cid in componentes:
        if cid not in filas:
            raise ErrorSpot(f"{cid}: no es una combinación de la matriz")
        f = filas[cid]
        lig = cb.leer_ligera(_ruta_ligera(carpeta, "descubrimiento", f["activo"], idx[cid]))
        elegidas.append(lig.candidata(q_bh=f["q_bh"], ya_mirada=f["ya_mirada"]))
    el = cb.construir_eleccion(mz, desc, elegidas, origen)
    escribir_json(Path(salida), el)
    return dict(leer_json(Path(salida)))


# --- 6. Confirmación ------------------------------------------------------------------------------


def _cargar_escalera() -> Any:
    ruta = RAIZ_REPO / "docs" / "objetivo-1m" / "referencia" / "escalera_empresas.py"
    spec = importlib.util.spec_from_file_location("escalera_empresas", ruta)
    if spec is None or spec.loader is None:
        raise ErrorSpot(f"no se puede cargar {ruta}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def escalera_p1b(sharpe: float, mz: dict[str, Any]) -> dict[str, Any]:
    """P1-b: una celda de `docs/objetivo-1m/referencia/escalera_empresas.py` (las empresas de
    `docs/fondeo/empresas` con los supuestos declarados) con el Sharpe de la confirmación, **sin
    recorte**: 10 cuentas, 190 días y volatilidad del 1,5 % por defecto. Da la probabilidad de
    mantener 1 M fondeado 20 días hábiles (`mantiene`) y la de tocarlo (`toca`). No usa precios.
    Es una simulación de `caminos` caminos por celda: si es lenta, se baja en la matriz."""
    esc = mz["parametros"]["escalera"]
    mod = _cargar_escalera()
    carpeta = RAIZ_REPO / esc["carpeta_empresas"]
    nombres = sorted(p.stem for p in carpeta.glob("*.json"))
    perfiles = [cargar_empresa(carpeta / f"{n}.json") for n in nombres]
    sup = json.loads((RAIZ_REPO / esc["supuestos"]).read_text(encoding="utf-8")).get("empresas", {})
    aplicados: list[str] = []
    mundo, _entran, _fuera = mod.preparar(perfiles, "USD", mod.INICIAL, sup, aplicados)
    celda = mod.simular_celda(
        mundo, esc["dias"], esc["cuentas"], float(sharpe), esc["vol"], esc["caminos"],
        esc["semilla"], rondas=mod.RONDAS, obj=mod.OBJ, inicial=mod.INICIAL, mantener=mod.MANTENER,
    )  # fmt: skip
    return {
        "sharpe": float(sharpe), "dias": esc["dias"], "cuentas": esc["cuentas"], "vol": esc["vol"],
        "caminos": esc["caminos"], "mantiene": float(celda["mantiene"]),
        "toca": float(celda["toca"]), "cobro": float(celda["cobro"]),
        "bolsillo_p90": float(celda["bolsillo_p90"]), "supuestos_aplicados": len(aplicados),
        "llamada": "escalera_empresas.simular_celda(mundo, dias, cuentas, sharpe, vol, caminos, "
        "semilla, rondas=3, obj=1e6, inicial=5000, mantener=20)",
    }  # fmt: skip


def _parametros_de_cuenta(
    mz: dict[str, Any], fichas: list[FichaSimbolo], calendario: Calendario, perfil: PerfilProp
) -> tuple[ParametrosCuenta, list[str]]:
    cu = mz["parametros"]["cuenta"]
    exactos = cu["redondeo_lote"] == "exacto"
    p = parametros_cuenta(
        fichas[0],
        perfil.capital,
        calendario,
        exactos=exactos,
        margen_max=cu["margen_max"],
        max_divisa_neta=cu.get("max_divisa_neta"),  # fase 18: el límite al dólar (3)
    )
    avisos: list[str] = []
    if not exactos and len({(f.lote_paso, f.lote_min, f.lote_max) for f in fichas}) > 1:
        p = replace(
            p,
            paso_lote=max(f.lote_paso for f in fichas),
            lote_min=max(f.lote_min for f in fichas),
            lote_max=min(f.lote_max for f in fichas),
        )
        avisos.append("las fichas tienen lotes distintos: se usa el más restrictivo de todas")
    return p, avisos


def cuenta_y_fondeo(
    mz: dict[str, Any],
    medidas: list[MedidaSpot],
    factores: np.ndarray,
    perfil: PerfilProp,
    fichas: dict[str, FichaSimbolo],
) -> dict[str, Any]:
    """La cartera como **una cuenta** (capital y margen compartidos, lotes de la ficha, sin
    cobertura, con el flotante intradía) y `forja fondeo` con el perfil de P0b: la simulación del
    challenge sobre los días de esa cuenta y el criterio de ADR-0063 (al menos 40 % de pasar, como
    mucho 15 % de romper, coste por pase menor que el primer cobro, y operable)."""
    ops, barras = [], {}
    for m, f in zip(medidas, factores, strict=True):
        ops += con_factor(m.operaciones, float(f))
        barras[m.grafo.simbolo] = m.barras
    usadas = [fichas[s] for s in sorted(barras)]
    cals = {(f.zona_sesion, f.cierre_diario) for f in usadas}
    if len(cals) > 1:
        raise ErrorSpot("los activos de la cartera tienen calendarios distintos")
    calendario = Calendario(usadas[0].zona_sesion, usadas[0].cierre_diario)
    p, avisos = _parametros_de_cuenta(mz, usadas, calendario, perfil)
    res = simular_cuenta(ops, p, barras)
    d = res.a_dias()
    cu = mz["parametros"]["cuenta"]
    sim = simular(d, perfil, simulaciones=cu["simulaciones"], semilla=cu["semilla"])
    perdidas = res.rechazadas
    oper = operabilidad(
        {
            "episodios_lote": perdidas.get("lote_minimo", 0),
            "episodios_margen": perdidas.get("margen", 0),
        },
        len(res.aceptadas),
    )
    crit = criterio(
        "robusto", False,
        {"p_pasar": sim.p_pasar, "p_violar": sim.p_violar, "pago_medio": sim.pago_medio,
         "coste_por_pase": sim.coste_por_pase},
        0, None, perfil, oper,
    )  # fmt: skip
    f = res.flotante
    sharpe_cuenta = cs.sharpe_anual(np.asarray(f.cierre, float)) if f is not None else None
    return {
        "perfil": perfil.nombre,
        "capital": perfil.capital,
        "redondeo_lote": cu["redondeo_lote"],
        "aceptadas": len(res.aceptadas),
        "rechazadas": dict(res.rechazadas),
        "equity_final": float(res.equity_final),
        "sharpe_cuenta": sharpe_cuenta,
        "p_pasar": float(sim.p_pasar),
        "p_violar": {k: float(v) for k, v in sim.p_violar.items()},
        "pago_medio": float(sim.pago_medio),
        "coste_por_pase": sim.coste_por_pase,
        "operabilidad": oper,
        "criterio": crit,
        "avisos": avisos + list(res.avisos) + list(sim.avisos),
    }


def _universo(
    desc: dict[str, Ligera],
    conf: dict[str, Ligera],
    filas: dict[str, dict[str, Any]],
    tipo_ref: str,
) -> list[ComponenteSintetico]:
    """Lo que consume `cadena`: la candidata del descubrimiento y, aparte, la confirmación con su
    referencia (`azar`, o la otra de ADR-0005 en `diaria`)."""
    out = []
    for cid, d in desc.items():
        k = conf[cid]
        if tipo_ref == "azar":
            ref = k.referencia("azar")
        else:
            otra = next((t for t in k.referencias if t != "azar"), None)
            ref = k.referencia(otra) if otra else np.zeros(len(k.dias))
        f = filas[cid]
        out.append(
            ComponenteSintetico(
                d.candidata(q_bh=f["q_bh"], ya_mirada=f["ya_mirada"]), k.dias, k.rend, ref
            )
        )
    return out


def _sharpe_de(universo: list[ComponenteSintetico], ids: list[str], factores: np.ndarray) -> float:
    por_id = {c.candidata.id: c for c in universo}
    _, r = cs.combinar([(por_id[i].dias_conf, por_id[i].rend_conf) for i in ids], factores)
    return cs.sharpe_anual(r)


def _contraste_json(r: ResultadoCadena) -> dict[str, Any]:
    c = r.contraste
    s = r.contraste_sin_ya_miradas
    return {
        "p": r.p,
        "media_diaria": None if c is None else c.media,
        "dias": None if c is None else c.n,
        "p_sin_ya_miradas": None if s is None else s.p,
        "media_diaria_sin_ya_miradas": None if s is None else s.media,
        "p_p1a": r.p_p1a, "ya_miradas": list(r.ya_miradas),
    }  # fmt: skip


def siguiente_uso(carpeta: Path) -> int:
    n = 1
    while (carpeta / f"confirmacion-{n}" / "resultado.json").exists():
        n += 1
    return n


def _ruta_resultado(salida: Path, uso: int) -> Path:
    return Path(salida) if uso == 1 else Path(salida).with_name(f"{Path(salida).stem}-{uso}.json")


def confirmar(
    *,
    almacen: Almacen,
    registro: Registro,
    matriz_ruta: Path,
    descubrimiento_ruta: Path = RUTA_DESCUBRIMIENTO,
    eleccion_ruta: Path = RUTA_ELECCION,
    salida: Path = RUTA_CONFIRMACION,
    repo: Path = RAIZ_REPO,
    segundo_uso: bool = False,
    workers: int = 1,
    progreso: Progreso | None = None,
) -> dict[str, Any]:
    """La confirmación de la cartera elegida, **una sola vez**.

    Se niega si la elección no está en un commit sin cambios (`comprobar_commiteado`) o si ya hay
    un resultado de confirmación; con `segundo_uso` repite la medida en una carpeta aparte, la
    marca como segundo uso y publica las dos (`confirmacion-2.json`). Una confirmación cortada se
    reanuda donde quedó: no cuenta como segundo uso hasta que escribe su resultado. Con una
    matriz de la fase 18, `confirmar_d1` (con el swap de la ficha y con swap cero)."""
    mz = leer_matriz(matriz_ruta)
    desc = leer_descubrimiento(descubrimiento_ruta, mz)
    if cd.fase_de(mz) == 18:
        from core.flujos import spot_d1

        return spot_d1.confirmar_d1(
            almacen=almacen, registro=registro, mz=mz, desc=desc, eleccion_ruta=eleccion_ruta,
            salida=salida, repo=repo, segundo_uso=segundo_uso, workers=workers, progreso=progreso,
        )  # fmt: skip
    el = leer_json(Path(eleccion_ruta))
    if el is None:
        raise ErrorSpot(f"no existe la elección {eleccion_ruta}: `spot-campana elegir`")
    cb.comprobar_eleccion(el, mz, desc)
    commit = cb.comprobar_commiteado(Path(eleccion_ruta), Path(repo))
    carpeta = carpeta_de(almacen, mz)
    uso = siguiente_uso(carpeta)
    if uso > 1 and not segundo_uso:
        raise ErrorSpot(
            f"la cartera ya se confirmó (uso {uso - 1}): la confirmación se abre una sola vez. Un "
            "error posterior se repite con `--segundo-uso`, que lo marca y publica las dos"
        )
    if uso == 1 and segundo_uso:
        raise ErrorSpot("no hay una primera confirmación: `--segundo-uso` repite una ya hecha")
    if uso == 1 and _ruta_resultado(salida, 1).exists():
        raise ErrorSpot(f"ya existe {salida}: la confirmación se abre una sola vez")
    carp_uso = carpeta / f"confirmacion-{uso}"
    carp_uso.mkdir(parents=True, exist_ok=True)
    marca = carp_uso / "iniciada.json"
    if marca.exists():
        if leer_json(marca)["eleccion"] != el["hash"]:
            raise ErrorSpot("hay una confirmación empezada con otra elección")
    else:
        ahora = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        escribir_json(
            marca, {"eleccion": el["hash"], "commit": commit, "uso": uso, "inicio": ahora}
        )

    ids = [c["id"] for c in el["componentes"]]
    por_id = {c["id"]: c for c in mz["combinaciones"]}
    idx = _indices(mz)
    avisar(progreso, "confirmacion", 1, 4)
    items = [
        {"id": i, "activo": por_id[i]["activo"], "tipo": "confirmacion",
         "salida": str(carp_uso / f"{idx[i]:03d}.pkl")}
        for i in ids
    ]  # fmt: skip
    _ejecutar(
        _tareas(almacen, mz, [it for it in items if not Path(it["salida"]).exists()]),
        workers, progreso, "confirmacion",
    )  # fmt: skip
    medidas = {}
    for it in items:
        medidas[it["id"]] = pickle.loads(Path(it["salida"]).read_bytes())
    conf = {i: cb.ligera_de(m) for i, m in medidas.items()}
    carpeta_desc = {
        i: cb.leer_ligera(_ruta_ligera(carpeta, "descubrimiento", por_id[i]["activo"], idx[i]))
        for i in ids
    }
    filas = {f["id"]: f for f in desc["filas"]}
    p = mz["parametros"]

    # El contraste por bloques contra cada referencia de ADR-0005, con y sin las «ya mirada».
    avisar(progreso, "contraste", 2, 4)
    tipos = ["azar"] + (["diaria"] if all(len(c.referencias) > 1 for c in conf.values()) else [])
    contrastes: dict[str, ResultadoCadena] = {}
    universos: dict[str, list[ComponenteSintetico]] = {}
    for tipo in tipos:
        universos[tipo] = _universo(carpeta_desc, conf, filas, tipo)
        contrastes[tipo] = cadena(
            universos[tipo], vol_objetivo=p["vol_objetivo"], remuestreos=p["remuestreos_cartera"],
            semilla=cb.semilla_de(p["semilla"], "contraste", tipo), bloque=p["bloque"], ids=ids,
        )  # fmt: skip
    r0 = contrastes["azar"]
    f_el = np.array([c["factor_riesgo"] for c in el["componentes"]])
    if not np.allclose(r0.factores, f_el, rtol=1e-9):
        raise ErrorSpot("los factores de riesgo de la elección no son los que da el descubrimiento")
    ya = [c["id"] for c in el["componentes"] if c["ya_mirada"]]
    limpias = [i for i in ids if i not in ya]
    todas_ya = not limpias
    factores_puerta = r0.factores if not ya else (r0.factores_sin_ya_miradas if limpias else None)
    ids_puerta = ids if not ya else limpias
    p_p1a = max(r.p_p1a for r in contrastes.values())
    sharpe_conf = r0.sharpe_conf
    sharpe_puerta = (
        _sharpe_de(universos["azar"], ids_puerta, factores_puerta)
        if factores_puerta is not None
        else None
    )

    # La cuenta única y `forja fondeo` con el perfil de P0b (completa y sin las «ya mirada»).
    avisar(progreso, "fondeo", 3, 4)
    pf = p["perfil"]
    emp = cargar_empresa(RAIZ_REPO / "docs" / "fondeo" / "empresas" / f"{pf['empresa']}.json")
    perfil = perfil_prop(emp, pf["programa"], pf["capital"])
    fichas = {s: fichas_ejemplo()[s] for s in {por_id[i]["activo"] for i in ids}}
    completa = cuenta_y_fondeo(mz, [medidas[i] for i in ids], r0.factores, perfil, fichas)
    sin_ya = (
        cuenta_y_fondeo(
            mz, [medidas[i] for i in limpias], r0.factores_sin_ya_miradas, perfil, fichas
        )
        if ya and limpias and r0.factores_sin_ya_miradas is not None
        else None
    )
    puerta_cuenta = completa if not ya else sin_ya

    # P1-b: la escalera con el Sharpe de la confirmación, sin recorte.
    escalera = None
    if sharpe_puerta is not None:
        escalera = escalera_p1b(sharpe_puerta, mz)
    pu = cb.puertas(
        p_contraste=p_p1a,
        apta=bool(puerta_cuenta["criterio"]["apta"]) if puerta_cuenta else False,
        sharpe=float(sharpe_puerta) if sharpe_puerta is not None else 0.0,
        prob_millon=None if escalera is None else escalera["mantiene"],
        parametros=p,
        todas_ya_miradas=todas_ya,
    )

    # Una sola prueba del registro, con sus miembros enlazados (ADR-0063).
    avisar(progreso, "registro", 4, 4)
    prueba_id = _registrar_cartera(
        registro,
        mz,
        el,
        medidas,
        ids,
        r0,
        p_p1a,
        sharpe_conf,
        uso,
        str(_ruta_resultado(salida, uso)),
    )
    datos = cb.sellar(
        {
            "version": cb.VERSION,
            "uso": uso,
            "segundo_uso": uso > 1,
            "huella_matriz": mz["hash"],
            "huella_descubrimiento": desc["hash"],
            "eleccion": {"hash": el["hash"], "commit": commit, "origen": el["origen"]},
            "prueba_id": prueba_id,
            "miembros": [
                {
                    "id": i,
                    "ya_mirada": i in ya,
                    "factor_riesgo": float(f),
                    "n_operaciones": conf[i].n_operaciones,
                    "sharpe_confirmacion": conf[i].sharpe,
                    "sharpe_descubrimiento": filas[i]["sharpe"],
                    "tramo": [ts_a_iso(medidas[i].desde), ts_a_iso(medidas[i].hasta)],
                }
                for i, f in zip(ids, r0.factores, strict=True)
            ],
            "contrastes": {t: _contraste_json(r) for t, r in contrastes.items()},
            "p_contraste_p1a": p_p1a,
            "sharpe_confirmacion": sharpe_conf,
            "sharpe_confirmacion_puerta": sharpe_puerta,
            "cuenta": {"completa": completa, "sin_ya_miradas": sin_ya},
            "escalera": escalera,
            "puertas": pu,
            "avisos": [a["texto"] for a in el["avisos"]],
            "nota": NOTA,
        }
    )
    escribir_json(carp_uso / "resultado.json", datos)
    escribir_json(_ruta_resultado(salida, uso), datos)
    return dict(datos)


def _registrar_cartera(
    registro: Registro,
    mz: dict[str, Any],
    el: dict[str, Any],
    medidas: dict[str, MedidaSpot],
    ids: list[str],
    r: Any,  # algo con `.factores` (un `ResultadoCadena` en la fase 17)
    p: float,
    sharpe: float,
    uso: int,
    manifiesto: str,
    *,
    tipo_semilla: str = "azar",
    seleccion: bool = True,
    extra: dict[str, Any] | None = None,
) -> int:
    """La cartera como una prueba (tipo `portafolio`, tramo `oos`) y sus miembros enlazados como
    familias madre: sus pruebas cuentan en la N de la cartera (ADR-0051, ADR-0063). Fase 18:
    `tipo_semilla` (la referencia de la semilla del contraste), `seleccion` (falso en la variante
    con el swap a cero, que no cuenta) y `extra` (parámetros que la distinguen)."""
    ms = [medidas[i] for i in ids]
    g0 = ms[0].grafo
    fam = sha256_canonico({"cartera_spot": mz["hash"], "eleccion": el["hash"]})
    logica = sha256_canonico(
        {
            "cartera_spot": [
                [i, m.grafo.hash, float(f)] for i, m, f in zip(ids, ms, r.factores, strict=True)
            ]
        }
    )
    params: dict[str, Any] = {
        "cartera.miembros": len(ids),
        "cartera.eleccion": el["hash"][:16],
        "cartera.uso": uso,
        "cartera.vol_objetivo": float(el["vol_objetivo"]),
        "cartera.remuestreos": int(mz["parametros"]["remuestreos_cartera"]),
        "cartera.bloque": int(mz["parametros"]["bloque"]),
    } | (extra or {})
    desde = min(m.desde for m in ms)
    hasta = max(m.hasta for m in ms)
    ficha = fichas_ejemplo()[g0.simbolo]
    from core.flujos.backtest import costes_de

    prueba = Prueba(
        hash_logica=logica,
        hash_familia=fam,
        dataset_id="+".join(sorted({mz["tramos"][m.grafo.simbolo]["dataset_id"] for m in ms})),
        simbolo="CARTERA",
        timeframe=cd.temporalidad(mz),
        tramo="oos",
        desde=ts_a_iso(desde),
        hasta=ts_a_iso(hasta),
        tipo="portafolio",
        cuenta_seleccion=seleccion,  # una sola prueba de una cartera fija: la que se abre una vez
        params=params,
        costes_hash=costes_de(ficha, config_spot()).hash,
        semilla=cb.semilla_de(mz["parametros"]["semilla"], "contraste", tipo_semilla),
        metricas={"p": p, "sharpe": sharpe, "miembros": len(ids)},
        manifiesto_ruta=manifiesto,
    )
    pid = registro.registrar(prueba)
    for m in ms:
        registro.enlazar_familia(
            fam, hash_familia(m.grafo.grafo),
            f"cartera spot de la fase {cd.fase_de(mz)} (ADR-0063)",
        )  # fmt: skip
    return pid


# --- 7. El informe --------------------------------------------------------------------------------


def _porque(criterio_: dict[str, Any]) -> str:
    return ": " + "; ".join(criterio_["explicacion"]) if criterio_["explicacion"] else ""


def _p(x: float | None, d: int = 3) -> str:
    return "—" if x is None else f"{x:.{d}f}".replace(".", ",")


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{100 * x:.1f} %".replace(".", ",")


def informe_md(
    mz: dict[str, Any],
    tiempos_: dict[str, Any] | None,
    calibracion: dict[str, Any] | None,
    desc: dict[str, Any] | None,
    eleccion: dict[str, Any] | None,
    confirmaciones: list[dict[str, Any]],
) -> str:
    """El informe de la campaña: todo lo que haya, y «pendiente» de lo que no. Una sola nota."""
    t = mz["totales"]
    primero = mz["tramos"][next(iter(mz["tramos"]))]
    out = [
        "# Campaña spot (fase 17)",
        "",
        f"Matriz `{mz['hash'][:16]}`: {t['combinaciones']} combinaciones en {len(t['por_activo'])} "
        f"activos, {t['ya_miradas']} de ellas «ya mirada» (confirmación descriptiva). "
        f"Descubrimiento hasta el {primero['confirmacion']['desde']}; "
        "confirmación desde esa fecha hasta el corte del holdout, que no se abre.",
        "",
    ]
    p = mz["parametros"]
    out += [
        "## Parámetros del registro previo",
        "",
        "| Parámetro | Valor |",
        "|---|---|",
        f"| Riesgo base por combinación | {p['riesgo_pct']} % |",
        f"| Volatilidad diaria de la cartera | {_pct(p['vol_objetivo'])} |",
        f"| Cuenta | {p['cuenta']['capital']:g}, lotes «{p['cuenta']['redondeo_lote']}», margen "
        f"máx. {p['cuenta']['margen_max']:g} |",
        f"| Perfil de la empresa | {p['perfil']['empresa']} {p['perfil']['programa']} "
        f"{p['perfil']['capital']:g} |",
        f"| Puertas | p < {p['puertas']['p1a_p']}; "
        f"escalera ≥ {_pct(p['puertas']['p1b_prob_min'])}; "
        f"auditoría con Sharpe > {p['puertas']['auditoria_sharpe']} |",
        f"| Semilla base | {p['semilla']} |",
        "",
    ]
    out += ["## Tiempos", ""]
    if tiempos_:
        s = tiempos_["segundos_por_combinacion"]
        e = tiempos_["descubrimiento_estimado_s"]
        out += [
            f"{tiempos_['combinaciones_medidas']} combinaciones medidas: {_p(s['media'], 1)} s de "
            f"media por combinación ({_p(s['minima'], 1)} a {_p(s['maxima'], 1)}). Descubrimiento "
            f"estimado: {_p(e['secuencial'] / 3600, 1)} h en secuencial, "
            f"{_p(e['8_trabajadores'] / 3600, 1)} h con 8 trabajadores. Calibración estimada: "
            f"{_p(tiempos_['calibracion_estimada_s'] / 3600, 1)} h (secuencial).",
            "",
        ]
    else:
        out += ["Pendiente.", ""]
    out += ["## Calibración (no mira la confirmación)", ""]
    if calibracion:
        for k, it in enumerate(calibracion["intentos"], 1):
            sv = it["sin_ventaja"]
            out += [
                f"**Intento {k}{' (repetición)' if it['repeticion'] else ''}**, {it['semillas']} "
                f"semillas: sin ventaja, p final uniforme con KS p = {_p(sv['ks_p'])} "
                f"({'pasa' if sv['pasa'] else 'NO pasa'}; {sv['sin_cartera']} sin cartera).",
                "",
                "| Efecto plantado (Sharpe) | Elegidas | De ellas, plantadas "
                "| Sharpe de la cartera | p mediana | Detectada (p < 0,01) |",
                "|---|---|---|---|---|---|",
            ]
            out += [
                f"| {f['efecto']:g} | {_p(f['elegidas_medias'], 1)} | "
                f"{_p(f['plantadas_elegidas_medias'], 1)} | {_p(f['sharpe_medio'], 2)} | "
                f"{_p(f['p_mediana'])} | {_pct(f['detecta'])} |"
                for f in it["con_ventaja"]
            ]
            out.append("")
        out += [f"Estado: {calibracion['estado']}. {calibracion['que_valida']}.", ""]
    else:
        out += ["Pendiente.", ""]
    out += ["## Descubrimiento", ""]
    if desc:
        e = desc["embudo"]
        out += [
            f"De {e['combinaciones']} combinaciones, {e['spread_x15']} son candidatas "
            f"(más de {cs.MIN_OPERACIONES} operaciones: {e['operaciones']}; Sharpe en las dos "
            f"mitades: {e['sharpe_mitades']}; q de BH: {e['q_bh']}; coste: {e['coste']}). "
            "Todas las "
            "combinaciones y sus métricas, en `docs/spot/descubrimiento.md`.",
            "",
        ]
    else:
        out += ["Pendiente.", ""]
    out += ["## Elección de Adrián", ""]
    if eleccion:
        out += ["| Componente | Ya mirada | Factor de riesgo |", "|---|---|---|"]
        out += [
            f"| {c['id']} | {'sí' if c['ya_mirada'] else 'no'} | {_p(c['factor_riesgo'], 3)} |"
            for c in eleccion["componentes"]
        ]
        out += [""] + [f"- Aviso: {a['texto']}" for a in eleccion["avisos"]] + [""]
    else:
        out += ["Pendiente.", ""]
    out += ["## Confirmación", ""]
    if not confirmaciones:
        out += [
            "Pendiente: la confirmación se abre una sola vez, con la elección en un commit.",
            "",
        ]
    for c in confirmaciones:
        out += [
            f"### Uso {c['uso']}"
            + (" (segundo uso: repetición tras un error)" if c["segundo_uso"] else ""),
            "",
        ]
        for tipo, x in c["contrastes"].items():
            out.append(
                f"- Contraste por bloques contra la referencia «{tipo}»: p = {_p(x['p'], 4)}; "
                f"sin las «ya mirada»: {_p(x['p_sin_ya_miradas'], 4)} "
                f"(la puerta usa {_p(x['p_p1a'], 4)})."
            )
        out.append(f"- Sharpe de la confirmación: {_p(c['sharpe_confirmacion'], 2)} "
                   f"(el de la puerta: {_p(c['sharpe_confirmacion_puerta'], 2)}).")  # fmt: skip
        for nombre, cu in c["cuenta"].items():
            if cu is None:
                continue
            out.append(
                f"- Cuenta única ({nombre.replace('_', ' ')}), {cu['perfil']}: pasa el "
                f"{_pct(cu['p_pasar'])}, rompe la diaria el {_pct(cu['p_violar']['diaria'])} y la "
                f"total el {_pct(cu['p_violar']['total'])}; "
                f"{'APTA' if cu['criterio']['apta'] else 'no apta'}{_porque(cu['criterio'])}."
            )
        e = c["escalera"]
        if e:
            out.append(
                f"- Escalera con empresas (Sharpe {_p(e['sharpe'], 2)}, {e['cuentas']} cuentas, "
                f"{e['dias']} días, sin recorte): mantiene 1 M el {_pct(e['mantiene'])}."
            )
        pu = c["puertas"]
        out += [
            f"- **P1-a: {'sí' if pu['p1a'] else 'no'}. P1-b: {'sí' if pu['p1b'] else 'no'}.** "
            f"{pu['estado']}.",
            "",
        ]
    out += [NOTA, ""]
    return "\n".join(out)


def escribir_informe(
    *,
    matriz_ruta: Path = RUTA_MATRIZ,
    salida: Path = RUTA_INFORME,
    tiempos_ruta: Path = RUTA_TIEMPOS,
    calibracion_ruta: Path = RUTA_CALIBRACION,
    descubrimiento_ruta: Path = RUTA_DESCUBRIMIENTO,
    eleccion_ruta: Path = RUTA_ELECCION,
    confirmacion_ruta: Path = RUTA_CONFIRMACION,
) -> Path:
    mz = leer_matriz(matriz_ruta)
    if cd.fase_de(mz) == 18:
        from core.flujos import spot_d1

        return spot_d1.escribir_informe_d1(
            mz=mz, salida=salida, tiempos_ruta=tiempos_ruta, calibracion_ruta=calibracion_ruta,
            descubrimiento_ruta=descubrimiento_ruta, eleccion_ruta=eleccion_ruta,
            confirmacion_ruta=confirmacion_ruta,
        )  # fmt: skip
    confs = []
    uso = 1
    while True:
        c = leer_json(_ruta_resultado(confirmacion_ruta, uso))
        if c is None:
            break
        cb.comprobar_sello(c, f"la confirmación {uso}")
        confs.append(c)
        uso += 1
    texto = informe_md(
        mz, leer_json(tiempos_ruta), leer_json(calibracion_ruta), leer_json(descubrimiento_ruta),
        leer_json(eleccion_ruta), confs,
    )  # fmt: skip
    Path(salida).parent.mkdir(parents=True, exist_ok=True)
    Path(salida).write_text(texto, encoding="utf-8")
    return Path(salida)
