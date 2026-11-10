"""El estudio de un portafolio (plan de la fase 6, §2).

Cada miembro es una estrategia ya validada (su carpeta de validación trae la estrategia elegida,
el activo, el timeframe y el veredicto) o, con aviso, una estrategia sin validar. Cada una corre
en su activo hasta el corte de su holdout; el periodo común termina en el corte más temprano.
Los retornos diarios (sobre el capital) se alinean por día del bróker; un día sin barras de una
estrategia cuenta como 0.

El estudio cuenta en el registro de pruebas (tipo portafolio): elegir pesos es una selección.
"""

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from core import portfolio as pf
from core.canonico import sha256_canonico
from core.data.almacen import Almacen
from core.data.formato import ts_a_iso
from core.engine.motor import Config, ejecutar
from core.flujos.backtest import costes_de
from core.flujos.quantlab import _carpeta, _escribir, mercado_hasta_corte
from core.graph.esquema import Grafo
from core.graph.hash import hash_familia, hash_logica
from core.graph.huella import huella
from core.graph.migrar import cargar_fichero
from core.portfolio import supervisor as sup
from core.trials.registro import Prueba, Registro

VEREDICTOS_VALIDOS = ("robusto", "moderado")
DIA_NS = 86_400 * 10**9


@dataclass
class Miembro:
    nombre: str
    grafo: Grafo
    simbolo: str
    tf: str
    veredicto: str | None = None  # None: sin validar
    origen: str = ""


def miembro_de_validacion(carpeta: Path) -> Miembro:
    """La estrategia elegida por una validación, con su activo, su timeframe y su veredicto."""
    inf = json.loads((carpeta / "informe.json").read_text(encoding="utf-8"))
    grafo = cargar_fichero(carpeta / "estrategia.json")
    return Miembro(
        nombre=f"{inf['estrategia']['id']} · {inf['simbolo']}",
        grafo=grafo,
        simbolo=inf["simbolo"],
        tf=inf.get("tf") or grafo.timeframe,
        veredicto=inf.get("veredicto"),
        origen=carpeta.as_posix(),
    )


def miembro_de_estrategia(ruta: Path, simbolo: str, tf: str | None = None) -> Miembro:
    grafo = cargar_fichero(ruta)
    return Miembro(
        f"{grafo.id} · {simbolo}", grafo, simbolo, tf or grafo.timeframe, None, ruta.as_posix()
    )


@dataclass
class ResultadoPortafolio:
    carpeta: Path
    datos: dict[str, Any]
    prueba_id: int
    avisos: list[str] = field(default_factory=list)


def _diarios(
    miembro: Miembro, almacen: Almacen, registro: Registro, capital: float
) -> tuple[dict[int, float], Any, str, str]:
    """Los retornos de cada día del bróker (sobre el capital) hasta el corte de su activo."""
    m, ficha, dataset_id, corte, _ = mercado_hasta_corte(
        miembro.simbolo, miembro.tf, almacen, registro
    )
    r = ejecutar(miembro.grafo, m, Config(capital=capital))
    eq = np.asarray(r.equity)
    dia = m.barra.dia
    out: dict[int, float] = {}
    previo = capital
    cambios = np.r_[np.flatnonzero(np.diff(dia)) + 1, len(dia)]
    inicio = 0
    for fin in cambios:
        out[int(dia[inicio])] = (float(eq[fin - 1]) - previo) / capital
        previo = float(eq[fin - 1])
        inicio = fin
    return out, ficha, dataset_id, corte


def estudio_portafolio(
    miembros: list[Miembro],
    *,
    almacen: Almacen,
    registro: Registro,
    metodo: pf.MetodoPesos = "paridad_riesgo",
    riesgo_total_pct: float | None = None,
    simulaciones: int = 2000,
    semilla: int = 0,
    capital: float = 10_000.0,
    supervisor: bool = False,
    kill_switch: list[tuple[float, str]] | None = None,
) -> ResultadoPortafolio:
    """`supervisor`: el reparto por estilo con cada estrategia encendida solo en los regímenes de
    su estilo (ADR-0048); `kill_switch`: sus escalones sobre la equity diaria del conjunto."""
    if len(miembros) < 2:
        raise ValueError("un portafolio necesita al menos dos estrategias")
    avisos: list[str] = []
    for mb in miembros:
        if mb.veredicto is None:
            avisos.append(f"{mb.nombre} no viene de una validación: entra sin veredicto.")
        elif mb.veredicto not in VEREDICTOS_VALIDOS:
            avisos.append(f"{mb.nombre} salió «{mb.veredicto}» en su validación.")
    series, fichas, datasets, cortes = [], [], [], []
    for mb in miembros:
        d, ficha, ds, corte = _diarios(mb, almacen, registro, capital)
        series.append(d)
        fichas.append(ficha)
        datasets.append(ds)
        cortes.append(corte)
    desde = max(min(d) for d in series)
    hasta = min(max(d) for d in series)
    if hasta - desde < 300:
        raise ValueError("las estrategias tienen menos de 300 días en común antes de sus cortes")
    dias = sorted({x for d in series for x in d if desde <= x <= hasta})
    r = np.array([[d.get(x, 0.0) for d in series] for x in dias])

    for i, mb in enumerate(miembros):
        if not np.any(r[:, i]):
            avisos.append(f"{mb.nombre} no opera en el periodo común: no aporta nada.")
    w = pf.pesos(r, metodo)
    iguales = pf.pesos(r, "iguales")
    corr = pf.correlaciones(r)
    contrib = pf.contribucion_riesgo(r, w)
    wf = pf.walk_forward_pesos(r, metodo) if metodo != "iguales" else None
    if wf is not None and not wf.gana_optimizado:
        avisos.append(
            f"Los pesos de {metodo} no le ganan al reparto a partes iguales fuera de muestra: "
            "mejor 1/N."
        )
    nombres = [mb.nombre for mb in miembros]
    for i, j, c in pf.redundantes(corr["pearson"]):
        avisos.append(f"{nombres[i]} y {nombres[j]} hacen casi lo mismo (correlación {c:.2f}).")
    fecha = [ts_a_iso(x * DIA_NS)[:10] for x in dias]

    def episodio(e: pf.Episodio) -> dict[str, Any]:
        return {
            "inicio": fecha[e.inicio],
            "valle": fecha[e.valle],
            "fin": fecha[e.fin] if e.fin is not None else None,
            "profundidad": e.profundidad,
            "aportes": dict(zip(nombres, e.aportes, strict=True)),
        }

    perfiles = []
    for i, mb in enumerate(miembros):
        h = huella(mb.grafo)
        otros = [corr["pearson"][i, j] for j in range(len(miembros)) if j != i]
        perfiles.append(
            {
                "nombre": mb.nombre,
                "perfil": h.perfil,
                "estilo": h.estilo,
                "correlacion_media": float(np.mean(otros)),
            }
        )
    rp = r @ w
    datos: dict[str, Any] = {
        "miembros": [
            {
                "nombre": mb.nombre,
                "simbolo": mb.simbolo,
                "tf": mb.tf,
                "veredicto": mb.veredicto,
                "origen": mb.origen,
                "corte": cortes[i],
            }
            for i, mb in enumerate(miembros)
        ],
        "desde": fecha[0],
        "hasta": fecha[-1],
        "dias": len(dias),
        "metodo": metodo,
        "pesos": dict(zip(nombres, map(float, w), strict=True)),
        "metricas": {"conjunto": pf.metricas(rp), "iguales": pf.metricas(r @ iguales)}
        | {n: pf.metricas(r[:, i]) for i, n in enumerate(nombres)},
        "equity": {"fechas": fecha, "conjunto": list(map(float, pf.equity(rp)))}
        | {n: list(map(float, pf.equity(r[:, i]))) for i, n in enumerate(nombres)},
        "correlacion": {k: v.tolist() for k, v in corr.items()},
        "correlacion_rodante": [
            None if np.isnan(x) else float(x) for x in pf.correlacion_rodante(r)
        ],
        "coincidencia_drawdowns": pf.coincidencia_drawdowns(r).tolist(),
        "en_drawdown_a_la_vez": int(
            ((pf.drawdown(pf.equity(r)) < -0.02).sum(axis=1) == len(miembros)).sum()
        ),
        "peores_episodios": [episodio(e) for e in pf.peores_episodios(r, w)],
        "riesgo": {
            "sigma_diaria": contrib["sigma"],
            "parte": dict(zip(nombres, np.asarray(contrib["parte"]).tolist(), strict=True)),
        },
        "walk_forward": asdict(wf) if wf is not None else None,
        "montecarlo": asdict(pf.montecarlo(r, w, simulaciones, semilla=semilla)),
        "deja_uno_fuera": dict(zip(nombres, pf.deja_uno_fuera(r, metodo), strict=True)),
        "perfiles": perfiles,
        "riesgo_repartido": (
            dict(zip(nombres, pf.repartir_riesgo(riesgo_total_pct, w), strict=True))
            if riesgo_total_pct
            else None
        ),
        "avisos": avisos,
        "nota": "Resultados sobre datos pasados.",
    }
    supervisados: list[Grafo] = []
    if supervisor:
        estilos = [sup.estilo_de(mb.grafo) for mb in miembros]
        ws = sup.reparto(estilos)
        supervisados = [
            sup.supervisar(mb.grafo, e) for mb, e in zip(miembros, estilos, strict=True)
        ]
        series_s = [
            _diarios(Miembro(mb.nombre, g, mb.simbolo, mb.tf), almacen, registro, capital)[0]
            for mb, g in zip(miembros, supervisados, strict=True)
        ]
        rs = np.array([[d.get(x, 0.0) for d in series_s] for x in dias])
        datos["supervisor"] = {
            "estilos": dict(zip(nombres, estilos, strict=True)),
            "pesos": dict(zip(nombres, map(float, ws), strict=True)),
            "supervisada": pf.metricas(rs @ ws),
            "sin_supervisar": pf.metricas(r @ ws),
            "equity": list(map(float, pf.equity(rs @ ws))),
        }
        rp = rs @ ws
    if kill_switch:
        con_ks, dias_ks = sup.kill_switch_diario(rp, kill_switch)
        datos["kill_switch"] = {
            "escalones": [list(e) for e in kill_switch],
            "con": pf.metricas(con_ks),
            "sin": pf.metricas(rp),
            "dias": dias_ks,
            "equity": list(map(float, pf.equity(con_ks))),
            "nota": "Por días, con la equity del conjunto; el EA lo mira en cada barra.",
        }
    logicas = sorted(hash_logica(mb.grafo) for mb in miembros)
    clave = {"miembros": logicas, "simbolos": [mb.simbolo for mb in miembros], "metodo": metodo,
             "supervisor": supervisor, "kill_switch": kill_switch,
             "datasets": datasets, "simulaciones": simulaciones, "semilla": semilla}  # fmt: skip
    carpeta, rel = _carpeta(almacen, "portafolio", clave)
    prueba_id = registro.registrar(
        Prueba(
            hash_logica=sha256_canonico({"portafolio": logicas}),
            hash_familia=sha256_canonico(
                {"portafolio": sorted(hash_familia(mb.grafo) for mb in miembros)}
            ),
            dataset_id="+".join(datasets),
            simbolo="+".join(mb.simbolo for mb in miembros),
            timeframe="+".join(mb.tf for mb in miembros),
            tramo="completo",
            desde=fecha[0],
            hasta=fecha[-1],
            tipo="portafolio",
            params={"portafolio.metodo": metodo, "portafolio.n": len(miembros)},
            costes_hash=costes_de(fichas[0], Config()).hash,
            semilla=semilla,
            metricas=pf.metricas(rp),
            manifiesto_ruta=(rel / "portafolio.json").as_posix(),
        )
    )
    for mb, g in zip(miembros, supervisados, strict=False):  # vacía sin supervisor
        destino = carpeta / "supervisados" / f"{g.id}-{mb.simbolo}.json"
        destino.parent.mkdir(exist_ok=True)
        texto = g.model_dump_json(indent=2, exclude_none=True)
        destino.write_text(texto + chr(10), encoding="utf-8")
    _escribir(carpeta, "portafolio.json", datos)
    return ResultadoPortafolio(carpeta, datos, prueba_id, avisos)
