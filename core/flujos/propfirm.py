"""El estudio de prop firm de una estrategia (plan de la fase 6, §1).

1. El motor corre la estrategia en su **tramo de prueba** (el 25 % final antes del holdout, fuera
   de muestra respecto al entrenamiento) o, si se pide, en todo lo anterior al corte. Nunca en el
   holdout (ADR-0003).
2. Sus días se remuestrean para simular el challenge con el riesgo actual y con varios factores.
3. El mejor factor se confirma con el **motor real** a ese riesgo (el redondeo del lote y el
   interés compuesto cambian el resultado), y esa es la cifra que cuenta.

Cada factor simulado y la confirmación cuentan en el registro de pruebas, en una familia propia.
"""

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from core.canonico import sha256_canonico
from core.data.almacen import Almacen
from core.data.formato import ts_a_iso
from core.engine.motor import Config, ejecutar
from core.flujos.backtest import a_ns, costes_de, params_de
from core.flujos.quantlab import _carpeta, _escribir, mercado_hasta_corte
from core.graph.catalogo import CATALOGO
from core.graph.esquema import Grafo, ParamNumerico
from core.graph.hash import hash_familia, hash_logica
from core.propfirm import Dias, PerfilProp, ResultadoSim, ajustar, dias_de, mejor, simular
from core.trials.registro import Prueba, Registro
from core.validate.particion import Particion

FACTORES = [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0]

# Los parámetros de riesgo de cada nodo que escalan con el factor.
_RIESGO = {
    "riesgo.lote_fijo": ("lotes",),
    "riesgo.porcentaje": ("riesgo_pct",),
    "riesgo.dinero": ("importe",),
    "riesgo.modo_recuperacion": ("riesgo_pct",),
}


@dataclass
class ResultadoProp:
    carpeta: Path
    datos: dict[str, Any]
    prueba_ids: list[int]
    avisos: list[str] = field(default_factory=list)


# Más de esta fracción de entradas perdidas por lote mínimo o margen: no operable (plan de la
# fase 14, §3; fijado antes de medir).
OPERABLE_MAX = 0.10


def entradas_abiertas(operaciones: Any) -> int:
    """Las entradas que de verdad se abrieron: únicas por (orden, k_entrada). Cada cierre parcial
    añade una fila a la tabla de operaciones, así que `num_rows` no son entradas."""
    if operaciones.num_rows == 0:
        return 0
    cols = operaciones.select(["orden", "k_entrada"]).to_pydict()
    return len(set(zip(cols["orden"], cols["k_entrada"], strict=True)))


def operabilidad(descartes: dict[str, int], entradas: int) -> dict[str, Any]:
    """¿Se puede operar con el capital del perfil y los lotes de la ficha? Los episodios de
    rechazo por lote mínimo o por margen frente a todas las entradas que la regla quiso abrir."""
    lote = int(descartes.get("episodios_lote", 0))
    margen = int(descartes.get("episodios_margen", 0))
    total = entradas + lote + margen
    fraccion = (lote + margen) / total if total else 0.0
    return {
        "entradas": entradas,
        "episodios_lote": lote,
        "episodios_margen": margen,
        "fraccion_perdida": fraccion,
        "maximo": OPERABLE_MAX,
        "operable": fraccion <= OPERABLE_MAX + 1e-12,
    }


def escalar_riesgo(grafo: Grafo, factor: float) -> Grafo:
    """El grafo con el riesgo de cada orden multiplicado por `factor` (el lote, el %, el importe;
    en el Kelly, el inicial, el piso y los topes), sin pasar del máximo del parámetro ni del de su
    catálogo (si no, el grafo no validaría)."""
    nodos = []
    for n in grafo.nodos:
        nombres: tuple[str, ...] = _RIESGO.get(n.tipo, ())
        if n.tipo.startswith("riesgo.kelly"):
            nombres = tuple(k for k in n.params if k.endswith("_pct") or k.startswith("tope_"))
        if not nombres:
            nodos.append(n)
            continue
        params = dict(n.params)
        tipo = CATALOGO.buscar(n.tipo)
        for k in nombres:
            p = params[k]
            if isinstance(p, ParamNumerico):
                espec = tipo.params.get(k) if tipo is not None else None
                topes = [x for x in (p.max, espec.max if espec else None) if x is not None]
                valor = float(p.valor) * factor
                if topes:
                    valor = min(valor, float(min(topes)))
                params[k] = p.model_copy(update={"valor": valor})
        nodos.append(n.model_copy(update={"params": params}))
    return grafo.model_copy(update={"nodos": nodos})


def _operado(ops: Any, ts: np.ndarray) -> np.ndarray:
    """Por barra de la estrategia: si en ella entró alguna operación (un día operado es un día
    con alguna entrada, como cuentan las prop firms)."""
    out = np.zeros(len(ts), bool)
    if ops.num_rows == 0:
        return out
    ent = np.asarray(ops.column("entrada_ts").to_numpy(), np.int64)
    a = np.searchsorted(ts, ent, side="right") - 1
    out[a[a >= 0]] = True
    return out


def _fin_de_semana(ops: Any) -> int:
    """Operaciones que siguen abiertas un sábado (UTC)."""
    if ops.num_rows == 0:
        return 0
    n = 0
    for e, s in zip(
        ops.column("entrada_ts").to_pylist(), ops.column("salida_ts").to_pylist(), strict=True
    ):
        de = datetime.fromtimestamp(int(e) / 1e9, UTC).date()
        a = datetime.fromtimestamp(int(s) / 1e9, UTC).date()
        dias = (a - de).days
        if dias >= 7 or any((de.weekday() + k) % 7 == 5 for k in range(1, dias + 1)):
            n += 1
    return n


def operaciones_en_noticias(ops: Any, ficha: Any, minutos: int) -> list[dict[str, Any]] | None:
    """Las operaciones abiertas o cerradas a menos de `minutos` de una noticia de alta importancia
    de las monedas del símbolo (fase 8), con su evento. None si no hay calendario."""
    from core.data import calendario as cal

    tabla, _ = cal.activo()
    if tabla is None:
        return None
    imp = tabla.column("importancia").to_numpy()
    mon = np.asarray(tabla.column("moneda").to_pylist(), dtype=object)
    sel = (imp >= 3) & np.isin(mon, list(cal.monedas_de(ficha)))
    ev = tabla.column("ts").to_numpy()[sel]
    nombres = np.asarray(tabla.column("nombre").to_pylist(), dtype=object)[sel]
    orden = np.argsort(ev, kind="stable")
    ev, nombres = ev[orden], nombres[orden]
    margen = minutos * 60 * 10**9
    out = []
    for o in ops.to_pylist() if ops.num_rows else []:
        for cuando, momento in (("entrada", o["entrada_ts"]), ("salida", o["salida_ts"])):
            if o["motivo"] == "fin_datos" and cuando == "salida":
                continue  # el final de los datos no es una salida de verdad
            k = int(np.searchsorted(ev, momento - margen, side="left"))
            if k < len(ev) and ev[k] <= momento + margen:
                fila = {"orden": o["orden"], cuando: ts_a_iso(int(momento))}
                fila |= {"evento": str(nombres[k]), "hora_evento": ts_a_iso(int(ev[k]))}
                out.append(fila)
                break
    return out


def _dias(grafo: Grafo, m: Any, cfg: Config, desde_ns: int) -> tuple[Dias, Any]:
    r = ejecutar(grafo, m, cfg)
    ts = m.barra.ts
    sel = ts >= desde_ns
    operado = _operado(r.operaciones, ts)
    return dias_de(np.asarray(r.equity)[sel], m.barra.dia[sel], operado[sel], cfg.capital), r


def _metricas(r: ResultadoSim) -> dict[str, Any]:
    return {
        "p_pasar": r.p_pasar,
        "p_violar_diaria": r.p_violar["diaria"],
        "p_violar_total": r.p_violar["total"],
        "p_violar_tiempo": r.p_violar["tiempo"],
        "factor_riesgo": r.factor_riesgo,
    }


def estudio_prop(
    grafo: Grafo,
    simbolo: str,
    perfil: PerfilProp,
    *,
    almacen: Almacen,
    registro: Registro,
    tf: str | None = None,
    tramo: str = "prueba",
    factores: list[float] | None = None,
    simulaciones: int = 5000,
    semilla: int = 0,
    dataset_id: str | None = None,
) -> ResultadoProp:
    if tramo not in ("prueba", "todo"):
        raise ValueError("el tramo es «prueba» (fuera de muestra) o «todo» (antes del holdout)")
    factores = sorted(set(factores or FACTORES) | {1.0})
    m, ficha, dataset_id, corte, avisos = mercado_hasta_corte(
        simbolo, tf or grafo.timeframe, almacen, registro, dataset_id
    )
    part = Particion.calcular(int(m.base.ts[0]), a_ns(corte))
    desde_ns = part.corte_is if tramo == "prueba" else int(m.base.ts[0])
    if tramo == "todo":
        avisos.append(
            "Con todo lo anterior al corte entra el tramo de entrenamiento: si los parámetros se "
            "optimizaron ahí, la probabilidad de pasar sale optimista."
        )
    cfg = Config(
        capital=perfil.capital,
        apalancamiento=perfil.apalancamiento,
        operar_desde_ns=desde_ns if tramo == "prueba" else None,
    )
    dias_base, r_base = _dias(grafo, m, cfg, desde_ns)
    if dias_base.operado.sum() < 10:
        raise ValueError("la estrategia opera menos de 10 días en el tramo: no hay qué simular")
    sims = ajustar(dias_base, perfil, factores, simulaciones=simulaciones, semilla=semilla)
    elegido = mejor(sims)
    dias_conf, r_conf = _dias(escalar_riesgo(grafo, elegido.factor_riesgo), m, cfg, desde_ns)
    confirmado = simular(dias_conf, perfil, simulaciones=simulaciones, semilla=semilla)
    confirmado.factor_riesgo = elegido.factor_riesgo
    # Con el riesgo confirmado, el capital del perfil y los lotes reales de la ficha.
    oper = operabilidad(r_conf.descartes, entradas_abiertas(r_conf.operaciones)) | {
        "ficha": ficha.fuente_ficha
    }
    if oper["episodios_lote"] or oper["episodios_margen"]:
        avisos.append(
            f"Con {perfil.capital:g} de capital y los lotes de la ficha se pierden "
            f"{oper['episodios_lote'] + oper['episodios_margen']} de "
            f"{oper['entradas'] + oper['episodios_lote'] + oper['episodios_margen']} entradas "
            f"({100 * oper['fraccion_perdida']:.1f} %) por lote mínimo o margen"
            + ("." if oper["operable"] else f": más del {100 * OPERABLE_MAX:g} %, no operable.")
        )
    if ficha.fuente_ficha == "manual":
        avisos.append("La operabilidad usa la ficha por clase, no la de la empresa de fondeo.")
    fds = _fin_de_semana(r_base.operaciones)
    en_noticias: list[dict[str, Any]] | None = None
    if perfil.noticias:
        en_noticias = operaciones_en_noticias(r_base.operaciones, ficha, perfil.noticias_minutos)
        if en_noticias is None:
            avisos.append("La regla de noticias no se comprueba: falta el calendario "
                          "(forja datos calendario).")  # fmt: skip
        elif en_noticias:
            avisos.append(
                f"{len(en_noticias)} operaciones se abren o se cierran a menos de "
                f"{perfil.noticias_minutos} minutos de una noticia de alta importancia: el "
                "challenge las cuenta como incumplimiento (guardian.pausa_noticias con cerrar = si "
                "las evita)."
            )
    if perfil.fin_de_semana and fds:
        avisos.append(
            f"{fds} operaciones siguen abiertas el fin de semana: el EA debe cerrarlas antes "
            "(salida.cierre_viernes)."
        )

    perfil_hash = sha256_canonico(perfil.model_dump())
    familia = sha256_canonico({"propfirm": hash_familia(grafo), "perfil": perfil.model_dump()})
    clave = {"grafo": hash_logica(grafo), "perfil": perfil.model_dump(), "simbolo": simbolo,
             "dataset": dataset_id, "tramo": tramo, "factores": factores,
             "simulaciones": simulaciones, "semilla": semilla}  # fmt: skip
    carpeta, rel = _carpeta(almacen, "propfirm", clave)
    pruebas = [
        Prueba(
            hash_logica=hash_logica(escalar_riesgo(grafo, s.factor_riesgo)),
            hash_familia=familia,
            dataset_id=dataset_id,
            simbolo=simbolo,
            timeframe=m.tf,
            tramo="oos" if tramo == "prueba" else "completo",
            desde=ts_a_iso(desde_ns),
            hasta=ts_a_iso(int(m.barra.ts[-1])),
            tipo="propfirm",
            params=params_de(grafo)
            | {
                "propfirm.factor_riesgo": s.factor_riesgo,
                "propfirm.perfil": perfil_hash,
                "propfirm.confirmado": s is confirmado,
            },
            costes_hash=costes_de(ficha, cfg).hash,
            semilla=semilla,
            metricas=_metricas(s) | {"confirmado": s is confirmado},
            manifiesto_ruta=(rel / "propfirm.json").as_posix(),
        )
        for s in [*sims, confirmado]
    ]
    ids = registro.registrar_varias(pruebas)
    datos = {
        "estrategia": grafo.id,
        "simbolo": simbolo,
        "tf": m.tf,
        "dataset_id": dataset_id,
        "corte": corte,
        "tramo": tramo,
        "desde": ts_a_iso(desde_ns),
        "hasta": ts_a_iso(int(m.barra.ts[-1])),
        "perfil": perfil.model_dump(),
        "dias": dias_base.n,
        "dias_operados": int(dias_base.operado.sum()),
        "base": asdict(next(s for s in sims if s.factor_riesgo == 1.0)),
        "ajuste": [asdict(s) for s in sims],
        "confirmado": asdict(confirmado),
        "operabilidad": oper,
        "fin_de_semana": fds,
        "noticias": en_noticias,
        "avisos": avisos,
        "nota": "Resultados sobre datos pasados.",
    }
    _escribir(carpeta, "propfirm.json", datos)
    return ResultadoProp(carpeta, datos, ids, avisos)
